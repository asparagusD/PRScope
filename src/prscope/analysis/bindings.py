"""Names a module binds at module scope (IMPORT_RESOLUTION §10, ADR-0005).

For ``from a.b import c``, Python looks for an attribute ``c`` of ``a.b`` before it imports
the submodule. When ``a/b/__init__.py`` binds ``c`` and ``a/b/c.py`` exists, the submodule
edge is only ``conditional`` (``attribute-or-submodule``). Module-level ``if``, ``try``,
``with``, loop and ``match`` blocks count too: whether they run is unknown, and the
conditional edge is the weaker claim (honest-impact 5). Function and class bodies do not.
Names reached only through ``from m import *`` or a module ``__getattr__`` are not seen.

Iterative, with an explicit stack (static-only 4, ADR-0022).
"""

from __future__ import annotations

import ast

# Statement fields that hold nested module-scope statements.
_BLOCKS = ("body", "orelse", "finalbody", "handlers", "cases")


def _target_names(target: ast.expr) -> list[str]:
    """Names bound by an assignment target: a name, or names inside tuples, lists and
    starred targets. Attribute and item targets bind no module-level name."""
    names: list[str] = []
    stack: list[ast.expr] = [target]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Tuple | ast.List):
            stack.extend(node.elts)
        elif isinstance(node, ast.Starred):
            stack.append(node.value)
    return names


def _bound_by(node: ast.AST) -> list[str]:
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return [node.name]
    if isinstance(node, ast.Assign):
        return [name for target in node.targets for name in _target_names(target)]
    if isinstance(node, ast.AnnAssign):
        return _target_names(node.target) if node.value is not None else []
    if isinstance(node, ast.AugAssign | ast.For | ast.AsyncFor):
        return _target_names(node.target)
    if isinstance(node, ast.With | ast.AsyncWith):
        return [
            n
            for item in node.items
            if item.optional_vars
            for n in _target_names(item.optional_vars)
        ]
    if isinstance(node, ast.Import):
        return [(alias.asname or alias.name).partition(".")[0] for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        if node.level == 1 and node.module is None:
            # In an __init__.py, `from . import x` binds the package's own submodule x (or,
            # when there is none, an attribute and no submodule): never a rival to x. An
            # alias does rebind: `from . import legacy as users` makes `users` the legacy
            # module, a rival to users.py (ADR-0023).
            return [a.asname for a in node.names if a.asname and a.asname != a.name]
        return [alias.asname or alias.name for alias in node.names if alias.name != "*"]
    if isinstance(node, ast.ExceptHandler):
        return [node.name] if node.name else []
    if _TYPE_ALIAS is not None and isinstance(node, _TYPE_ALIAS):  # `type X = ...`, 3.12+
        name = getattr(node, "name", None)  # an ast.Name; TypeAlias is missing on 3.11
        return _target_names(name) if isinstance(name, ast.expr) else []
    if isinstance(node, ast.match_case):
        return _capture_names(node.pattern)
    return []


_TYPE_ALIAS: type[ast.AST] | None = getattr(ast, "TypeAlias", None)


def _capture_names(pattern: ast.pattern) -> list[str]:
    """Names a match pattern captures: `x`, `[*rest]`, `{**extra}` and `... as whole`."""
    names: list[str] = []
    stack: list[ast.AST] = [pattern]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.MatchAs | ast.MatchStar) and node.name:
            names.append(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            names.append(node.rest)
        stack.extend(
            child for child in ast.iter_child_nodes(node) if isinstance(child, ast.pattern)
        )
    return names


def _walrus_names(node: ast.AST) -> list[str]:
    """Targets of `:=` in the expressions a module-scope statement evaluates there, including
    comprehensions (which bind in the enclosing scope) but not lambdas or nested blocks."""
    names: list[str] = []
    stack = [c for c in ast.iter_child_nodes(node) if not isinstance(c, _NESTED)]
    while stack:
        child = stack.pop()
        if isinstance(child, ast.NamedExpr):
            names.extend(_target_names(child.target))
        stack.extend(c for c in ast.iter_child_nodes(child) if not isinstance(c, _NESTED))
    return names


# Children whose code runs in another scope or is reached as a block of its own.
_NESTED = (ast.stmt, ast.Lambda, ast.excepthandler, ast.match_case)


def module_bindings(tree: ast.Module) -> tuple[str, ...]:
    """Sorted, unique names bound at module scope."""
    names: set[str] = set()
    stack: list[ast.AST] = list(tree.body)
    while stack:
        node = stack.pop()
        names.update(_bound_by(node))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue  # decorators and defaults may still hold `:=`, but rarely; see ADR-0023
        names.update(_walrus_names(node))
        for block in _BLOCKS:  # match cases and except handlers are reached as blocks too
            stack.extend(getattr(node, block, ()))
    return tuple(sorted(names))
