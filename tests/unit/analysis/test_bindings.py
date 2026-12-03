"""Module-level bindings, for IMPORT_RESOLUTION §10's attribute-or-submodule rule (ADR-0005).

A name counts when the module binds it at module scope, including inside module-level
``if``, ``try``, ``with``, ``for``, ``while`` and ``match`` blocks: when it is unclear whether
the attribute exists, the weaker claim is the conditional edge (honest-impact 5).
"""

from __future__ import annotations

import ast
import sys

import pytest

from prscope.analysis.imports import extract_imports
from prscope.model.imports import FileFlags


def _bindings(source: str) -> tuple[str, ...]:
    return extract_imports(ast.parse(source)).flags.bindings


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("config = load()\n", ("config",)),  # E8 variant c
        ("DEFAULT_TIMEOUT = 5\n", ("DEFAULT_TIMEOUT",)),  # E3
        ("a = b = 1\nc, (d, *e) = f\n[g] = h\n", ("a", "b", "c", "d", "e", "g")),
        ("x: int = 1\ny: int\n", ("x",)),  # an annotation alone binds nothing
        ("n += 1\n", ("n",)),
        ("def f():\n    inner = 1\n", ("f",)),
        ("async def g():\n    pass\n", ("g",)),
        ("class C:\n    attr = 1\n", ("C",)),
        ("import a.b.c\nimport x as y\n", ("a", "y")),
        ("from .core import Engine\nfrom m import n as o\n", ("Engine", "o")),
        ("from m import *\n", ()),  # names behind a star import are not seen (IR §10)
        ("from . import users\nfrom .. import up\n", ("up",)),  # `from . import x` is x itself (E7)
        (
            "from . import legacy as users\nfrom . import same as same\n",
            ("users",),
        ),  # an alias rebinds
        ("if (found := probe()):\n    pass\n[y := 1]\n", ("found", "y")),  # module-level walrus
        ("def f():\n    (inner := 1)\nlam = lambda: (z := 2)\n", ("f", "lam")),  # not in functions
        (
            "match v:\n    case [first, *rest]:\n        pass\n"
            "    case {'k': 1, **extra} as whole:\n        pass\n",
            ("extra", "first", "rest", "whole"),
        ),  # match captures
        ("if FLAG:\n    p = 1\nelse:\n    q = 2\n", ("p", "q")),
        ("try:\n    import fast\nexcept ImportError as err:\n    fast = None\n", ("err", "fast")),
        ("with open(f) as (h, i):\n    j = 1\n", ("h", "i", "j")),
        ("for k in r:\n    pass\nelse:\n    l2 = 1\nwhile w:\n    m2 = 1\n", ("k", "l2", "m2")),
        ("match v:\n    case 1:\n        z = 1\n", ("z",)),
        ("obj.attr = 1\nseq[0] = 2\n", ()),  # attribute and item targets bind no module name
        ('"""Docstring only."""\n', ()),
    ],
)
def test_ir10_module_level_bindings(source: str, expected: tuple[str, ...]) -> None:
    assert _bindings(source) == expected


@pytest.mark.skipif(sys.version_info < (3, 12), reason="`type X = ...` is Python 3.12 syntax")
def test_ir10_a_type_alias_is_a_binding() -> None:
    assert _bindings("type users = list[int]\n") == ("users",)


def test_ir10_bindings_are_sorted_and_unique() -> None:
    assert _bindings("b = 1\na = 2\nb = 3\n") == ("a", "b")


def test_ir10_bindings_are_found_without_recursion_in_deep_blocks() -> None:
    depth = 90  # the tokenizer allows 100 indentation levels; nested ifs at module scope
    source = "".join("    " * i + "if x:\n" for i in range(depth)) + "    " * depth + "deep = 1\n"
    assert _bindings(source) == ("deep",)


def test_ir10_bindings_must_be_sorted_unique_identifiers() -> None:
    with pytest.raises(ValueError):
        FileFlags(bindings=("b", "a"))
    with pytest.raises(ValueError):
        FileFlags(bindings=("not a name",))
