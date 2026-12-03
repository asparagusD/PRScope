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
            # when there is none, an attribute and no submodule): never a rival to x.
            return []
        return [alias.asname or alias.name for alias in node.names if alias.name != "*"]
    if isinstance(node, ast.ExceptHandler):
        return [node.name] if node.name else []
    return []


def module_bindings(tree: ast.Module) -> tuple[str, ...]:
    """Sorted, unique names bound at module scope."""
    names: set[str] = set()
    stack: list[ast.AST] = list(tree.body)
    while stack:
        node = stack.pop()
        names.update(_bound_by(node))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        for block in _BLOCKS:  # match cases and except handlers are reached as blocks too
            stack.extend(getattr(node, block, ()))
    return tuple(sorted(names))
