"""The job summary and the one line `prscope analyze` prints (A9, ARCHITECTURE §6).

The job summary is the comment's Markdown with a larger budget (one step may write at most
1 MiB; checked, workflow commands page), followed by a "Where is the comment?" note: the
comment comes from the publish workflow, which runs only once it is on the default branch,
so a first pull request still shows its report here (pre-mortem 7). Both are built from the
validated report view, like the comment. Pure: the CLI does the appending.
"""

from __future__ import annotations

from dataclasses import replace

from prscope.model.policy import DEFAULT_COMMENT, CommentPolicy
from prscope.reporting import markdown
from prscope.reporting.view import ReportView

WHERE_IS_THE_COMMENT = (
    "### Where is the comment?\n"
    "\n"
    "The pull-request comment is posted by the PRScope publish workflow, which GitHub runs "
    "from the default branch only. Until that workflow is on the default branch, or when "
    "the publish run cannot verify this run, this summary is the report.\n"
)


def render(report: ReportView, policy: CommentPolicy = DEFAULT_COMMENT) -> str:
    """The job summary: the report within the summary budget, then the note."""
    room = policy.summary_byte_budget - len(WHERE_IS_THE_COMMENT.encode("utf-8")) - 1
    body = markdown.render(report, replace(policy, comment_byte_budget=room))
    return body + "\n" + WHERE_IS_THE_COMMENT


def one_line(report: ReportView) -> str:
    """What `prscope analyze` prints: counts and the score, no path (nothing to escape)."""
    s = report.stats
    found = f"analysed {s['parsed']} modules, {s['direct'] + s['transitive']} potentially affected"
    risk = report.risk
    if risk is None:
        return f"{found}, analysis incomplete"
    line = f"{found}, impact {risk.score}/100 {risk.level.upper()}"
    if risk.note == "no-python-source-change":
        line += " (no Python source module changed)"
    elif risk.lower_bound:
        line += " (a lower bound)"
    return line
