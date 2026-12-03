"""Dynamic imports: calls to importlib.import_module and __import__ (IMPORT_RESOLUTION §8, A27).

A call is an importer only when its callee is one of the file's own names for them
(``analysis.aliases``); ``getattr(importlib, "import_module")`` and other indirections are
not recognised (IR §10). For an importer call:

- **Literal.** The name is a ``str`` constant holding a dotted name. For
  ``import_module``, a relative name (leading dots) also needs a ``str`` constant
  ``package=``, which becomes the anchor (ADR-0020). ``__import__`` has no anchor, so its
  relative names and any ``level`` argument count as computed.
- **Computed.** Anything else (an f-string, a variable, concatenation, ``*args``): the call's
  line is a dynamic-import site. No module is ever guessed from it.

Nothing is evaluated: only constants written in the source are read.
"""

from __future__ import annotations

import ast
from typing import NamedTuple

from prscope.analysis.aliases import DUNDER_IMPORT, IMPORT_MODULE, Aliases


class Literal(NamedTuple):
    module: str
    level: int
    package: str | None


def _dotted(name: object) -> bool:
    return isinstance(name, str) and all(part.isidentifier() for part in name.split("."))


def _importer(func: ast.expr, aliases: Aliases) -> str | None:
    """IMPORT_MODULE, DUNDER_IMPORT, or None when the callee is not an importer."""
    if isinstance(func, ast.Name):
        if func.id in aliases.import_module:
            return IMPORT_MODULE
        if func.id in aliases.dunder_import:
            return DUNDER_IMPORT
        return None
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        owner = func.value.id
        if func.attr == IMPORT_MODULE and owner in aliases.importlib:
            return IMPORT_MODULE
        if func.attr == DUNDER_IMPORT and owner in aliases.importlib | aliases.builtins:
            return DUNDER_IMPORT
    return None


def _argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    if len(call.args) > position:
        return call.args[position]
    return next((k.value for k in call.keywords if k.arg == keyword), None)


def _constant(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def read_call(call: ast.Call, aliases: Aliases) -> Literal | bool:
    """A literal import, True for a computed one (a site), or False if not an importer."""
    kind = _importer(call.func, aliases)
    if kind is None:
        return False
    if any(isinstance(a, ast.Starred) for a in call.args) or any(
        k.arg is None for k in call.keywords
    ):
        return True
    name = _constant(_argument(call, 0, "name"))
    if name is None:
        return True
    module = name.lstrip(".")
    level = len(name) - len(module)
    if not module or not _dotted(module):
        return True
    if kind == DUNDER_IMPORT:
        has_level = _argument(call, 4, "level") is not None
        return True if level or has_level else Literal(module, 0, None)
    if not level:
        return Literal(module, 0, None)
    package = _constant(_argument(call, 1, "package"))
    if package is None or not package or not _dotted(package):
        return True
    return Literal(module, level, package)
