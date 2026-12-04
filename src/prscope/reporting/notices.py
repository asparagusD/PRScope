"""Trusted notices the publish job posts instead of a report (ADR-0017).

Each is built only from fields the publish job verified itself: a hex head SHA, an integer
run id and a conclusion from a fixed set. Nothing from the artifact appears. Each starts
with the marker and its first visible line names the head commit, like every comment.
"""

from __future__ import annotations

from prscope.reporting.escape import code
from prscope.reporting.markdown import MARKER


def protected_paths(head_sha: str) -> str:
    head = code(head_sha[:7])
    return (
        f"{MARKER}\n"
        f"**PRScope did not report on head {head}**\n"
        "\n"
        "This PR changes files PRScope runs with; none of this run's output, including its "
        f"job summary, is verified for head {head}.\n"
    )


def no_analysis(head_sha: str, run_id: int, conclusion: str) -> str:
    head = code(head_sha[:7])
    return (
        f"{MARKER}\n"
        f"**No analysis is available for head {head}** (run {int(run_id)}, conclusion "
        f"{code(conclusion)}).\n"
        "\n"
        "The analyze run left no report this job could verify, so no earlier report is "
        "shown for this head.\n"
    )
