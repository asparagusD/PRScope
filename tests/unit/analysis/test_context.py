"""Import contexts (IMPORT_RESOLUTION §8 as amended by ADR-0021, honest-impact 1 and 5)."""

from __future__ import annotations

import ast
import sys
import textwrap
from collections.abc import Callable

import pytest

from prscope.analysis.imports import extract_imports
from prscope.analysis.parser import parse_module
from prscope.git.snapshot import Snapshot
from prscope.model.basis import Basis, Reason
from prscope.model.ids import Sha
from prscope.model.imports import ImportContext
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo

TOP = ImportContext.TOP_LEVEL
TC = ImportContext.TYPE_CHECKING
GUARDED = ImportContext.GUARDED
LOCAL = ImportContext.FUNCTION_LOCAL


def _contexts(source: str) -> dict[str, ImportContext]:
    """module name -> its one context, for a source whose imports name distinct modules."""
    tree = parse_module(textwrap.dedent(source).lstrip("\n").encode(), None)
    assert isinstance(tree, ast.Module)
    outcome = extract_imports(tree)
    found: dict[str, ImportContext] = {}
    for record in outcome.imports:
        assert len(record.context) == 1, "one context per record (ADR-0021)"
        assert record.module is not None
        found[record.module] = record.context[0]
    return found


def test_e15_context_bases_in_one_file() -> None:
    # IMPORT_RESOLUTION E15, with ADR-0021's labels.
    found = _contexts(
        """
        from typing import TYPE_CHECKING
        import fmt
        if TYPE_CHECKING:
            from models import Order
        try:
            import fastjson
        except ImportError:
            fastjson = None
        class Exporter:
            import columns
        def render():
            import charts
        if __name__ == "__main__":
            import cli
        """
    )
    assert found == {
        "typing": TOP,
        "fmt": TOP,
        "models": TC,
        "fastjson": GUARDED,
        "columns": TOP,
        "charts": LOCAL,
        "cli": GUARDED,
    }


@pytest.mark.parametrize(
    ("test", "prelude"),
    [
        ("TYPE_CHECKING", ""),
        ("TYPE_CHECKING", "from typing import TYPE_CHECKING\n"),
        ("TC", "from typing import TYPE_CHECKING as TC\n"),
        ("TC", "from typing_extensions import TYPE_CHECKING as TC\n"),
        ("typing.TYPE_CHECKING", "import typing\n"),
        ("t.TYPE_CHECKING", "import typing as t\n"),
        ("te.TYPE_CHECKING", "import typing_extensions as te\n"),
    ],
)
def test_type_checking_tests_and_their_aliases(test: str, prelude: str) -> None:
    found = _contexts(f"{prelude}if {test}:\n    import only_types\nelse:\n    import fallback\n")
    assert found["only_types"] is TC
    assert found["fallback"] is GUARDED  # the else branch runs at runtime


@pytest.mark.parametrize(
    "test",
    [
        "not TYPE_CHECKING",
        "TYPE_CHECKING or DEBUG",
        "other.TYPE_CHECKING",  # not typing, not an alias of it
        "TC",  # never bound from typing
        "TYPE_CHECKING()",
    ],
)
def test_other_tests_are_only_guarded(test: str) -> None:
    assert _contexts(f"import other\nif {test}:\n    import x\n")["x"] is GUARDED


@pytest.mark.parametrize(
    "prelude",
    [
        "TYPE_CHECKING = os.environ.get('X') == '1'\n",
        "from mypkg.compat import TYPE_CHECKING\n",
        "from typing import TYPE_CHECKING\nTYPE_CHECKING = True\n",
        "def configure():\n    global TYPE_CHECKING\n    TYPE_CHECKING = True\n",
        "import mypkg as typing\n",
    ],
)
def test_a_rebound_type_checking_name_may_run_so_is_only_guarded(prelude: str) -> None:
    # Second opinion, ADR-0021: "never runs" is claimed only for typing's own flag.
    test = "typing.TYPE_CHECKING" if "as typing" in prelude else "TYPE_CHECKING"
    assert _contexts(f"{prelude}if {test}:\n    import x\n")["x"] is GUARDED


def test_elif_type_checking_is_type_checking_and_the_rest_guarded() -> None:
    found = _contexts(
        "if DEBUG:\n    import a\nelif TYPE_CHECKING:\n    import b\nelse:\n    import c\n"
    )
    assert found == {"a": GUARDED, "b": TC, "c": GUARDED}


@pytest.mark.parametrize(
    "block",
    [
        "try:\n    import x\nexcept ImportError:\n    pass\n",
        "try:\n    pass\nexcept ImportError:\n    import x\n",
        "try:\n    pass\nexcept ImportError:\n    pass\nelse:\n    import x\n",
        "try:\n    pass\nfinally:\n    import x\n",
        "try:\n    pass\nexcept* ValueError:\n    import x\n",
        "if VERSION > 3:\n    import x\n",
        "if True:\n    import x\n",  # constants are never evaluated
        "while flag:\n    import x\n",
        "while flag:\n    pass\nelse:\n    import x\n",
        "for item in items:\n    import x\n",
        "for item in items:\n    pass\nelse:\n    import x\n",
        "with lock:\n    import x\n",
        "match command:\n    case 'go':\n        import x\n",
        "if a:\n    class K:\n        import x\n",
    ],
)
def test_module_level_conditional_blocks_are_guarded(block: str) -> None:
    assert _contexts(block) == {"x": GUARDED}


@pytest.mark.parametrize(
    "block",
    [
        "def f():\n    import x\n",
        "async def f():\n    import x\n",
        "class K:\n    def method(self):\n        import x\n",
        "def outer():\n    def inner():\n        import x\n",
        "def f():\n    try:\n        import x\n    except ImportError:\n        pass\n",
        "try:\n    def f():\n        import x\nexcept ImportError:\n    pass\n",
        "if a:\n    def f():\n        import x\n",
        "def f():\n    class K:\n        import x\n",
        "def f():\n    with lock:\n        import x\n",
    ],
)
def test_function_local_wins_over_guarded(block: str) -> None:
    assert _contexts(block) == {"x": LOCAL}


@pytest.mark.parametrize(
    "block",
    [
        "if TYPE_CHECKING:\n    def f():\n        import x\n",
        "def f():\n    if TYPE_CHECKING:\n        import x\n",
        "if TYPE_CHECKING:\n    try:\n        import x\n    except ImportError:\n        pass\n",
    ],
)
def test_type_checking_wins_over_everything(block: str) -> None:
    # Code under TYPE_CHECKING never runs, wherever it sits (ADR-0006: unscored).
    assert _contexts(block) == {"x": TC}


@pytest.mark.parametrize(
    "block",
    [
        "import x\n",
        "class K:\n    import x\n",
        "class K:\n    class Inner:\n        import x\n",
    ],
)
def test_top_level_and_module_level_class_bodies_are_top_level(block: str) -> None:
    assert _contexts(block) == {"x": TOP}


def test_e16_statements_in_different_contexts_stay_separate_records() -> None:
    tree = parse_module(b"import b\ndef f():\n    import b\n", None)
    assert isinstance(tree, ast.Module)
    records = extract_imports(tree).imports
    assert [(r.line, r.context, r.basis) for r in records] == [
        (1, (TOP,), Basis.CONFIRMED),
        (3, (LOCAL,), Basis.CONDITIONAL),
    ]
    assert records[1].reasons == (Reason.LOCAL,)


def test_conditional_imports_fixture_read_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("conditional-imports")
    expected: dict[str, list[tuple[str, int, str]]] = CATALOGUE["conditional-imports"].expected[
        "contexts"
    ]  # type: ignore[assignment]
    found: dict[str, list[tuple[str, int, str]]] = {}
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        for entry in snapshot.python_files():
            if entry.path.value not in expected:
                continue
            content = snapshot.read(entry)
            assert isinstance(content, bytes)
            tree = parse_module(content, entry.path)
            assert isinstance(tree, ast.Module)
            found[entry.path.value] = [
                (r.module or "", r.line, r.context[0].value) for r in extract_imports(tree).imports
            ]
    assert found == expected


LAZY = ImportContext.LAZY


def _marked_lazy(source: str, lazy_lines: set[int]) -> dict[str, ImportContext]:
    """As ``_contexts``, with ``is_lazy`` set by hand on the statements at ``lazy_lines``:
    the 3.15 parser sets it from ``lazy import``; older parsers have no such field."""
    tree = parse_module(textwrap.dedent(source).lstrip("\n").encode(), None)
    assert isinstance(tree, ast.Module)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            vars(node)["is_lazy"] = node.lineno in lazy_lines  # no such field before 3.15
    outcome = extract_imports(tree)
    return {r.module or "": r.context[0] for r in outcome.imports}


def test_a_top_level_lazy_import_is_conditional_lazy() -> None:
    # ADR-0024: loaded on first use of the name, if at all, so never confirmed.
    found = _marked_lazy("import a\nfrom b import c\nimport d\n", {1, 2})
    assert found == {"a": LAZY, "b": LAZY, "d": TOP}
    tree = parse_module(b"import a\n", None)
    assert isinstance(tree, ast.Module)
    vars(tree.body[0])["is_lazy"] = True
    (record,) = extract_imports(tree).imports
    assert (record.basis, record.reasons) == (Basis.CONDITIONAL, (Reason.LAZY,))


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        ("from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import a\n", TC),
        ("with ctx:\n    import a\n", GUARDED),
    ],
)
def test_lazy_never_replaces_another_context(block: str, expected: ImportContext) -> None:
    # A type-checking edge stays unscored (ADR-0006); `lazy` is only ever a top-level tag.
    line = block.count("\n")
    assert _marked_lazy(block, {line})["a"] is expected


def test_without_the_field_nothing_is_lazy() -> None:
    tree = parse_module(b"import a\nfrom b import c\n", None)
    assert isinstance(tree, ast.Module)
    assert all(r.context == (TOP,) for r in extract_imports(tree).imports)


@pytest.mark.skipif(sys.version_info < (3, 15), reason="`lazy import` is 3.15 syntax")
def test_real_lazy_syntax_on_3_15() -> None:
    found = _contexts("lazy import a\nlazy from b import c\nimport d\n")
    assert found == {"a": LAZY, "b": LAZY, "d": TOP}


@pytest.mark.skipif(sys.version_info >= (3, 15), reason="3.15 accepts `lazy import`")
def test_lazy_syntax_is_not_analysed_before_3_15() -> None:
    # The file is not analysed (syntax-error) under the python-version limitation (A16).
    assert not isinstance(parse_module(b"lazy import a\n", None), ast.Module)
