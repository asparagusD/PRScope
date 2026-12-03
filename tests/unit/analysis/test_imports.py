"""Import extraction for every statement form (SPEC §5 F2 and §9, IMPORT_RESOLUTION §12)."""

from __future__ import annotations

import ast
import textwrap

import pytest

from prscope.analysis.imports import extract_imports
from prscope.analysis.parser import parse_module
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import (
    FileFlags,
    ImportForm,
    ImportRecord,
    ParseOutcome,
)
from prscope.model.policy import DEFAULT_PARSE, ParsePolicy

IM, FR, ST = ImportForm.IMPORT, ImportForm.FROM, ImportForm.STAR
Row = tuple[ImportForm, str | None, tuple[str, ...], int, int]  # form, module, names, level, line


def _rows(source: str, policy: ParsePolicy = DEFAULT_PARSE) -> list[Row]:
    tree = parse_module(textwrap.dedent(source).lstrip("\n").encode(), None)
    assert isinstance(tree, ast.Module)
    outcome = extract_imports(tree, policy)
    assert outcome.analysed
    records = outcome.imports
    assert list(records) == sorted(records, key=ImportRecord.sort_key)
    return [(r.form, r.module, r.names, r.level, r.line) for r in records]


def test_spec_f2_forms() -> None:
    # SPEC §5 F2 "Import forms that must be handled", in order, one per line.
    assert _rows(
        """
        import os
        import requests
        import auth
        import app.services.payment
        import app.services.payment as pay
        from app.models import User
        from app.services import payment
        from .database import get_connection
        from ..services.payment import process_payment
        from . import utils
        from .. import config
        from app.models import *
        """
    ) == [
        (IM, "os", (), 0, 1),
        (IM, "requests", (), 0, 2),
        (IM, "auth", (), 0, 3),
        (IM, "app.services.payment", (), 0, 4),  # line 5 is the same import: first line kept
        (FR, "app.models", ("User",), 0, 6),
        (FR, "app.services", ("payment",), 0, 7),
        (FR, "database", ("get_connection",), 1, 8),
        (FR, "services.payment", ("process_payment",), 2, 9),
        (FR, None, ("utils",), 1, 10),
        (FR, None, ("config",), 2, 11),
        (ST, "app.models", (), 0, 12),
    ]


def test_import_a_comma_b_gives_one_record_per_name() -> None:
    assert _rows("import a, b.c as d, e\n") == [
        (IM, "a", (), 0, 1),
        (IM, "b.c", (), 0, 1),
        (IM, "e", (), 0, 1),
    ]


def test_from_lists_keep_source_order_and_drop_aliases() -> None:
    # IR E3: a parenthesised, multi-line list mixing a submodule and an attribute.
    assert _rows(
        """
        from app.services import (
            payment as pay,
            DEFAULT_TIMEOUT,
        )
        from a.b import c, d
        from a.b import d, c
        from x import y as z, y
        """
    ) == [
        (FR, "app.services", ("payment", "DEFAULT_TIMEOUT"), 0, 1),
        (FR, "a.b", ("c", "d"), 0, 5),
        (FR, "a.b", ("d", "c"), 0, 6),
        (FR, "x", ("y",), 0, 7),
    ]


@pytest.mark.parametrize(
    ("source", "row"),
    [
        ("from .database import get_connection\n", (FR, "database", ("get_connection",), 1, 1)),
        ("from . import users\n", (FR, None, ("users",), 1, 1)),  # IR E7
        ("from ... import y\n", (FR, None, ("y",), 3, 1)),  # IR E9: beyond top, still recorded
        ("from .....deep.mod import n\n", (FR, "deep.mod", ("n",), 5, 1)),
        ("from . import *\n", (ST, None, (), 1, 1)),
        ("from ..pkg import *\n", (ST, "pkg", (), 2, 1)),
    ],
)
def test_relative_forms_with_any_number_of_dots(source: str, row: Row) -> None:
    assert _rows(source) == [row]


def test_future_imports_are_ignored() -> None:
    assert _rows("from __future__ import annotations\nimport a\n") == [(IM, "a", (), 0, 2)]


def test_imports_anywhere_in_the_tree_are_found() -> None:
    # IR E15's positions; test_context.py checks their contexts.
    assert _rows(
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
        with open(__file__) as handle:
            import inside_with
        async def run():
            async with lock:
                import inside_async
        match command:
            case "go":
                import inside_match
        """
    ) == [
        (FR, "typing", ("TYPE_CHECKING",), 0, 1),
        (IM, "fmt", (), 0, 2),
        (FR, "models", ("Order",), 0, 4),
        (IM, "fastjson", (), 0, 6),
        (IM, "columns", (), 0, 10),
        (IM, "charts", (), 0, 12),
        (IM, "cli", (), 0, 14),
        (IM, "inside_with", (), 0, 16),
        (IM, "inside_async", (), 0, 19),
        (IM, "inside_match", (), 0, 22),
    ]


def test_duplicates_in_one_context_keep_the_first_line() -> None:
    # IR E16 plus a repeat: the two top-level statements merge; the local one stays.
    assert _rows("import b\ndef f():\n    import b\nimport b\n") == [
        (IM, "b", (), 0, 1),
        (IM, "b", (), 0, 3),
    ]


@pytest.mark.parametrize(
    ("example", "source", "rows"),
    [
        ("E1", "from auth import verify_token\n", [(FR, "auth", ("verify_token",), 0, 1)]),
        ("E2", "import a.b.c as abc\n", [(IM, "a.b.c", (), 0, 1)]),
        ("E4", "from app.models import *\n", [(ST, "app.models", (), 0, 1)]),
        ("E6", "from ..services.payment import process_payment\n",
         [(FR, "services.payment", ("process_payment",), 2, 1)]),
        ("E8", "from .. import config\n", [(FR, None, ("config",), 2, 1)]),
        ("E10", "import ns.mod\nfrom ns import plugin\n",
         [(IM, "ns.mod", (), 0, 1), (FR, "ns", ("plugin",), 0, 2)]),
        ("E11", "import os\nimport requests\nimport numpy as np\n"
         "from utils import requests as http\n",
         [(IM, "numpy", (), 0, 3), (IM, "os", (), 0, 1), (IM, "requests", (), 0, 2),
          (FR, "utils", ("requests",), 0, 4)]),
        ("E13", "from app.missing import x\nimport app.b.c\n",
         [(FR, "app.missing", ("x",), 0, 1), (IM, "app.b.c", (), 0, 2)]),
        ("E18", "from .core import Engine\n", [(FR, "core", ("Engine",), 1, 1)]),
        ("E21", "from typing import TYPE_CHECKING\nimport a.b.c\nif TYPE_CHECKING:\n"
         "    from a import Thing\n",
         [(FR, "typing", ("TYPE_CHECKING",), 0, 1), (IM, "a.b.c", (), 0, 2),
          (FR, "a", ("Thing",), 0, 4)]),
    ],
)  # fmt: skip
def test_import_resolution_worked_examples(example: str, source: str, rows: list[Row]) -> None:
    assert sorted(_rows(source), key=lambda r: (r[4], r[1] or "")) == sorted(
        rows, key=lambda r: (r[4], r[1] or "")
    ), example


def test_records_sort_by_line_then_module() -> None:
    rows = _rows("import z, a\nfrom m import x\n")
    assert [(r[4], r[1]) for r in rows] == [(1, "a"), (1, "z"), (2, "m")]


def test_five_thousand_imports_are_all_extracted() -> None:
    source = "".join(f"import m{i}\n" for i in range(5_000))
    rows = _rows(source)
    assert len(rows) == 5_000 == DEFAULT_PARSE.max_imports_per_file
    assert rows[0] == (IM, "m0", (), 0, 1) and rows[-1] == (IM, "m4999", (), 0, 5_000)


def test_more_imports_than_the_cap_is_too_many_imports() -> None:
    tree = parse_module(b"".join(b"import m%d\n" % i for i in range(5_001)), None)
    assert isinstance(tree, ast.Module)
    failure = Diagnostic.of(Code.TOO_MANY_IMPORTS, detail="max_imports_per_file")
    assert extract_imports(tree) == ParseOutcome((), FileFlags(), (failure,), False)


def test_the_cap_counts_statements_before_duplicates_merge() -> None:
    tree = parse_module(b"import a\n" * 4, None)
    assert isinstance(tree, ast.Module)
    small = ParsePolicy(max_imports_per_file=3)
    assert not extract_imports(tree, small).analysed
    assert extract_imports(tree, ParsePolicy(max_imports_per_file=4)).analysed


def test_a_ten_thousand_level_expression_is_walked_without_recursion() -> None:
    # Built directly, so the parser's own limits do not decide the test; far deeper than
    # Python's default recursion limit of 1,000.
    expression: ast.expr = ast.Constant(1)
    for _ in range(10_000):
        expression = ast.BinOp(left=expression, op=ast.Add(), right=ast.Constant(1))
    # Locations are set by hand: ast.fix_missing_locations is itself recursive.
    body: list[ast.stmt] = [
        ast.Assign(targets=[ast.Name("x", ast.Store())], value=expression, lineno=1),
        ast.Import(names=[ast.alias("deep_after")], lineno=2),
    ]
    tree = ast.Module(body=body, type_ignores=[])
    deep_enough = ParsePolicy(max_ast_depth=20_000)  # the walk itself must not recurse
    records = extract_imports(tree, deep_enough).imports
    assert [(r.module, r.line) for r in records] == [("deep_after", 2)]
    failure = Diagnostic.of(Code.TOO_DEEP, detail="max_ast_depth")
    assert extract_imports(tree) == ParseOutcome((), FileFlags(), (failure,), False)


def _unary_chain(operators: int) -> ast.Module:
    # Module 0, Assign 1, UnaryOp 2 .. operators + 1, its operand Constant at operators + 2.
    tree = parse_module(b"x = " + b"-" * operators + b"1\n", None)
    assert isinstance(tree, ast.Module)
    return tree


def test_the_depth_cap_is_exact_at_its_boundary() -> None:
    assert DEFAULT_PARSE.max_ast_depth == 1_000
    assert extract_imports(_unary_chain(998)).analysed  # deepest node at 1,000
    outcome = extract_imports(_unary_chain(999))  # deepest node at 1,001
    assert outcome.diagnostics == (Diagnostic.of(Code.TOO_DEEP, detail="max_ast_depth"),)


def test_depth_wins_over_the_import_count() -> None:
    source = b"".join(b"import m%d\n" % i for i in range(5_001)) + b"x = " + b"-" * 999 + b"1\n"
    tree = parse_module(source, None)
    assert isinstance(tree, ast.Module)
    assert extract_imports(tree).diagnostics[0].code is Code.TOO_DEEP


def test_parse_policy_values_are_positive_integers() -> None:
    assert DEFAULT_PARSE.max_imports_per_file == 5_000
    for bad in (0, -1, True, 2.5):
        with pytest.raises(ValueError):
            ParsePolicy(max_imports_per_file=bad)  # type: ignore[arg-type]
