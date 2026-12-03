"""Output of ``prscope changes``: the changed-file list, for debugging (A17).

Text: one line per file, tab-separated: kind, role, path, and for a rename ``from`` and the
old path. Every path goes through ``text.terminal``, which escapes tabs, newlines and other
control characters, so one file is always one line. Diagnostics follow, then a summary.
JSON: the same facts as in ``report.json``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from prscope.model.changes import ChangedFile
from prscope.model.diagnostics import Diagnostic
from prscope.model.report import changed_file_dict, diagnostic_dict
from prscope.reporting.text import terminal

NO_MERGE_BASE = (
    "no merge-base: base and head share no history in this clone; "
    "fetch the full history (fetch-depth: 0) and rerun"
)


def render_text(
    merge_base: str | None,
    files: Sequence[ChangedFile],
    diagnostics: Sequence[Diagnostic],
    python_source_changed: bool,
) -> str:
    lines = [f"merge-base {merge_base}" if merge_base is not None else NO_MERGE_BASE]
    for changed in sorted(files, key=lambda c: c.path):
        fields = [changed.kind.value, changed.role.value, terminal(changed.path.value)]
        if changed.old_path is not None:
            fields += ["from", terminal(changed.old_path.value)]
        lines.append("\t".join(fields))
    for diagnostic in sorted(diagnostics, key=Diagnostic.sort_key):
        path = terminal(diagnostic.path.value) if diagnostic.path is not None else "-"
        detail = terminal(diagnostic.detail) or "-"
        lines.append("\t".join(["diagnostic", diagnostic.code.value, path, detail]))
    count = f"{len(files)} changed file{'s' if len(files) != 1 else ''}"
    source = "Python source changes" if python_source_changed else "no Python source changes"
    lines.append(f"{count}; {source}")
    return "\n".join(lines) + "\n"


def render_json(
    merge_base: str | None,
    files: Sequence[ChangedFile],
    diagnostics: Sequence[Diagnostic],
    python_source_changed: bool,
) -> str:
    payload = {
        "merge_base": merge_base,
        "changed": [changed_file_dict(c) for c in sorted(files, key=lambda c: c.path)],
        "diagnostics": [diagnostic_dict(d) for d in sorted(diagnostics, key=Diagnostic.sort_key)],
        "python_source_changed": python_source_changed,
    }
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
