"""Guarded parsing of untrusted bytes (static-only 1–3 and 9, THREAT_MODEL T1 and T7)."""

from __future__ import annotations

import ast
import subprocess
import sys
import warnings
from collections.abc import Callable
from pathlib import Path

import pytest

from prscope.analysis import parser
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.parser import PLACEHOLDER_FILENAME, parse_module
from prscope.git.snapshot import Snapshot
from prscope.model.diagnostics import REMEDY, Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import IngestPolicy
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo

PATH = RepoPath("src/app/x.py")


def _failure(data: bytes, **kw: object) -> Diagnostic:
    result = parse_module(data, PATH, **kw)  # type: ignore[arg-type]
    assert isinstance(result, Diagnostic), "expected the parse to be refused"
    assert result.path == PATH
    return result


def test_valid_source_gives_a_module() -> None:
    tree = parse_module(b'"""Doc."""\nimport os\nfrom .a import b\n', PATH)
    assert isinstance(tree, ast.Module)
    assert [type(node) for node in tree.body] == [ast.Expr, ast.Import, ast.ImportFrom]


def test_a_syntax_error_keeps_its_line_and_never_its_text() -> None:
    secret = b"SECRET_TOKEN_TEXT"
    failure = _failure(b"x = 1\ny = 2\ndef broken(:\n    " + secret + b"\n")
    assert (failure.code, failure.line, failure.detail) == (Code.SYNTAX_ERROR, 3, "SyntaxError")
    assert secret.decode() not in repr(failure)


def test_indentation_errors_are_syntax_errors_named_by_type() -> None:
    failure = _failure(b"if x:\npass\n")
    assert (failure.code, failure.line, failure.detail) == (
        Code.SYNTAX_ERROR,
        2,
        "IndentationError",
    )


@pytest.mark.parametrize("data", [b"x = 1\x00\n", b"\x00", b"# comment\n'a\x00b'\n"])
def test_nul_bytes_are_named_the_same_on_every_python(data: bytes) -> None:
    # 3.11 raises ValueError and 3.12+ SyntaxError (whatsnew 3.12), so NUL is checked first.
    failure = _failure(data)
    # No exception is raised, so the detail names none.
    assert (failure.code, failure.line, failure.detail) == (Code.NULL_BYTES, None, "")


def test_one_hundred_thousand_nested_parentheses_are_refused() -> None:
    failure = _failure(b"(" * 100_000 + b"1" + b")" * 100_000)
    assert failure.code is Code.SYNTAX_ERROR  # the tokenizer's nesting limit


@pytest.mark.parametrize(
    "data",
    [
        b"x = " + b"a+" * 100_000 + b"a\n",
        b"x = a" + b".b" * 100_000 + b"\n",
        b"x = " + b"-" * 100_000 + b"1\n",
        b"x = " + b"not " * 100_000 + b"1\n",
    ],
)
def test_parser_depth_limits_become_too_deep(data: bytes) -> None:
    # Where the refusal happens depends on the platform (likely its C stack): Windows raises
    # RecursionError or MemoryError inside ast.parse, while Linux 3.15 parses all 100,000
    # levels (CI run 47157835062) and max_ast_depth refuses the tree (ADR-0022). The
    # verdict is the same everywhere: too-deep, and no exception escapes.
    outcome = ParseCache().outcome(Sha("0" * 40), data)
    assert not isinstance(outcome, Diagnostic)
    assert [(d.code, d.line) for d in outcome.diagnostics] == [(Code.TOO_DEEP, None)]
    assert outcome.diagnostics[0].detail in {"RecursionError", "MemoryError", "max_ast_depth"}


def test_deep_inputs_never_crash_the_interpreter() -> None:
    # A hard crash cannot be caught in-process, so this runs in a child, on every CI Python.
    child = (
        "import sys\n"
        "from prscope.analysis.parser import parse_module\n"
        "n = 100_000\n"
        "cases = [b'(' * n + b')' * n, b'x=' + b'-' * n + b'1', b'x=' + b'a+' * n + b'a',\n"
        "         b'x=a' + b'.b' * n, b'x=f' + b'()' * n, b'x=a' + b'[0]' * n,\n"
        "         b'x=' + b'lambda: ' * n + b'1', b'x=' + b'a if b else ' * 80_000 + b'c',\n"
        "         b'x=' + b'a**' * n + b'a', b'x=' + b'{1:' * n + b'1' + b'}' * n]\n"
        "for data in cases:\n"
        "    parse_module(data, None)\n"
        "print('survived')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-c", child], capture_output=True, timeout=300, check=False
    )
    assert (proc.returncode, proc.stdout.strip(), proc.stderr) == (0, b"survived", b"")


class _Untouchable(bytes):
    """Bytes whose content must not be looked at: only its length may be read."""

    def __contains__(self, item: object) -> bool:
        raise AssertionError("content was scanned")

    def find(self, *args: object) -> int:
        raise AssertionError("content was scanned")


def test_an_oversize_file_is_refused_unread(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the parser was called")

    monkeypatch.setattr(ast, "parse", refuse)
    failure = _failure(_Untouchable(b"x" * 2_000_000))
    assert (failure.code, failure.detail) == (Code.TOO_LARGE, "2000000")
    small = IngestPolicy(max_file_bytes=10)
    assert _failure(b"x = 1234567\n", policy=small).code is Code.TOO_LARGE


def test_latin1_with_a_declared_encoding_parses() -> None:
    tree = parse_module(b"# -*- coding: latin-1 -*-\nname = '\xe9t\xe9'\n", PATH)
    assert isinstance(tree, ast.Module)
    value = tree.body[0].value  # type: ignore[attr-defined]
    assert value.value == "été"


def test_undeclared_latin1_is_a_decode_error() -> None:
    failure = _failure(b"name = '\xe9t\xe9'\n")
    assert (failure.code, failure.detail) == (Code.DECODE_ERROR, "UnicodeDecodeError")


def test_an_unknown_declared_encoding_is_a_decode_error() -> None:
    failure = _failure(b"# coding: no-such-codec-xyz\nx = 1\n")
    assert (failure.code, failure.line, failure.detail) == (Code.DECODE_ERROR, None, "LookupError")


def test_a_byte_order_mark_is_honoured() -> None:
    tree = parse_module(b"\xef\xbb\xbfname = '\xc3\xa9'\n", PATH)
    assert isinstance(tree, ast.Module)
    assert tree.body[0].value.value == "é"  # type: ignore[attr-defined]


def test_a_bom_that_contradicts_the_declaration_is_a_decode_error() -> None:
    failure = _failure(b"\xef\xbb\xbf# coding: latin-1\nx = 1\n")
    assert (failure.code, failure.detail) == (Code.DECODE_ERROR, "SyntaxError")


# Syntax added after 3.11, with the version that first accepts it.
NEWER_SYNTAX = [
    ((3, 12), b"type Alias = int\n"),  # PEP 695
    ((3, 14), b"try:\n    pass\nexcept A, B:\n    pass\n"),  # PEP 758
    ((3, 14), b"x = t'hello'\n"),  # PEP 750
]


@pytest.mark.parametrize(("since", "data"), NEWER_SYNTAX)
def test_syntax_from_a_newer_python_is_a_diagnostic_with_a_remedy(
    since: tuple[int, int], data: bytes
) -> None:
    if sys.version_info >= since:
        assert isinstance(parse_module(data, PATH), ast.Module)
        return
    assert _failure(data).code is Code.SYNTAX_ERROR
    assert "newest Python" in REMEDY[Code.SYNTAX_ERROR]


def test_warnings_from_the_file_never_escape(capfd: pytest.CaptureFixture[str]) -> None:
    source = b'x = "\\d"\n' + b"y = 1 is 1\n"  # invalid escape; `is` with a literal
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert isinstance(parse_module(source, PATH), ast.Module)
        with warnings.catch_warnings():
            warnings.simplefilter("error")  # as under `python -W error`
            assert isinstance(parse_module(source, PATH), ast.Module)
    assert caught == []
    assert capfd.readouterr() == ("", "")


def test_the_parser_never_sees_the_real_path(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[object] = []
    real = ast.parse

    def spy(source: object, filename: object = "<unknown>", *a: object, **k: object) -> object:
        seen.append((type(source), filename))
        return real(source, filename, *a, **k)  # type: ignore[call-overload]

    monkeypatch.setattr(ast, "parse", spy)
    parse_module(b"x = 1\n", PATH)
    assert seen == [(bytes, PLACEHOLDER_FILENAME)]
    assert PATH.value not in PLACEHOLDER_FILENAME


def test_an_unexpected_exception_is_an_internal_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*args: object, **kwargs: object) -> None:
        raise SystemError("parser defect")

    monkeypatch.setattr(ast, "parse", explode)
    failure = _failure(b"x = 1\n")
    assert (failure.code, failure.line, failure.detail) == (
        Code.INTERNAL_ERROR,
        None,
        "SystemError",
    )


def test_the_module_uses_no_compile_or_eval() -> None:
    names = {
        node.id
        for node in ast.walk(ast.parse(Path(parser.__file__).read_bytes()))
        if isinstance(node, ast.Name)
    }
    assert not names & {"compile", "eval", "exec", "__import__"}


@pytest.mark.parametrize("name", ["syntax-error", "hostile-content"])
def test_catalogue_files_read_from_git_give_their_expected_results(
    name: str, repo: Callable[[str], BuiltRepo]
) -> None:
    built = repo(name)
    expected = CATALOGUE[name].expected
    since: dict[str, tuple[int, int]] = expected["parse_since"]  # type: ignore[assignment]
    found: dict[str, str] = {}
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        for entry in snapshot.python_files():
            content = snapshot.read(entry)
            result = (
                content if isinstance(content, Diagnostic) else parse_module(content, entry.path)
            )
            found[entry.path.value] = result.code.value if isinstance(result, Diagnostic) else "ok"
    wanted = dict(expected["parse"])  # type: ignore[call-overload]
    for path, version in since.items():
        if sys.version_info >= version:
            wanted[path] = "ok"
    assert found == wanted
