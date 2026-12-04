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
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from prscope.github.client import Client, GitHubError

DEFAULT_AUTHOR = "github-actions[bot]"
SKIPPED_NOTICE = "comment skipped: this run's token cannot write; the report is in the job summary"

Action = Literal["created", "edited", "skipped", "would-create", "would-edit"]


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
    try:
        if target is not None:
            client.request("PATCH", f"/repos/{repository}/issues/comments/{target}", {"body": body})
            return Outcome("edited", target, others)
        reply = client.request("POST", comments, {"body": body}).json()
    except GitHubError as error:
        if error.status in (403, 404):
            return Outcome("skipped", target, others, error.status)
        if target is None and (error.status is None or error.status >= 500):
            # The create may have gone through before the failure: look once more, so a
            # retry by the workflow cannot leave two comments.
            again = _ours(client, f"{comments}?per_page=100", marker, author)
            if again:
                return Outcome("created", again[0], len(again) - 1)
        raise
    created = reply.get("id") if isinstance(reply, dict) else None
    return Outcome("created", created if type(created) is int else None, others)
