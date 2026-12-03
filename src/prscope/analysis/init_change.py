"""Whether a changed ``__init__.py`` is inert or active (ADR-0016, RISK_MODEL §2).

Python runs a package's ``__init__.py`` on every import of anything below it, so a change
there can run new code in every importer. A change is **inert** only when every differing
top-level statement is a constant expression (a docstring) or one assignment of a constant,
or of a list or tuple of constants, to one plain name from a closed list of dunder names,
with an annotation, if any, that is a name or a string constant. Statements are compared
as an ordered sequence: the non-inert statements of both sides, in order, must be equal.
Anything else is **active**, and so are an added or deleted ``__init__.py`` and one that
fails to parse, or is deeper than ``max_ast_depth``, on either side.

Statements are compared by a fingerprint like ``ast.dump`` without positions (the reviewer
of ADR-0016 checked that ``ast.dump`` omits them by default), built iteratively, so no
input depth can reach the recursion limit (static-only 4). The syntax tree, and so the
fingerprint, is fixed per Python minor version (A16).

Pure: bytes in, a verdict out. Nothing is executed.
"""

from __future__ import annotations

import ast

from prscope.analysis.imports import deeper_than
from prscope.analysis.parser import parse_module
from prscope.model.policy import DEFAULT_INGEST, DEFAULT_PARSE, IngestPolicy, ParsePolicy

# The closed list of ADR-0016. Fixed: changing it changes what the score counts.
INERT_NAMES = frozenset(
    {
        "__version__",
        "__version_info__",
        "__all__",
        "__author__",
        "__license__",
        "__copyright__",
        "__email__",
    }
)


def _constant(value: ast.expr | None) -> bool:
    if isinstance(value, ast.Constant):
        return True
    return isinstance(value, (ast.List, ast.Tuple)) and all(
        isinstance(element, ast.Constant) for element in value.elts
    )


def _inert_name(target: ast.expr) -> bool:
    return isinstance(target, ast.Name) and target.id in INERT_NAMES


def _inert(statement: ast.stmt) -> bool:
    if isinstance(statement, ast.Expr):
        return isinstance(statement.value, ast.Constant)
    if isinstance(statement, ast.Assign):
        return (
            len(statement.targets) == 1
            and _inert_name(statement.targets[0])
            and _constant(statement.value)
        )
    if isinstance(statement, ast.AnnAssign):
        annotation = statement.annotation
        plain = isinstance(annotation, ast.Name) or (
            isinstance(annotation, ast.Constant) and isinstance(annotation.value, str)
        )
        return (
            plain
            and statement.value is not None
            and _inert_name(statement.target)
            and _constant(statement.value)
        )
    return False


def fingerprint(node: ast.AST) -> str:
    """The node's type and fields, recursively, without positions; built with an explicit
    stack."""
    out: list[str] = []
    work: list[object] = [node]
    while work:
        item = work.pop()
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, ast.AST):
            parts: list[object] = [f"{type(item).__name__}("]
            for name in item._fields:
                parts += [f"{name}=", getattr(item, name, None), ","]
            parts.append(")")
            work.extend(reversed(parts))
        elif isinstance(item, list):
            work.extend(reversed(["[", *(x for e in item for x in (e, ",")), "]"]))
        else:
            out.append(repr(item))
    return "".join(out)


def _effects(
    data: bytes | None, parse: ParsePolicy, ingest: IngestPolicy
) -> tuple[str, ...] | None:
    """The fingerprints of the non-inert top-level statements, in order; None when the file
    is absent, does not parse, or is too deep to compare."""
    if data is None:
        return None
    tree = parse_module(data, None, ingest)
    if not isinstance(tree, ast.Module) or deeper_than(tree, parse.max_ast_depth):
        return None
    return tuple(fingerprint(statement) for statement in tree.body if not _inert(statement))


def is_active(
    before: bytes | None,
    after: bytes | None,
    parse: ParsePolicy = DEFAULT_PARSE,
    ingest: IngestPolicy = DEFAULT_INGEST,
) -> bool:
    """Whether a change from ``before`` (merge-base) to ``after`` (head) is active.
    ``None`` means the file is absent on that side."""
    old, new = _effects(before, parse, ingest), _effects(after, parse, ingest)
    return old is None or new is None or old != new
