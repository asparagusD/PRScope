"""Markdown for the pull-request comment: a placeholder until C8.2.

It prints only values PRScope generated itself (the commit ids, checked as hexadecimal by the
cli), so it needs no escaping yet; C8.2 adds the escaper with the first untrusted string.
"""

from __future__ import annotations

from prscope.model.report import Report

MARKER = "<!-- PRSCOPE_REPORT -->"

LIMITATION_TEXT = {
    "dynamic-not-traced": "Dynamic imports are not traced.",
    "merge-base-only": "The pull request is compared with its merge-base, not the latest base.",
    "python-version": "Files using syntax newer than the analysing Python are not parsed.",
    "static-only": "Static analysis only: no code is run, imported or installed.",
    "unsupported-imports": "Some import forms are not supported.",
}


def render(report: Report) -> str:
    lines = [
        MARKER,
        "## PRScope impact report",
        "",
        "> PRScope reports **potential** impact found by static import analysis.",
        "> A dependency on a changed file does not mean the dependent is broken.",
        "",
        f"Base `{report.pull_request.base}` · head `{report.pull_request.head}`",
        "",
        "**Status:** analysis stages not implemented yet. Nothing was analysed and no impact "
        "was scored.",
        "",
        "## Limitations",
        "",
    ]
    lines += [f"- {LIMITATION_TEXT[code]}" for code in sorted(report.limitations)]
    return "\n".join(lines) + "\n"
