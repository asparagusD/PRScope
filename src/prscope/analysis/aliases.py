"""Which names in a file stand for typing's flag, importlib and ``__import__`` (ADR-0021).

Bindings are collected file-wide, from every scope. A name stands for one of these only if
*every* binding of it in the file is the matching import, or, for a few builtin-like names,
if the file never binds it at all. A name the file also binds another way (assignment,
another module's import, def, class, ``except … as``, a match capture) could be anything at
run time, so it stands for nothing: the weaker claim (honest-impact 5).
"""

from __future__ import annotations

import ast
from typing import NamedTuple

TYPING_MODULES = frozenset({"typing", "typing_extensions"})
TYPE_CHECKING = "TYPE_CHECKING"
IMPORT_MODULE = "import_module"
DUNDER_IMPORT = "__import__"
_KNOWN_MODULES = TYPING_MODULES | {"importlib", "builtins"}
_OTHER = "other"


class Aliases(NamedTuple):
    typing: frozenset[str]  # names for typing / typing_extensions
    type_checking: frozenset[str]  # names for typing's TYPE_CHECKING
    importlib: frozenset[str]  # names for the importlib module
    builtins: frozenset[str]  # names for the builtins module
    import_module: frozenset[str]  # names for importlib.import_module
    dunder_import: frozenset[str]  # names for __import__


def _import_bindings(node: ast.AST) -> list[tuple[str, str]]:
    """(name, what it is bound to) for an import statement: a module or a module member."""
    out: list[tuple[str, str]] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            module = alias.name if alias.asname else alias.name.partition(".")[0]
            bound = alias.asname or module
            out.append((bound, f"module:{module}" if module in _KNOWN_MODULES else _OTHER))
    elif isinstance(node, ast.ImportFrom):
        known = not node.level and node.module in _KNOWN_MODULES
        for alias in node.names:
            if alias.name != "*":
                tag = f"{node.module}.{alias.name}" if known else _OTHER
                out.append((alias.asname or alias.name, tag))
    return out


def _other_bindings(node: ast.AST) -> list[str]:
    """Names a node binds other than by importing."""
    if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
        return [node.id]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
        return [node.name]
    if isinstance(node, ast.MatchMapping) and node.rest:
        return [node.rest]
    return []


def collect_aliases(tree: ast.Module) -> Aliases:
    tags: dict[str, set[str]] = {}
    stack: list[ast.AST] = [tree]
    while stack:
        node = stack.pop()
        for name, tag in _import_bindings(node):
            tags.setdefault(name, set()).add(tag)
        for name in _other_bindings(node):
            tags.setdefault(name, set()).add(_OTHER)
        stack.extend(ast.iter_child_nodes(node))

    def names(allowed: set[str], unbound_ok: frozenset[str] = frozenset()) -> frozenset[str]:
        found = {name for name, bound in tags.items() if bound <= allowed}
        return frozenset(found | {name for name in unbound_ok if name not in tags})

    flag_tags = {f"{module}.{TYPE_CHECKING}" for module in TYPING_MODULES}
    return Aliases(
        typing=names({f"module:{m}" for m in TYPING_MODULES}, TYPING_MODULES),
        type_checking=names(flag_tags, frozenset({TYPE_CHECKING})),
        importlib=names({"module:importlib"}),
        builtins=names({"module:builtins"}),
        import_module=names({f"importlib.{IMPORT_MODULE}"}),
        dunder_import=names(
            {f"importlib.{DUNDER_IMPORT}", f"builtins.{DUNDER_IMPORT}"},
            frozenset({DUNDER_IMPORT}),
        ),
    )
