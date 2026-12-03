"""Inert or active `__init__.py` changes (ADR-0016, RISK_MODEL §2): only docstrings and
constant assignments to a closed list of dunder names may differ, compared in order."""

from __future__ import annotations

import pytest

from prscope.analysis.init_change import is_active

BASE = b'"""Package."""\nfrom .core import Engine\n__version__ = "1.0"\n'


@pytest.mark.parametrize(
    "after",
    [
        b'"""Package."""\nfrom .core import Engine\n__version__ = "1.1"\n',  # version bump
        b'"""New text."""\nfrom .core import Engine\n__version__ = "1.0"\n',  # docstring
        BASE + b'__all__ = ["Engine"]\n',  # a constant list
        BASE + b"__version_info__ = (1, 1)\n",  # a constant tuple
        BASE + b'__author__: str = "a"\n',  # annotated with a name
        BASE + b'__license__: "str" = "MIT"\n',  # annotated with a string
        BASE + b'__copyright__ = "c"\n__email__ = "e"\n',
        BASE + b"# only a comment\n",
        b'"""Package."""\n\nfrom .core import Engine  # moved\n__version__ = "1.0"\n',
    ],
)
def test_inert_changes(after: bytes) -> None:
    assert is_active(BASE, after) is False


@pytest.mark.parametrize(
    "after",
    [
        BASE + b"from . import _compat\n_compat.patch()\n",  # R8
        b'"""Package."""\nfrom .core import Engine, Other\n__version__ = "1.0"\n',
        b'"""Package."""\n__version__ = "1.0"\n',  # an import removed
        BASE + b"__version__ = make_version()\n",  # a call, not a constant
        BASE + b"__all__ = [name for name in dir()]\n",  # not a list of constants
        BASE + b'version = "2"\n',  # not a dunder of the closed list
        BASE + b'__title__ = "x"\n',  # a dunder outside the closed list
        BASE + b'__version__ = __author__ = "2"\n',  # two targets
        BASE + b"__author__: typing.Any = 1\n",  # annotation is not a name or string
        BASE + b"__author__: str\n",  # no value
        BASE + b"print(1)\n",
        b'"""Package."""\n__version__ = "1.0"\nfrom .core import Engine\nfrom .b import B\n',
    ],
)
def test_active_changes(after: bytes) -> None:
    assert is_active(BASE, after) is True


def test_reordered_statements_are_active() -> None:
    before = b"import a\nimport b\n"
    assert is_active(before, b"import b\nimport a\n") is True


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (None, b""),  # added
        (b"", None),  # deleted
        (BASE, b"def broken(:\n"),  # does not parse at head
        (b"def broken(:\n", BASE),  # did not parse at the merge-base
        (BASE, b"\x00"),  # NUL bytes
        (BASE, b"x = " + b"+".join([b"1"] * 2_000) + b"\n"),  # deeper than max_ast_depth
    ],
)
def test_added_deleted_and_unparsable_are_active(before: bytes | None, after: bytes | None) -> None:
    assert is_active(before, after) is True


def test_deep_but_allowed_code_is_compared_without_recursion() -> None:
    # A 900-term sum nests 900 BinOp nodes; brackets stop at the tokenizer's 200 levels.
    deep = b"x = " + b"+".join([b"1"] * 900) + b"\n"
    assert is_active(BASE + deep, BASE + deep + b'__version__ = "2"\n') is False
