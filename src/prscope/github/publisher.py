"""One PRScope comment per pull request, created or edited (SPEC §7, A22, ADR-0012).

The body is Markdown PRScope rendered itself from a validated report (the CLI's job); this
module never builds text from anything it reads. A comment is ours only when its body
starts with the marker AND its author's login is the expected bot login AND the author's
type is ``Bot`` (A22, actions-security 8): a user who pastes the marker, or a user account
named like the bot, is never matched. GitHub lists issue comments "ordered by ascending
ID" (checked, REST issue comments page), and the oldest of ours is edited: the comment
keeps its place in the conversation, and the others are left untouched and counted.

A 403 or 404 on the write means the token cannot write, as on a fork's read-only token
(SPEC §7 step 7); that is a notice, not a failure. A body over the budget is refused
before any request.

``current``, when given, is asked right before the write whether this body still describes the
pull request (the publish run checks its head again): a newer push between the run's checks and
its write means nothing is written, so an older run never overwrites a newer one's comment.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from prscope.github.client import Client, GitHubError
from prscope.model.policy import DEFAULT_PUBLISH

DEFAULT_AUTHOR = "github-actions[bot]"
SKIPPED_NOTICE = "comment skipped: this run's token cannot write; the report is in the job summary"

Action = Literal["created", "edited", "skipped", "superseded", "would-create", "would-edit"]


class BodyRefused(ValueError):
    """The body does not start with the marker, or is over the byte budget."""


@dataclass(frozen=True, slots=True)
class Outcome:
    action: Action
    comment_id: int | None  # the comment created or edited (or that would be edited)
    others: int  # further PRScope comments, left unchanged
    status: int | None = None  # the write's HTTP status when skipped


def _is_ours(comment: Any, marker: str, author: str) -> bool:
    if not isinstance(comment, dict):
        return False
    user, body, ident = comment.get("user"), comment.get("body"), comment.get("id")
    return (
        isinstance(body, str)
        and body.startswith(marker)
        and type(ident) is int
        and isinstance(user, dict)
        and user.get("login") == author
        and user.get("type") == "Bot"
    )


def _ours(client: Client, comments_path: str, marker: str, author: str) -> list[int]:
    return sorted(c["id"] for c in client.paginate(comments_path) if _is_ours(c, marker, author))


def publish(
    client: Client,
    repository: str,
    number: int,
    body: str,
    *,
    marker: str,
    author: str = DEFAULT_AUTHOR,
    max_bytes: int,
    dry_run: bool = False,
    current: Callable[[], bool] | None = None,
    max_write_wait: float = DEFAULT_PUBLISH.max_write_wait_seconds,
) -> Outcome:
    """Create PRScope's comment on pull request ``number``, or edit the oldest one."""
    if not body.startswith(marker):
        raise BodyRefused("the body does not start with the marker")
    if len(body.encode("utf-8")) > max_bytes:
        raise BodyRefused(f"the body is over {max_bytes} bytes")
    if type(number) is not int or number < 1:
        raise BodyRefused("the pull request number must be a positive integer")
    comments = f"/repos/{repository}/issues/{number}/comments"
    ours = _ours(client, f"{comments}?per_page=100", marker, author)
    target = ours[0] if ours else None
    others = max(0, len(ours) - 1)
    if dry_run:
        return Outcome("would-edit" if target else "would-create", target, others)
    # The write is retried here, not in the client, so ``current`` is asked before every try
    # and a long wait never ends in a late write (C13.2, ADR-0060).
    attempt = 0
    while True:
        if current is not None and not current():
            return Outcome("superseded", target, others)
        try:
            if target is not None:
                path = f"/repos/{repository}/issues/comments/{target}"
                client.request("PATCH", path, {"body": body}, retry=False)
                return Outcome("edited", target, others)
            reply = client.request("POST", comments, {"body": body}, retry=False).json()
            break
        except GitHubError as error:
            limited = error.wait is not None
            if error.status in (403, 404) and not limited:
                return Outcome("skipped", target, others, error.status)
            failed = error.status is None or error.status >= 500
            if target is None and failed and not limited:
                # The create may have gone through before the failure: look once more, so a
                # retry by the workflow cannot leave two comments. A POST is never repeated.
                again = _ours(client, f"{comments}?per_page=100", marker, author)
                if again:
                    return Outcome("created", again[0], len(again) - 1)
                raise
            if not (limited or failed) or attempt >= client.max_retries:
                raise
            wait = error.wait if error.wait is not None else float(2**attempt)
            if wait > max_write_wait:
                raise GitHubError(
                    error.status, f"the write would wait {wait:g} s; nothing is written late"
                ) from None
            attempt += 1
            client.sleep(wait)
    created = reply.get("id") if isinstance(reply, dict) else None
    return Outcome("created", created if type(created) is int else None, others)
