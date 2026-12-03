"""Dynamic imports, expression contexts and empty files (IMPORT_RESOLUTION §8, A27, ADR-0021)."""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Callable

import pytest

from prscope.analysis.imports import extract_imports
from prscope.analysis.parser import parse_module
from prscope.git.snapshot import Snapshot
from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.imports import ImportContext, ImportForm, ParseOutcome
from support.catalogue import CATALOGUE, E17_LOADER
from support.repo_builder import BuiltRepo

DYN = ImportForm.DYNAMIC_LITERAL
TOP, GUARDED, LOCAL = (
    ImportContext.TOP_LEVEL,
    ImportContext.GUARDED,
    ImportContext.FUNCTION_LOCAL,
)


def _outcome(source: str | bytes) -> ParseOutcome:
    data = source if isinstance(source, bytes) else textwrap.dedent(source).lstrip("\n").encode()
    tree = parse_module(data, None)
    assert isinstance(tree, ast.Module)
    return extract_imports(tree)


def _dynamic(source: str) -> list[tuple[str, int, str | None, int, ImportContext]]:
    """(module, level, package, line, context) of each dynamic-literal record."""
    return [
        (r.module or "", r.level, r.package, r.line, r.context[0])
        for r in _outcome(source).imports
        if r.form is DYN
    ]


def test_e17_literals_become_records_and_computed_names_only_sites() -> None:
    outcome = _outcome(E17_LOADER)
    dynamic = [r for r in outcome.imports if r.form is DYN]
    assert [(r.module, r.level, r.package, r.line) for r in dynamic] == [
        ("plugins.csv_export", 0, None, 3),
        ("csv_export", 1, "plugins", 4),
    ]
    assert all(r.basis is Basis.CONDITIONAL for r in dynamic)
    assert all(r.reasons == (Reason.DYNAMIC_LITERAL,) for r in dynamic)
    assert outcome.flags.dynamic_sites == (6, 7)
    assert outcome.flags.has_unresolvable_dynamic_import
    assert outcome.diagnostics == (
        Diagnostic.of(Code.DYNAMIC_IMPORT, line=6),
        Diagnostic.of(Code.DYNAMIC_IMPORT, line=7),
    )
    assert outcome.analysed


@pytest.mark.parametrize(
    ("source", "module"),
    [
        ("import importlib\nimportlib.import_module('a.b')\n", "a.b"),
        ("import importlib as il\nil.import_module('a')\n", "a"),
        ("import importlib.util\nimportlib.import_module('a')\n", "a"),
        ("from importlib import import_module\nimport_module('a')\n", "a"),
        ("from importlib import import_module as im\nim('a')\n", "a"),
        ("import importlib\nimportlib.import_module(name='a')\n", "a"),
        ("__import__('a.b')\n", "a.b"),
        ("import importlib\nimportlib.__import__('a')\n", "a"),
        ("import builtins\nbuiltins.__import__('a')\n", "a"),
        ("__import__('a', globals(), None, ['x'])\n", "a"),
    ],
)
def test_importers_are_found_through_the_files_own_aliases(source: str, module: str) -> None:
    assert [(m, level) for m, level, *_ in _dynamic(source)] == [(module, 0)]
    assert _outcome(source).flags.dynamic_sites == ()


@pytest.mark.parametrize(
    "call",
    [
        "importlib.import_module(f'plugins.{name}')",  # an f-string is computed
        "importlib.import_module('plugins.' + name)",
        "importlib.import_module(name)",
        "importlib.import_module(__name__)",
        "importlib.import_module()",
        "importlib.import_module(*names)",
        "importlib.import_module(**options)",
        "importlib.import_module('.x')",  # relative with no package
        "importlib.import_module('.x', package=base)",  # computed package
        "importlib.import_module('.', package='plugins')",  # names no module
        "importlib.import_module('a-b')",  # not a dotted name
        "importlib.import_module(b'a')",  # bytes, not str
        "__import__('.x')",  # __import__ has no package anchor
        "__import__('a', None, None, [], 1)",  # a level argument
        "__import__('a', level=1)",
    ],
)
def test_anything_but_a_literal_name_is_a_site_and_never_an_edge(call: str) -> None:
    outcome = _outcome(f"import importlib\nx = {call}\n")
    assert [r for r in outcome.imports if r.form is DYN] == []
    assert outcome.flags.dynamic_sites == (2,)
    assert outcome.diagnostics == (Diagnostic.of(Code.DYNAMIC_IMPORT, line=2),)


@pytest.mark.parametrize(
    "source",
    [
        "import_module('a')\n",  # never imported from importlib
        "importlib.import_module('a')\n",  # importlib never imported
        "import importlib\ngetattr(importlib, 'import_module')('a')\n",  # IR §10
        "import importlib\nimportlib = Loader()\nimportlib.import_module('a')\n",
        "__import__ = custom\n__import__('a')\n",
        "from mylib import import_module\nimport_module('a')\n",
        "import importlib\nimportlib.reload(module)\n",
    ],
)
def test_other_callables_are_not_importers(source: str) -> None:
    outcome = _outcome(source)
    assert [r for r in outcome.imports if r.form is DYN] == []
    assert outcome.flags.dynamic_sites == ()


@pytest.mark.parametrize(
    ("source", "context"),
    [
        ("x = __import__('a')\n", TOP),
        ("def f():\n    __import__('a')\n", LOCAL),
        ("f = lambda: __import__('a')\n", LOCAL),
        ("try:\n    __import__('a')\nexcept ImportError:\n    pass\n", GUARDED),
        ("x = __import__('a') if flag else None\n", GUARDED),
        ("x = flag and __import__('a')\n", GUARDED),
        ("x = __import__('a') or None\n", TOP),  # the first operand always runs
        ("x = [__import__('a') for n in names]\n", GUARDED),
        ("x = {n: __import__('a') for n in names}\n", GUARDED),
        ("x = [n for n in __import__('a').items]\n", TOP),  # the first iterable runs
        ("x = [n for m in ms for n in __import__('a').items]\n", GUARDED),
        ("x = (__import__('a') for n in names)\n", LOCAL),  # lazy
        ("def f(x: __import__('a')): pass\n", LOCAL),  # annotations may be deferred
        ("def f() -> __import__('a'): pass\n", LOCAL),
        ("x: __import__('a') = 1\n", LOCAL),
        ("@__import__('a').decorate\ndef f(): pass\n", TOP),  # decorators run at def
        ("def f(x=__import__('a')): pass\n", TOP),  # defaults run at def
        ("if __import__('a').ready:\n    pass\n", TOP),  # the test always runs
        ("with __import__('a').lock:\n    pass\n", TOP),
    ],
)
def test_dynamic_calls_take_the_context_where_they_run(source: str, context: ImportContext) -> None:
    assert [c for *_, c in _dynamic(source)] == [context]


def test_dynamic_sites_merge_per_line_and_count_toward_the_cap() -> None:
    outcome = _outcome("import importlib\nimportlib.import_module(a); importlib.import_module(b)\n")
    assert outcome.flags.dynamic_sites == (2,)
    assert len(outcome.diagnostics) == 1


@pytest.mark.parametrize(
    ("source", "empty"),
    [
        (b"", True),
        (b'"""Package docstring."""\n', True),
        (b'# a comment\n"""Docstring."""\n# another\n', True),
        (b"# only comments\n", True),
        (b"pass\n", False),
        (b"x = 1\n", False),
        (b'"""Doc."""\nfrom .core import Engine\n', False),
        (b"'''Doc.'''\n'''A second string.'''\n", False),
        (b"1\n", False),
    ],
)
def test_effectively_empty_is_a_docstring_and_comments_only(source: bytes, empty: bool) -> None:
    assert _outcome(source).flags.is_effectively_empty is empty


def test_dynamic_imports_fixture_read_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("dynamic-imports")
    expected = CATALOGUE["dynamic-imports"].expected
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        outcomes: dict[str, ParseOutcome] = {}
        for entry in snapshot.python_files():
            content = snapshot.read(entry)
            assert isinstance(content, bytes)
            tree = parse_module(content, entry.path)
            assert isinstance(tree, ast.Module)
            outcomes[entry.path.value] = extract_imports(tree)
    loader = outcomes["src/loader.py"]
    assert [
        (r.module, r.level, r.package, r.line) for r in loader.imports if r.form is DYN
    ] == expected["dynamic"]
    assert list(loader.flags.dynamic_sites) == expected["sites"]
    empty = sorted(path for path, o in outcomes.items() if o.flags.is_effectively_empty)
    assert empty == expected["effectively_empty"]
