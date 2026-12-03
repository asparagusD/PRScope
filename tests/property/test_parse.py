"""Parse totality (TEST_STRATEGY §1, static-only 2, gate G2): any bytes give a tree or one
diagnostic, and any tree gives a ParseOutcome. Nothing raises.

Inputs: arbitrary bytes up to 64 KiB; valid Python sources (this package's own modules and
the catalogue's) mutated at random by deleting, inserting and swapping bytes; and near-Python
text nested thousands deep. Counter-examples found are kept below as permanent unit tests.
"""

from __future__ import annotations

import ast
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

import prscope
from prscope.analysis.imports import extract_imports
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.parser import parse_module
from prscope.model.diagnostics import Diagnostic
from prscope.model.ids import Sha
from prscope.model.imports import PARSE_FAILURE_CODES, ParseOutcome
from support.catalogue import CATALOGUE

PACKAGE = Path(prscope.__file__).parent
CORPUS: tuple[bytes, ...] = tuple(
    sorted(
        {path.read_bytes() for path in PACKAGE.rglob("*.py")}
        | {
            content
            for fixture in CATALOGUE.values()
            for path, content in fixture.base.items()
            if path.endswith(b".py") and isinstance(content, bytes) and len(content) < 65_536
        }
    )
)
BLOB = Sha("0" * 40)


def _total(data: bytes) -> None:
    """The law: a tree or a diagnostic, then a valid outcome; never an exception."""
    tree = parse_module(data, None)
    assert isinstance(tree, (ast.Module, Diagnostic))
    if isinstance(tree, ast.Module):
        outcome = extract_imports(tree)
        assert isinstance(outcome, ParseOutcome)
        assert outcome.analysed or outcome.diagnostics[0].code in PARSE_FAILURE_CODES
    cached = ParseCache().outcome(BLOB, data)
    assert isinstance(cached, (ParseOutcome, Diagnostic))


@st.composite
def mutated_sources(draw: st.DrawFn) -> bytes:
    data = bytearray(draw(st.sampled_from(CORPUS)))
    for _ in range(draw(st.integers(1, 8))):
        size = len(data)
        op = draw(st.sampled_from(("delete", "insert", "swap")))
        at = draw(st.integers(0, size))
        if op == "delete" and size:
            del data[at : at + draw(st.integers(1, 64))]
        elif op == "insert":
            data[at:at] = draw(st.binary(min_size=1, max_size=32))
        elif op == "swap" and size >= 2:
            i, j = sorted(draw(st.integers(0, size - 1)) for _ in range(2))
            data[i], data[j] = data[j], data[i]
    return bytes(data)


OPENERS = ("(", "[", "{1:", "-", "not ", "lambda: ", "f(", "a.", "a+", "a if b else ", "await ")
CLOSERS = {"(": ")", "[": "]", "{1:": "}", "f(": ")"}


@st.composite
def deep_near_python(draw: st.DrawFn) -> bytes:
    opener = draw(st.sampled_from(OPENERS))
    depth = draw(st.integers(0, 4_000))
    closed = draw(st.booleans())
    tail = CLOSERS.get(opener, "") * depth if closed else ""
    prefix = draw(st.sampled_from(("x = ", "", "def f():\n    return ", "import a\n")))
    return (prefix + opener * depth + "1" + tail + "\n").encode()


@settings(deadline=None)
@given(st.binary(max_size=64 * 1024))
def test_arbitrary_bytes_never_raise(data: bytes) -> None:
    _total(data)


@settings(deadline=None)
@given(mutated_sources())
def test_mutated_valid_sources_never_raise(data: bytes) -> None:
    _total(data)


@settings(deadline=None)
@given(deep_near_python())
def test_deep_near_python_never_raises(data: bytes) -> None:
    _total(data)


def test_the_corpus_is_real_python() -> None:
    assert len(CORPUS) > 50
    assert sum(isinstance(parse_module(c, None), ast.Module) for c in CORPUS) > 50
