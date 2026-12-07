"""`prscope publish-run`: the workflow_run checks, the hostile artifact and the trusted
notices (THREAT_MODEL §5.4, T8, T11, T17, ADR-0012, ADR-0017), end to end through the CLI
against the fake API, with the downloads served by a second fake as the storage host."""

from __future__ import annotations

import copy
import io
import json
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from prscope import cli
from prscope.github.artifacts import ArtifactRefused, has_explorer, report_from_zip
from prscope.github.client import Client, GitHubError
from prscope.github.run import parse_event
from prscope.model.policy import ExitCode, PublishPolicy
from prscope.reporting import markdown
from prscope.reporting.markdown import MARKER
from publish.fake_github import FakeGitHub, Scripted

SENTINEL = "prscope-test-token-7f3a9c41"
REPO = "octo/demo"
HEAD = "a" * 40
PR = 7
RUN = 555
ANALYZE = ".github/workflows/prscope-analyze.yml"
GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "worked-example" / "report.json"


def _report(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(GOLDEN.read_bytes())
    data["pull_request"].update(head=HEAD, number=PR, repository=REPO)
    data.update(changes)
    return data


def _zip(entries: dict[str, bytes], method: int = zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", method) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _event(**run: Any) -> dict[str, Any]:
    workflow_run = {
        "id": RUN,
        "run_attempt": 1,
        "event": "pull_request",
        "conclusion": "success",
        "head_sha": HEAD,
        "head_branch": "feature",
        "path": ANALYZE,
        "head_repository": {"id": 99, "full_name": "fork/demo", "owner": {"login": "fork"}},
    }
    workflow_run.update(run)
    return {"workflow_run": workflow_run, "repository": {"default_branch": "main"}}


def _pull(**changes: Any) -> dict[str, Any]:
    pull: dict[str, Any] = {
        "number": PR,
        "state": "open",
        "head": {
            "sha": HEAD,
            "ref": "feature",
            "label": "fork:feature",
            "repo": {"full_name": "fork/demo"},
        },
        "base": {"ref": "main"},
        "updated_at": "2026-12-07T09:00:00Z",
    }
    for key, value in changes.items():
        if isinstance(value, dict):
            pull[key] = {**pull[key], **value}
        else:
            pull[key] = value
    return pull


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[tuple[FakeGitHub, FakeGitHub]]:
    with FakeGitHub() as server, FakeGitHub() as storage:
        server.storage_url = storage.base_url
        monkeypatch.setattr(
            cli,
            "_client",
            lambda context: Client(
                server.base_url, context.token, allow_loopback_http=True, sleep=lambda _: None
            ),
        )
        monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
        monkeypatch.setenv("GITHUB_TOKEN", SENTINEL)
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "event.json"))
        (tmp_path / "event.json").write_text(json.dumps(_event()), encoding="utf-8")
        server.pulls[PR] = _pull()
        server.files[PR] = ["src/auth.py"]
        yield server, storage


def _artifact(server: FakeGitHub, storage: FakeGitHub, data: bytes, attempt: int = 1) -> None:
    ident = 9000 + len(server.artifacts.get(RUN, []))
    server.artifacts.setdefault(RUN, []).append(
        {"id": ident, "name": f"prscope-report-{attempt}", "expired": False}
    )
    storage.blobs[ident] = data


def _run(tmp_path: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> tuple[int, str]:
    if extra and extra[0] == "--event":
        (tmp_path / "event.json").write_text(extra[1], encoding="utf-8")
        extra = extra[2:]
    code = cli.main(["publish-run", "--analyze-path", ANALYZE, *extra])
    return code, capsys.readouterr().out


def _valid_zip(**changes: Any) -> bytes:
    return _zip({"report.json": json.dumps(_report(**changes)).encode()})


def test_a_verified_run_posts_the_report(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and out.startswith("report: every check holds\ncomment created")
    body = server.bodies(PR)[0]
    assert body.startswith(MARKER + "\n**Potential change impact: 43/100 · Medium**")
    # The storage host got the download without the token; the API got every other call.
    assert [r.headers.get("authorization") for r in storage.requests] == [None]
    assert all(r.headers["authorization"] == f"Bearer {SENTINEL}" for r in server.requests)


@pytest.mark.parametrize(
    ("pull", "reason"),
    [
        (_pull(head={"sha": "b" * 40}), "a newer push exists"),
        (_pull(head={"repo": {"full_name": "victim/demo"}}), "head repository"),
        (_pull(head={"ref": "other"}), "head branch"),
        (_pull(state="closed"), "not open"),
        (_pull(base={"ref": "release"}), "base branch"),
    ],
)
def test_a_pull_request_that_does_not_match_the_run_gets_nothing(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    pull: dict[str, Any],
    reason: str,
) -> None:
    server, storage = api
    server.pulls[PR] = pull
    _artifact(server, storage, _valid_zip())
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and out.startswith("nothing:") and reason in out
    assert server.bodies(PR) == []
    assert {r.method for r in server.requests} == {"GET"}


def test_another_workflow_path_is_ignored_before_any_request(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, _ = api
    forged = json.dumps(_event(path=".github/workflows/same-name-copy.yml"))
    code, out = _run(tmp_path, capsys, "--event", forged)
    assert (code, out) == (ExitCode.OK, "nothing: the run is not the configured analyze workflow\n")
    assert server.requests == []


def test_the_report_must_name_the_runs_head(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    report = _report()
    report["pull_request"]["head"] = "c" * 40
    _artifact(server, storage, _zip({"report.json": json.dumps(report).encode()}))
    code, out = _run(tmp_path, capsys)
    assert out.startswith("nothing: the report's head") and server.bodies(PR) == []


@pytest.mark.parametrize("changed", [".github/workflows/prscope-analyze.yml", ".github/x"])
def test_a_change_to_a_protected_path_gets_only_the_notice(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    changed: str,
) -> None:
    server, storage = api
    server.files[PR] = ["src/auth.py", changed]
    _artifact(server, storage, _valid_zip())
    code, out = _run(tmp_path, capsys)
    assert out.startswith("protected-notice:")
    body = server.bodies(PR)[0]
    assert "PRScope did not report on head <code>aaaaaaa</code>" in body
    assert "Potential change impact" not in body


def test_extra_protected_paths_and_the_file_cap(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    server.files[PR] = ["actions/analyze/action.yml"]
    _, out = _run(tmp_path, capsys, "--protected-path", ".github/", "--protected-path", "actions/")
    assert out.startswith("protected-notice:")
    server.files[PR] = [f"f{i}.py" for i in range(3_000)]
    _, out = _run(tmp_path, capsys)
    assert out.startswith("protected-notice:")


@pytest.mark.parametrize(
    "artifact",
    [
        None,  # killed, cancelled or timed out: no artifact at all
        b"not a zip",
        _zip({"report.json": b'{"forged": true}'}),  # fails the validator
        _zip({"report.json": b"{}", "../escape": b"x"}),
    ],
)
def test_no_valid_artifact_gets_the_no_analysis_notice(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    artifact: bytes | None,
) -> None:
    server, storage = api
    if artifact is not None:
        _artifact(server, storage, artifact)
    event = json.dumps(_event(conclusion="cancelled"))
    code, out = _run(tmp_path, capsys, "--event", event)
    assert code == ExitCode.OK and out.startswith("no-analysis-notice:")
    body = server.bodies(PR)[0]
    assert "No analysis is available for head <code>aaaaaaa</code>** (run 555," in body
    assert "<code>cancelled</code>" in body


def test_only_the_triggering_attempts_artifact_counts(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip(), attempt=1)
    event = json.dumps(_event(run_attempt=2))
    _, out = _run(tmp_path, capsys, "--event", event)
    assert out.startswith("no-analysis-notice:")
    server.comments.clear()
    _artifact(server, storage, _valid_zip(), attempt=2)
    _artifact(server, storage, _valid_zip(), attempt=2)  # two with one name: invalid
    _, out = _run(tmp_path, capsys, "--event", event)
    assert out.startswith("no-analysis-notice:")


def test_no_artifact_and_no_unique_pull_request_posts_nothing(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, _ = api
    server.pulls[PR] = _pull(head={"sha": "b" * 40})  # the run is stale
    _, out = _run(tmp_path, capsys)
    assert out == "nothing: no artifact, and 0 pull requests match\n"
    assert server.bodies(PR) == []


@pytest.mark.parametrize(
    ("conclusion", "status", "posted"),
    [
        # C13.2 cancel drill: a run that uploaded its report and then failed, was cancelled
        # or timed out vouches for nothing, but an older head's comment must not stay on
        # show either: it gets the trusted "no analysis" notice (ADR-0017), never the report.
        ("failure", "complete", True),
        ("failure", "incomplete", True),  # A21: an incomplete report replaces the comment
        ("cancelled", "complete", True),
        ("timed_out", "complete", True),
    ],
)
def test_the_conclusion_rule(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    conclusion: str,
    status: str,
    posted: bool,
) -> None:
    server, storage = api
    report = _report()
    if status == "incomplete":
        report = _incomplete()
    _artifact(server, storage, _zip({"report.json": json.dumps(report).encode()}))
    _, out = _run(tmp_path, capsys, "--event", json.dumps(_event(conclusion=conclusion)))
    assert bool(server.bodies(PR)) == posted, out
    if status == "complete":  # never the run's report: only the notice that vouches for nothing
        assert out.startswith("no-analysis-notice:"), out
        assert "Potential change impact" not in server.bodies(PR)[0]


def _incomplete() -> dict[str, Any]:
    from prscope.pipeline import incomplete_report
    from prscope.reporting import report_json

    report = incomplete_report("b" * 40, HEAD, "RuntimeError", repository=REPO, number=PR)
    return dict(json.loads(report_json.write(report)))


def test_an_unreadable_event_posts_nothing(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, _ = api
    code, out = _run(tmp_path, capsys, "--event", "{not json")
    assert (code, out) == (ExitCode.OK, "nothing: the workflow_run event could not be read\n")
    assert server.requests == []


# --- the zip, in isolation ---------------------------------------------------------------


def test_the_zip_rules() -> None:
    good = _zip({"report.json": b"{}"})
    assert report_from_zip(good) == b"{}"
    refused = [
        b"not a zip",
        _zip({f"r{i}": b"" for i in range(5)} | {"report.json": b"{}"}),
        _zip({"dir/report.json": b"{}"}),
        _zip({"other.json": b"{}"}),
        _zip({"report.json": b"{}"}, zipfile.ZIP_LZMA),
    ]
    for data in refused:
        with pytest.raises(ArtifactRefused):
            report_from_zip(data)


def test_a_zip_bomb_is_cut_at_the_cap_whatever_it_declares() -> None:
    from prscope.model.policy import ReportPolicy

    bomb = _zip({"report.json": b"\0" * 5_000_000})
    assert len(bomb) < 50_000
    with pytest.raises(ArtifactRefused, match="over 1000 bytes"):
        report_from_zip(bomb, PublishPolicy(), ReportPolicy(max_report_read_bytes=1_000))


def test_parse_event_refuses_missing_or_odd_fields() -> None:
    good = json.dumps(_event()).encode()
    assert parse_event(good) is not None
    for broken in (
        _event(head_sha="not-a-sha"),
        _event(id="555"),
        _event(run_attempt=0),
        {"workflow_run": None},
    ):
        assert parse_event(json.dumps(broken).encode()) is None
    deleted = copy.deepcopy(_event())
    deleted["workflow_run"]["head_repository"] = None
    run = parse_event(json.dumps(deleted).encode())
    assert run is not None and run.head_repository is None


def _explorer(server: FakeGitHub, attempt: int = 1) -> None:
    server.artifacts.setdefault(RUN, []).append(
        {"id": 8000 + attempt, "name": f"prscope-explorer-{attempt}", "expired": False}
    )


LINK = f"[workflow run {RUN}](https://github.com/{REPO}/actions/runs/{RUN})"


def test_the_footer_names_the_runs_explorer_artifact(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    _explorer(server)
    code, _ = _run(tmp_path, capsys, "--run-id", str(RUN))
    body = server.bodies(PR)[0]
    assert code == ExitCode.OK and LINK in body and "<code>prscope-explorer-1</code>" in body


@pytest.mark.parametrize(
    ("flag", "explorer_attempt"),
    [((), 1), (("--run-id", str(RUN)), None), (("--run-id", str(RUN)), 2)],
)
def test_no_footer_link_without_the_flag_or_the_attempts_explorer(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flag: tuple[str, ...],
    explorer_attempt: int | None,
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    if explorer_attempt is not None:
        _explorer(server, explorer_attempt)
    code, _ = _run(tmp_path, capsys, *flag)
    assert code == ExitCode.OK and "Interactive report" not in server.bodies(PR)[0]


def test_no_footer_link_off_github_com(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, storage = api
    monkeypatch.setenv("GITHUB_API_URL", "https://ghe.example.com/api/v3")
    _artifact(server, storage, _valid_zip())
    _explorer(server)
    code, _ = _run(tmp_path, capsys, "--run-id", str(RUN))
    assert code == ExitCode.OK and "Interactive report" not in server.bodies(PR)[0]


def test_the_footer_links_both_commits_to_the_jobs_own_repository(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    code, _ = _run(tmp_path, capsys)
    body = server.bodies(PR)[0]
    link = f"[<code>{HEAD[:7]}</code>](https://github.com/{REPO}/commit/{HEAD})"
    assert code == ExitCode.OK and f"head {link}" in body


def test_no_commit_links_off_github_com(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, storage = api
    monkeypatch.setenv("GITHUB_API_URL", "https://ghe.example.com/api/v3")
    _artifact(server, storage, _valid_zip())
    code, _ = _run(tmp_path, capsys)
    body = server.bodies(PR)[0]
    assert (
        code == ExitCode.OK and f"head <code>{HEAD[:7]}</code>" in body and "/commit/" not in body
    )


def test_a_run_id_that_is_not_the_triggering_runs_is_refused(
    api: tuple[FakeGitHub, FakeGitHub], capsys: pytest.CaptureFixture[str]
) -> None:
    server, _ = api
    code = cli.main(["publish-run", "--analyze-path", ANALYZE, "--run-id", str(RUN + 1)])
    assert code == ExitCode.USAGE and server.bodies(PR) == []
    assert "not the triggering run's id" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "-5", "12a", "1" * 16, "١"])
def test_a_run_id_must_be_plain_digits(value: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.main(["publish-run", "--analyze-path", ANALYZE, "--run-id", value])
    assert raised.value.code == ExitCode.USAGE
    assert "expected a workflow run id" in capsys.readouterr().err


class _Answer:
    def __init__(self, value: object) -> None:
        self.value = value

    def json(self) -> object:
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class _Client:
    def __init__(self, answer: object) -> None:
        self.answer = answer

    def request(self, method: str, path: str) -> _Answer:
        if isinstance(self.answer, GitHubError):
            raise self.answer
        return _Answer(self.answer)


@pytest.mark.parametrize(
    "answer",
    [
        GitHubError(502, "Bad Gateway"),
        ValueError("not JSON"),
        {"artifacts": "nope"},
        {"artifacts": [{"name": "prscope-explorer-1", "expired": True}]},
        {"artifacts": [{"name": "prscope-explorer-1", "expired": False}] * 2},
    ],
)
def test_an_odd_or_failed_listing_means_no_line_never_a_failed_comment(answer: object) -> None:
    client = cast(Client, _Client(answer))
    assert has_explorer(client, REPO, RUN, 1) is False


def test_exactly_one_unexpired_explorer_means_a_line() -> None:
    listing = {"artifacts": [{"name": "prscope-explorer-1", "expired": False}]}
    assert has_explorer(cast(Client, _Client(listing)), REPO, RUN, 1) is True


def test_a_push_during_the_publish_run_means_no_write(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two pushes seconds apart (C13.2): the older run passed its checks, then the head moved
    before it wrote. It must not overwrite the newer run's comment, so the head is read again
    right before the write and a moved head means nothing is written."""
    server, storage = api
    newer = server.add_comment(PR, MARKER + "\nthe newer head's report\n")
    _artifact(server, storage, _valid_zip())
    route = server.route_actions_and_pulls
    reads = {"pull": 0}

    def push_after_the_first_check(
        method: str, path: str, query: dict[str, list[str]]
    ) -> tuple[int, object, dict[str, str]] | None:
        answer = route(method, path, query)
        if path.rstrip("/").endswith(f"/pulls/{PR}"):
            reads["pull"] += 1
            server.pulls[PR] = _pull(head={"sha": "b" * 40})  # the second push lands
        return answer

    server.route_actions_and_pulls = push_after_the_first_check  # type: ignore[method-assign]
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK
    assert out.startswith("report: every check holds\n")
    assert "comment not written: the pull request's head moved" in out
    assert reads["pull"] == 2  # decide's check, then the check right before the write
    assert server.bodies(PR) == [MARKER + "\nthe newer head's report\n"]
    assert not any(r.method in ("POST", "PATCH") for r in server.requests)
    assert newer == server.comments[PR][0]["id"]


def test_an_unchanged_head_is_read_again_and_the_write_goes_ahead(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and "comment created" in out
    pulls = [r for r in server.requests if r.path.rstrip("/").endswith(f"/pulls/{PR}")]
    writes = [i for i, r in enumerate(server.requests) if r.method == "POST"]
    assert len(pulls) == 2
    assert server.requests.index(pulls[-1]) < writes[0]  # read again just before the write


def test_the_api_answering_500_three_times_fails_the_job_and_posts_nothing(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """C13.2 drill: GitHub's API returns 500 to the first call and both retries."""
    server, storage = api
    _artifact(server, storage, _valid_zip())
    server.script += [Scripted("GET", 500, body=b'{"message": "Server Error"}')] * 3
    code = cli.main(["publish-run", "--analyze-path", ANALYZE])
    out, err = capsys.readouterr()
    assert code == ExitCode.INTERNAL_ERROR
    assert "prscope: publish failed: GitHub API 500" in err
    assert len(server.requests) == 3 and server.bodies(PR) == []
    assert SENTINEL not in out + err


def test_a_report_that_cannot_be_rendered_gets_the_notice_and_fails_the_job(
    api: tuple[FakeGitHub, FakeGitHub],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A renderer defect on a validated report must not leave an older head's comment on show
    (C13.3b): the trusted notice replaces it, and the job still fails so someone looks."""
    server, storage = api
    _artifact(server, storage, _valid_zip())

    def broken(*_: object, **__: object) -> str:
        raise KeyError("population")

    monkeypatch.setattr(markdown, "render", broken)
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.INTERNAL_ERROR
    assert "the report could not be rendered" in out
    body = server.bodies(PR)[0]
    assert body.startswith(MARKER) and "No analysis is available for head" in body
    assert SENTINEL not in out


def test_github_stays_protected_when_other_paths_are_given(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ADR-0062: --protected-path adds to .github/, never replaces it."""
    server, storage = api
    _artifact(server, storage, _valid_zip())
    server.files[PR] = ["src/auth.py", ".github/workflows/prscope-analyze.yml"]
    code, out = _run(tmp_path, capsys, "--protected-path", "src/vendor/")
    assert code == ExitCode.OK
    assert "protected paths: .github/ src/vendor/\n" in out
    assert "protected-notice:" in out
    assert "Potential change impact" not in server.bodies(PR)[0]


def test_an_analyze_path_outside_the_workflows_folder_is_refused(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["publish-run", "--analyze-path", "ci/prscope-analyze.yml"])
    assert code == ExitCode.USAGE
    assert "--analyze-path" in capsys.readouterr().err


def _aba(server: FakeGitHub, after_files: list[str], moved: bool) -> dict[str, int]:
    """The files read sees the pull request in another state (head B, nothing protected);
    afterwards the head is A again, with ``after_files`` and, if ``moved``, a later
    updated_at, as a push and a push back leave it (sandbox, C13.3)."""
    route = server.route_actions_and_pulls
    seen = {"files": 0, "pull": 0}
    server.pulls[PR] = _pull(updated_at="2026-12-07T10:00:00Z")

    def hook(
        method: str, path: str, query: dict[str, list[str]]
    ) -> tuple[int, object, dict[str, str]] | None:
        if path.rstrip("/").endswith(f"/pulls/{PR}"):
            seen["pull"] += 1
        answer = route(method, path, query)
        if path.split("?")[0].endswith(f"/pulls/{PR}/files"):
            seen["files"] += 1
            if seen["files"] == 1:
                server.files[PR] = after_files
                if moved:
                    server.pulls[PR] = _pull(updated_at="2026-12-07T10:00:09Z")
        return answer

    server.route_actions_and_pulls = hook  # type: ignore[method-assign]
    return seen


def test_a_head_moved_away_and_back_during_the_files_read_writes_nothing(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ADR-0063: A -> B -> A while the files were read. The head check alone passes; the moved
    updated_at makes publish read the files again, which now show the protected change."""
    server, storage = api
    _artifact(server, storage, _valid_zip())
    server.files[PR] = ["src/auth.py"]
    seen = _aba(server, ["src/auth.py", ".github/workflows/prscope-analyze.yml"], moved=True)
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and out.startswith("report: every check holds\n")
    assert "comment not written" in out
    assert seen["files"] == 2
    assert not any(r.method in ("POST", "PATCH") for r in server.requests)


def test_an_unrelated_update_is_checked_once_more_and_the_write_goes_ahead(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A comment moves updated_at too (sandbox, C13.3): the files are read again, a third read
    shows nothing else moved, and the report is written."""
    server, storage = api
    _artifact(server, storage, _valid_zip())
    seen = _aba(server, ["src/auth.py"], moved=True)
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and "comment created" in out
    assert seen == {"files": 2, "pull": 3}


def test_an_unmoved_pull_request_is_read_once_before_the_write(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    server, storage = api
    _artifact(server, storage, _valid_zip())
    seen = _aba(server, ["src/auth.py"], moved=False)
    code, out = _run(tmp_path, capsys)
    assert code == ExitCode.OK and "comment created" in out
    assert seen == {"files": 1, "pull": 2}


def test_a_pull_request_without_updated_at_gets_only_the_notice(
    api: tuple[FakeGitHub, FakeGitHub], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fail closed (ADR-0063): without updated_at the files cannot be bound to the head."""
    server, storage = api
    _artifact(server, storage, _valid_zip())
    pull = _pull()
    del pull["updated_at"]
    server.pulls[PR] = pull
    _, out = _run(tmp_path, capsys)
    assert out.splitlines()[0] == "protected-notice: the pull request has no updated_at"
