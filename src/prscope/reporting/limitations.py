"""The limitations every report prints, and the import forms PRScope does not support.

One source (C13.4): the comment and the job summary read it here; tools/limitations.py writes
the explorer's copy (web/src/explorer/data/limitations.gen.ts) and the list in
IMPORT_RESOLUTION.md §10 from it, and tests/tools/test_limitations.py fails when either
drifts. Text in backticks is code: Markdown keeps the marks, the explorer drops them (plain).
"""

from __future__ import annotations

# IMPORT_RESOLUTION.md §10: forms whose imports PRScope cannot see or does not model. Every
# report names them all under "unsupported-imports" (HC3, honest-impact 8). Kept short: the
# explorer and the site's demo pages carry it within their byte budgets (ADR-0045, ADR-0059).
UNSUPPORTED_IMPORTS = (
    "`sys.path` or `sys.modules` changes",
    "`.pth` files, import hooks, editable installs, `PYTHONPATH`",
    "`pkgutil` and `pkg_resources` namespace declarations",
    "computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`",
    "plugin entry points",
    "lazy imports switched on outside the source",
    'framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names)',
    "stub files (`.pyi`) and compiled extensions",
)

# The fixed limitations (report_schema.PERMANENT_LIMITATIONS), in the renderers' words.
LIMITATION_TEXT = {
    "dynamic-not-traced": "Dynamic imports, plugins and framework registration are not traced.",
    "merge-base-only": "The pull request is compared with its merge-base, not the latest base",
    "python-version": "Files using syntax newer than the analysing Python are not parsed.",
    "static-only": "Static analysis only. No code was executed.",
    "unsupported-imports": "Not supported: " + "; ".join(UNSUPPORTED_IMPORTS) + ".",
}


def plain(text: str) -> str:
    """The text without its code marks, as the explorer shows it."""
    return text.replace("`", "")
