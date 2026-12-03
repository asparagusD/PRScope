"""Markdown for the pull-request comment: a placeholder until C8.2.

It prints the commit ids PRScope checked itself, the changed Python files (C3.5), and since
C6.5 the directly and transitively affected modules with their basis, and the findings with
their evidence. Every path and name goes through ``text.markdown_code`` (A14). The full
layout, wording and list caps arrive with C8.2.
"""

from __future__ import annotations

from collections import Counter

from prscope.model.changes import ChangeKind
from prscope.model.diagnostics import Code
from prscope.model.impact import Affected
from prscope.model.report import Report
from prscope.reporting.text import markdown_code

MARKER = "<!-- PRSCOPE_REPORT -->"

LIMITATION_TEXT = {
    "dynamic-not-traced": "Dynamic imports are not traced.",
    "merge-base-only": "The pull request is compared with its merge-base, not the latest base.",
    "python-version": "Files using syntax newer than the analysing Python are not parsed.",
    "static-only": "Static analysis only: no code is run, imported or installed.",
    "unsupported-imports": "Some import forms are not supported.",
}
# Every diagnostic is counted in Limitations (honest-impact 8); C8.2 completes the wording.
DIAGNOSTIC_TEXT = {
    Code.SHALLOW_HISTORY: "No merge-base was found in this clone",
    Code.IGNORED_STATUS: "Changes with a status PRScope does not handle were ignored",
    Code.PATH_REJECTED: "Files whose names cannot be shown safely were skipped",
    Code.SYMLINK_SKIPPED: "Symbolic links were not followed or read",
    Code.SUBMODULE_SKIPPED: "Submodules were not read",
    Code.TOO_LARGE: "Files over the size limit were not read",
    Code.TOO_MANY_FILES: "The Python file count passed the limit; the rest were not analysed",
    Code.MULTIPLE_MERGE_BASES: "Several merge-bases exist; the first by id was used",
    Code.NUMSTAT_UNKNOWN: "Line counts are unknown for some files",
    Code.RENAME_LIMIT_HIT: "Rename detection stopped at its limit; some renames may show "
    "as a deletion and an addition",
    Code.PARTIAL_CLONE: "Some file contents are missing from this clone",
}
NO_SOURCE_CHANGE = "No Python source module changed; no impact was scored."  # RISK_MODEL §2
NO_MERGE_BASE = (
    "Base and head share no history in this clone, so no changes were listed. "
    "Fetch the full history (fetch-depth: 0)."
)


def _changed_python(report: Report) -> list[str]:
    files = [c for c in report.changed if c.is_python]
    lines = [f"### Changed Python files ({len(files)})", ""]
    for changed in sorted(files, key=lambda c: c.path):
        line = f"- {markdown_code(changed.path.value)} {changed.kind.value}"
        if changed.kind is ChangeKind.RENAMED and changed.old_path is not None:
            line += f" from {markdown_code(changed.old_path.value)}"
        lines.append(line)
    other = len(report.changed) - len(files)
    if other:
        lines += ["", f"{other} other file{'s' if other != 1 else ''} changed."]
    return lines


def _affected(title: str, rows: list[Affected]) -> list[str]:
    lines = [f"### {title} ({len(rows)})", ""]
    for found in rows:
        line = f"- {markdown_code(found.path.value)} · {found.basis.label}"
        if found.hops > 1:
            line += f" · {found.hops} hops via {markdown_code(found.why[1].value)}"
        if found.why_basis is not found.basis:
            line += f" (shortest path {found.why_basis.label})"
        if found.package_init_only:
            line += " · through a package `__init__` only"
        lines.append(line)
    return [*lines, ""] if rows else []


def _findings(report: Report) -> list[str]:
    if not report.findings:
        return []
    lines = [f"### Findings ({len(report.findings)})", ""]
    for finding in report.findings:
        evidence = ", ".join(f"{key} {markdown_code(value)}" for key, value in finding.evidence)
        lines.append(f"- {markdown_code(finding.subject.value)} `{finding.code.value}`: {evidence}")
    return [*lines, ""]


def render(report: Report) -> str:
    refs = report.pull_request
    lines = [
        MARKER,
        "## PRScope impact report",
        "",
        "> PRScope reports **potential** impact found by static import analysis.",
        "> A dependency on a changed file does not mean the dependent is broken.",
        "",
        f"Base `{refs.base}` · head `{refs.head}`",
    ]
    if refs.merge_base is not None:
        lines.append(f"Compared from merge-base `{refs.merge_base}`")
    lines += [
        "",
        "**Status:** the blast radius is computed. Related tests and the potential change "
        "impact score are not computed yet.",
        "",
    ]
    if refs.merge_base is None:
        lines += [NO_MERGE_BASE, ""]
    else:
        lines += [*_changed_python(report), ""]
        lines += _findings(report)
        lines += _affected("Directly affected", [a for a in report.affected if a.hops == 1])
        lines += _affected("Transitively affected", [a for a in report.affected if a.hops > 1])
        if report.stats.not_analysed:
            count = report.stats.not_analysed
            lines += [
                f"{count} file{'s' if count != 1 else ''} could not be analysed; "
                f"{'they' if count != 1 else 'it'} may also depend on the change.",
                "",
            ]
        if not report.stats.python_source_changed:
            lines += [NO_SOURCE_CHANGE, ""]
    lines += ["## Limitations", ""]
    lines += [f"- {LIMITATION_TEXT[code]}" for code in sorted(report.limitations)]
    counts = Counter(d.code for d in report.diagnostics)
    for code in sorted(counts):
        text = DIAGNOSTIC_TEXT.get(code, "Other analysis problems")
        lines.append(f"- {text} (`{code.value}`): {counts[code]}.")
    return "\n".join(lines) + "\n"
