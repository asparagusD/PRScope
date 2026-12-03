"""Output of ``prscope imports``: one file's parse outcome, for debugging (A17, C4 ladder).

Text: tab-separated lines. ``file``, ``commit`` and ``analysed`` first; then one ``import``
line per record (line, form, level, module, names, package, context, basis, reasons); then
the flags; then one ``diagnostic`` line each (code, line, detail). An empty field is ``-``.
Every value from the file goes through ``text.terminal``, so one record is always one line.
The file's text never appears: records hold names only, diagnostics a type or a number.
JSON: the same facts.
"""

from __future__ import annotations

import json

from prscope.model.diagnostics import Diagnostic
from prscope.model.ids import Sha
from prscope.model.imports import ImportRecord, ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.report import diagnostic_dict
from prscope.reporting.text import terminal

NONE = "-"


def record_dict(record: ImportRecord) -> dict[str, object]:
    return {
        "line": record.line,
        "form": record.form.value,
        "level": record.level,
        "module": record.module,
        "names": list(record.names),
        "package": record.package,
        "context": [c.value for c in record.context],
        "basis": record.basis.label,
        "reasons": [r.value for r in record.reasons],
    }


def _parts(result: ParseOutcome | Diagnostic) -> tuple[bool, ParseOutcome | None, list[Diagnostic]]:
    if isinstance(result, Diagnostic):
        return False, None, [result]
    return result.analysed, result, sorted(result.diagnostics, key=Diagnostic.sort_key)


def render_text(path: RepoPath, commit: Sha, result: ParseOutcome | Diagnostic) -> str:
    analysed, outcome, diagnostics = _parts(result)
    lines = [
        f"file\t{terminal(path.value)}",
        f"commit\t{commit.hex}",
        f"analysed\t{'yes' if analysed else 'no'}",
    ]
    if outcome is not None:
        for record in outcome.imports:
            fields = [
                "import",
                str(record.line),
                record.form.value,
                str(record.level),
                terminal(record.module) if record.module is not None else NONE,
                terminal(",".join(record.names)) or NONE,
                terminal(record.package) if record.package is not None else NONE,
                ",".join(c.value for c in record.context),
                record.basis.label,
                ",".join(r.value for r in record.reasons) or NONE,
            ]
            lines.append("\t".join(fields))
        sites = ",".join(str(line) for line in outcome.flags.dynamic_sites) or NONE
        lines.append(f"flag\tdynamic_sites\t{sites}")
        empty = "yes" if outcome.flags.is_effectively_empty else "no"
        lines.append(f"flag\tis_effectively_empty\t{empty}")
    for diagnostic in diagnostics:
        line = str(diagnostic.line) if diagnostic.line is not None else NONE
        detail = terminal(diagnostic.detail) or NONE
        lines.append("\t".join(["diagnostic", diagnostic.code.value, line, detail]))
    return "\n".join(lines) + "\n"


def render_json(path: RepoPath, commit: Sha, result: ParseOutcome | Diagnostic) -> str:
    analysed, outcome, diagnostics = _parts(result)
    payload: dict[str, object] = {
        "path": path.value,
        "commit": commit.hex,
        "analysed": analysed,
        "imports": [record_dict(r) for r in outcome.imports] if outcome is not None else [],
        "flags": {
            "dynamic_sites": list(outcome.flags.dynamic_sites) if outcome else [],
            "is_effectively_empty": outcome.flags.is_effectively_empty if outcome else False,
        },
        "diagnostics": [diagnostic_dict(d) for d in diagnostics],
    }
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
