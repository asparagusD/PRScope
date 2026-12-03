"""Import extraction: every import statement in a syntax tree (SPEC §5 F2, IMPORT_RESOLUTION §4).

The walk is iterative, with an explicit stack that carries each node's enclosing context,
so no input depth can reach the recursion limit (static-only 4). It visits every node,
expressions included, because C4.4 also looks at calls.

- ``import a.b as x, c`` gives one IMPORT record per name; aliases are irrelevant to
  resolution and are dropped.
- ``from m import a, b as c`` gives one FROM record with the names in source order,
  duplicates dropped; ``from m import *`` gives one STAR record.
- Relative forms keep their level; ``from . import x`` has no module (None).
- ``from __future__ import …`` is a compiler directive, not a module import: ignored.

Statements are counted before duplicates merge, so ``max_imports_per_file`` bounds the
work however the file repeats itself. Records that agree on everything but the line are
one record with the first line. Every record is ``top-level`` until C4.4 sets contexts.
"""

from __future__ import annotations

import ast

from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import ImportContext, ImportForm, ImportRecord
from prscope.model.policy import DEFAULT_PARSE, ParsePolicy

TOP_LEVEL = (ImportContext.TOP_LEVEL,)
FUTURE = "__future__"


def _from_records(node: ast.ImportFrom, context: tuple[ImportContext, ...]) -> list[ImportRecord]:
    level = node.level or 0
    if node.module == FUTURE and level == 0:
        return []
    if any(alias.name == "*" for alias in node.names):
        return [ImportRecord(ImportForm.STAR, node.module, (), level, node.lineno, context)]
    names = tuple(dict.fromkeys(alias.name for alias in node.names))
    return [ImportRecord(ImportForm.FROM, node.module, names, level, node.lineno, context)]


def extract_imports(
    tree: ast.Module, policy: ParsePolicy = DEFAULT_PARSE
) -> tuple[ImportRecord, ...] | Diagnostic:
    """The file's import records, sorted and merged, or ``too-many-imports``."""
    found: list[ImportRecord] = []
    stack: list[tuple[ast.AST, tuple[ImportContext, ...]]] = [(tree, TOP_LEVEL)]
    while stack:
        node, context = stack.pop()
        if isinstance(node, ast.Import):
            found.extend(
                ImportRecord(ImportForm.IMPORT, alias.name, (), 0, node.lineno, context)
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            found.extend(_from_records(node, context))
        if len(found) > policy.max_imports_per_file:
            return Diagnostic.of(Code.TOO_MANY_IMPORTS, detail="max_imports_per_file")
        stack.extend((child, context) for child in ast.iter_child_nodes(node))
    first: dict[tuple[object, ...], ImportRecord] = {}
    for record in found:
        key = (record.form, record.module, record.names, record.level, record.package,
               record.context)  # fmt: skip
        kept = first.get(key)
        if kept is None or record.line < kept.line:
            first[key] = record
    return tuple(sorted(first.values(), key=ImportRecord.sort_key))
