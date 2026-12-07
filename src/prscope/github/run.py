"""Decide what the publish job may post for one `workflow_run` (THREAT_MODEL §5.4,
ADR-0012, ADR-0017, actions-security 4).

The triggering run may be a fork's, running the fork's own copy of the analyze workflow,
so its artifact is only a claim. Everything here uses the API with the publish job's own
token and trusts a pull-request number only after every check holds:

0. the run is a ``pull_request`` run of the configured analyze workflow path, and the
   pull request's base branch is one of the configured base branches;
1. the run's conclusion is ``success``, or ``failure`` with an incomplete report (A21);
2. the pull request is open and its head commit is the run's head commit;
3. its head repository and branch are the run's (a branch pointing at someone else's
   head commit cannot borrow their pull request);
4. the report's own head commit is the run's.

Then the pull request's files are read: a change under a protected path (or a list at
GitHub's 3,000-file cap) gets only a trusted notice. With no valid artifact (killed,
cancelled, timed out, forged), or a report from a run whose conclusion refuses it (check 1:
a run cancelled or timed out after its upload, C13.2), the open pull request is looked up
by head branch; exactly one that passes checks 2 and 3 gets the trusted "no analysis"
notice. Anything else posts nothing. Reasons are fixed words: no text from the event, the
artifact or the API is echoed. Pure decision logic over the client; the CLI renders and posts.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import quote

from prscope.github.artifacts import ArtifactRefused, download_report, find
from prscope.github.client import Client
from prscope.model.policy import DEFAULT_PUBLISH, PublishPolicy

SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
CONCLUSIONS = frozenset(
    {
        "action_required",
        "cancelled",
        "failure",
        "neutral",
        "skipped",
        "stale",
        "startup_failure",
        "success",
        "timed_out",
    }
)

Kind = Literal["report", "protected-notice", "no-analysis-notice", "nothing"]


@dataclass(frozen=True, slots=True)
class WorkflowRun:
    """The fields of the triggering run the checks use; all validated on parsing."""

    id: int
    attempt: int
    event: str
    conclusion: str  # one of CONCLUSIONS, or "unknown"
    head_sha: str
    head_branch: str
    head_repository: str | None  # owner/name of the head repository; None when deleted
    head_owner: str | None
    path: str
    default_branch: str


# Always protected, whatever the workflow adds (ADR-0062): a pull request that changes it may
# have replaced the analyze workflow, so its artifact proves nothing (THREAT_MODEL T8).
ALWAYS_PROTECTED = ".github/"


@dataclass(frozen=True, slots=True)
class Settings:
    """From the publish workflow on the default branch: trusted."""

    analyze_path: str
    base_branches: tuple[str, ...]
    protected_paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Decision:
    kind: Kind
    reason: str  # fixed words, safe to print
    number: int | None = None
    report: Mapping[str, Any] | None = None  # the validated report, for kind "report"
    # The pull request's updated_at when its files were judged unprotected (kind "report"):
    # the write must find it unchanged, or the files judged again (ADR-0063).
    updated_at: str | None = None


def _text(value: object, limit: int = 1_024) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= limit else None


def _int(value: object) -> int | None:
    return value if type(value) is int and value > 0 else None


def parse_event(raw: bytes) -> WorkflowRun | None:
    """The workflow_run event payload, or None when any needed field is missing or odd."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    run = data.get("workflow_run") if isinstance(data, dict) else None
    repository = data.get("repository") if isinstance(data, dict) else None
    if not isinstance(run, dict) or not isinstance(repository, dict):
        return None
    head = run.get("head_repository")
    head_repository = _text(head.get("full_name"), 200) if isinstance(head, dict) else None
    owner = head.get("owner") if isinstance(head, dict) else None
    head_owner = _text(owner.get("login"), 100) if isinstance(owner, dict) else None
    fields = (
        _int(run.get("id")),
        _int(run.get("run_attempt")),
        _text(run.get("event"), 64),
        _text(run.get("head_sha"), 64),
        _text(run.get("head_branch"), 255),
        _text(run.get("path"), 1_024),
        _text(repository.get("default_branch"), 255),
    )
    run_id, attempt, event, head_sha, head_branch, path, default_branch = fields
    if (
        run_id is None
        or attempt is None
        or event is None
        or head_sha is None
        or SHA.fullmatch(head_sha) is None
        or head_branch is None
        or path is None
        or default_branch is None
    ):
        return None
    conclusion = run.get("conclusion")
    return WorkflowRun(
        id=run_id,
        attempt=attempt,
        event=event,
        conclusion=conclusion if conclusion in CONCLUSIONS else "unknown",
        head_sha=head_sha,
        head_branch=head_branch,
        head_repository=head_repository,
        head_owner=head_owner,
        path=path,
        default_branch=default_branch,
    )


def _pr_matches(pr: object, run: WorkflowRun, settings: Settings) -> str | None:
    """Checks 0 (base branch), 2 and 3 on one pull-request object: None when all hold."""
    if not isinstance(pr, dict):
        return "the pull request could not be read"
    head, base = pr.get("head"), pr.get("base")
    if not isinstance(head, dict) or not isinstance(base, dict):
        return "the pull request could not be read"
    repo = head.get("repo")
    if pr.get("state") != "open":
        return "the pull request is not open"
    if head.get("sha") != run.head_sha:
        return "the pull request's head is not the run's head (a newer push exists)"
    if not isinstance(repo, dict) or repo.get("full_name") != run.head_repository:
        return "the pull request's head repository is not the run's"
    if head.get("ref") != run.head_branch:
        return "the pull request's head branch is not the run's"
    if base.get("ref") not in settings.base_branches:
        return "the pull request's base branch is not configured"
    return None


def _updated(pr: object) -> object:
    return pr.get("updated_at") if isinstance(pr, dict) else None


def still_head(
    client: Client,
    repository: str,
    number: int,
    run: WorkflowRun,
    settings: Settings,
    judged: Decision | None = None,
    policy: PublishPolicy = DEFAULT_PUBLISH,
) -> bool:
    """Read the pull request again right before the write: True only while checks 0, 2 and 3
    still hold. Two pushes seconds apart can both pass ``decide``; the older run must not
    overwrite the newer one's comment, so a moved head means it writes nothing (C13.2).

    For a report (``judged``), the files were read after the head was checked, so a head
    moved away and back (A -> B -> A) during that read would pass the head check. Any push
    moves ``updated_at`` (sandbox, C13.3): if it moved, the files are judged again, and a
    third read must show the same head and the same ``updated_at`` (ADR-0063)."""
    path = f"/repos/{repository}/pulls/{number}"
    pr = client.request("GET", path).json()
    if _pr_matches(pr, run, settings) is not None:
        return False
    if judged is None or judged.updated_at is None or _updated(pr) == judged.updated_at:
        return True
    if _changes_protected(client, repository, number, settings, policy):
        return False
    again = client.request("GET", path).json()
    return _pr_matches(again, run, settings) is None and _updated(again) == _updated(pr)


def _changes_protected(
    client: Client, repository: str, number: int, settings: Settings, policy: PublishPolicy
) -> bool:
    files = client.paginate(f"/repos/{repository}/pulls/{number}/files?per_page=100")
    if len(files) >= policy.max_pr_files:
        return True  # the list is cut, so it cannot show the protected paths are untouched
    for entry in files:
        names = (
            (entry.get("filename"), entry.get("previous_filename"))
            if isinstance(entry, dict)
            else (None,)
        )
        for name in names:
            if isinstance(name, str) and any(name.startswith(p) for p in settings.protected_paths):
                return True
    return False


def _lookup_by_head(
    client: Client, repository: str, run: WorkflowRun, settings: Settings
) -> Decision:
    """ADR-0017: no valid artifact; find the one open PR for this head, if any."""
    if run.head_owner is None:
        return Decision("nothing", "no artifact, and the head repository is unknown")
    head = quote(f"{run.head_owner}:{run.head_branch}", safe=":")
    found = client.paginate(f"/repos/{repository}/pulls?head={head}&state=open&per_page=100")
    matching = [
        pr for pr in found if isinstance(pr, dict) and _pr_matches(pr, run, settings) is None
    ]
    if len(matching) != 1:
        return Decision("nothing", f"no artifact, and {len(matching)} pull requests match")
    return Decision("no-analysis-notice", "no valid artifact", _int(matching[0].get("number")))


def decide(
    client: Client,
    repository: str,
    run: WorkflowRun,
    settings: Settings,
    validate: Callable[[bytes], Mapping[str, Any] | None],
    policy: PublishPolicy = DEFAULT_PUBLISH,
) -> Decision:
    """What, if anything, to post for ``run`` (see the module docstring)."""
    if run.event != "pull_request":
        return Decision("nothing", "the run was not triggered by a pull request")
    if run.head_repository is None:
        return Decision("nothing", "the run's head repository is unknown")
    if run.path != settings.analyze_path:
        return Decision("nothing", "the run is not the configured analyze workflow")
    report: Mapping[str, Any] | None = None
    try:
        artifact = find(client, repository, run.id, run.attempt)
        report = validate(download_report(client, repository, artifact, policy))
    except ArtifactRefused:
        report = None
    if report is None:
        return _lookup_by_head(client, repository, run, settings)
    refs, status = report["pull_request"], report["status"]
    number = refs["number"]
    if type(number) is not int:
        return _lookup_by_head(client, repository, run, settings)
    if refs["head"] != run.head_sha:
        return Decision("nothing", "the report's head is not the run's head")
    if not (
        run.conclusion == "success" or (run.conclusion == "failure" and status == "incomplete")
    ):
        # Failed, cancelled or timed out after its upload: the report is not used, as if there
        # were none, so an older head's comment still gets replaced by the notice (C13.2).
        return _lookup_by_head(client, repository, run, settings)
    pr = client.request("GET", f"/repos/{repository}/pulls/{number}").json()
    problem = _pr_matches(pr, run, settings)
    if problem is not None:
        return Decision("nothing", problem)
    if _changes_protected(client, repository, number, settings, policy):
        return Decision("protected-notice", "the pull request changes protected paths", number)
    updated = _updated(pr)
    # No updated_at to bind to means the files cannot be bound to the head: notice only.
    if not isinstance(updated, str):
        return Decision("protected-notice", "the pull request has no updated_at", number)
    return Decision("report", "every check holds", number, report, updated)
