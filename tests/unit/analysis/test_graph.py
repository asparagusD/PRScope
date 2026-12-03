"""The dependency graph (DATA_MODEL §5; IMPORT_RESOLUTION §4 steps 5-6; ADR-0005, ADR-0006).

Edges are written (src, dst, kind, basis, reasons, lines).
"""

from __future__ import annotations

import ast

from hypothesis import given, settings
from hypothesis import strategies as st

from prscope.analysis.graph import GraphResult, build_graph
from prscope.analysis.imports import extract_imports
from prscope.analysis.roots import Project, RootsConfig, build_layout
from prscope.model.basis import Basis
from prscope.model.changes import Role
from prscope.model.diagnostics import Code
from prscope.model.graph import DepGraph
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind

Row = tuple[str, str, str, str, tuple[str, ...], tuple[int, ...]]


def _build(files: dict[str, str], unparsed: tuple[str, ...] = ()) -> GraphResult:
    paths = [RepoPath(p) for p in files]
    outcomes: dict[RepoPath, ParseOutcome] = {
        RepoPath(p): extract_imports(ast.parse(text))
        for p, text in files.items()
        if p.endswith(".py") and p not in unparsed
    }
    python = [p for p in paths if p.value.endswith(".py")]
    return build_graph(python, outcomes, build_layout(paths))


def _rows(graph: DepGraph) -> set[Row]:
    return {
        (
            e.src.value,
            e.dst.value,
            e.kind.value,
            e.basis.label,
            tuple(r.value for r in e.reasons),
            e.lines,
        )
        for _, edges in graph.forward
        for e in edges
    }


def _p(value: str) -> RepoPath:
    return RepoPath(value)


# SPEC §5 F3 (= §2): main -> users -> auth, payments -> auth, admin -> auth, tests importing.
F3 = {
    "src/auth.py": "def verify_token(token):\n    return bool(token)\n",
    "src/users.py": "from auth import verify_token\n",
    "src/payments.py": "from auth import require_login\n",
    "src/admin.py": "import auth\n",
    "src/main.py": "from users import get_user\n",
    "src/notifications.py": "import smtplib\n",
    "tests/test_auth.py": "from auth import verify_token\n",
    "tests/test_users.py": "from users import get_user\n",
    "tests/test_payments.py": "from payments import charge\n",
}


def test_spec_f3_example_graph_edge_for_edge() -> None:
    result = _build(F3)
    assert _rows(result.graph) == {
        ("src/users.py", "src/auth.py", "import", "confirmed", (), (1,)),
        ("src/payments.py", "src/auth.py", "import", "confirmed", (), (1,)),
        ("src/admin.py", "src/auth.py", "import", "confirmed", (), (1,)),
        ("src/main.py", "src/users.py", "import", "confirmed", (), (1,)),
        ("tests/test_auth.py", "src/auth.py", "import", "confirmed", (), (1,)),
        ("tests/test_users.py", "src/users.py", "import", "confirmed", (), (1,)),
        ("tests/test_payments.py", "src/payments.py", "import", "confirmed", (), (1,)),
    }
    graph = result.graph
    assert [p.value for p in graph.importers_of(_p("src/auth.py"))] == [
        "src/admin.py",
        "src/payments.py",
        "src/users.py",
        "tests/test_auth.py",
    ]
    assert [p.value for p in graph.imports_of(_p("src/main.py"))] == ["src/users.py"]
    assert graph.fan_in(_p("src/auth.py")) == 4
    assert graph.fan_out(_p("src/notifications.py")) == 0
    assert graph.components() == ()  # no cycle


def test_spec_f2_example_graph_edge_for_edge() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/api/__init__.py": "",
        "src/app/api/database.py": "def get_connection():\n    return None\n",
        "src/app/api/users.py": "from .database import get_connection\n"
        "from ..services.payment import process_payment\n",
        "src/app/services/__init__.py": "",
        "src/app/services/payment.py": "def process_payment():\n    return None\n",
    }
    assert _rows(_build(files).graph) == {
        ("src/app/api/users.py", "src/app/api/database.py", "import", "confirmed", (), (1,)),
        ("src/app/api/users.py", "src/app/services/payment.py", "import", "confirmed", (), (2,)),
        ("src/app/api/users.py", "src/app/__init__.py", "package-init", "confirmed", (), (1, 2)),
        ("src/app/api/users.py", "src/app/api/__init__.py", "package-init", "confirmed", (), (1,)),
        (
            "src/app/api/users.py",
            "src/app/services/__init__.py",
            "package-init",
            "confirmed",
            (),
            (2,),
        ),
    }


def test_ir4_merge_top_level_and_function_local_keeps_confirmed_and_both_lines_e16() -> None:
    files = {"src/b.py": "", "src/a.py": "import b\ndef f():\n    import b\n"}
    assert _rows(_build(files).graph) == {
        ("src/a.py", "src/b.py", "import", "confirmed", (), (1, 3))
    }


def test_ir4_merge_keeps_the_reasons_of_the_strongest_basis_only() -> None:
    files = {
        "src/b.py": "",
        "src/a.py": "try:\n    import b\nexcept ImportError:\n    b = None\n"
        "def f():\n    import b\n",
    }
    assert _rows(_build(files).graph) == {
        ("src/a.py", "src/b.py", "import", "conditional", ("guarded", "local"), (2, 6))
    }


def test_ir4_kinds_merge_separately_e21() -> None:
    files = {
        "src/a/__init__.py": "",
        "src/a/b/__init__.py": "",
        "src/a/b/c.py": "",
        "src/user.py": "from typing import TYPE_CHECKING\nimport a.b.c\nif TYPE_CHECKING:\n"
        "    from a import Thing\n",
    }
    assert _rows(_build(files).graph) == {
        ("src/user.py", "src/a/__init__.py", "package-init", "confirmed", (), (2,)),
        ("src/user.py", "src/a/__init__.py", "import", "conditional", ("type-checking",), (4,)),
        ("src/user.py", "src/a/b/c.py", "import", "confirmed", (), (2,)),
        ("src/user.py", "src/a/b/__init__.py", "package-init", "confirmed", (), (2,)),
    }


def test_ir4_self_edges_are_dropped_e7() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/api/__init__.py": "from . import users\nimport app.api\n",
        "src/app/api/users.py": "",
    }
    rows = _rows(_build(files).graph)
    assert all(src != dst for src, dst, *_ in rows)


CYCLES = {
    "src/a.py": "import b\n",
    "src/b.py": "import a\n",
    "src/c.py": "import a\n",
    **{f"src/p{i}.py": f"import p{i % 5 + 1}\n" for i in range(1, 6)},
}


def test_cycles_of_length_two_and_five_are_components() -> None:
    graph = _build(CYCLES).graph
    assert [[p.value for p in component] for component in graph.components()] == [
        ["src/a.py", "src/b.py"],
        ["src/p1.py", "src/p2.py", "src/p3.py", "src/p4.py", "src/p5.py"],
    ]


def test_nodes_are_python_files_with_role_names_and_status_never_external_packages() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/core.py": "import os\nimport requests\nimport app.missing\n",
        "src/broken.py": "def broken(:\n",
        "tests/test_core.py": "from app import core\n",
        "README.md": "",
    }
    result = _build(files, unparsed=("src/broken.py",))
    nodes = {n.path.value: n for n in result.graph.nodes}
    assert sorted(nodes) == [
        "src/app/__init__.py",
        "src/app/core.py",
        "src/broken.py",
        "tests/test_core.py",
    ]
    core = nodes["src/app/core.py"]
    assert (core.modules, core.role, core.is_init, core.status) == (
        ("app.core", "src.app.core"),
        Role.SOURCE,
        False,
        "parsed",
    )
    assert nodes["src/app/__init__.py"].is_init
    assert nodes["tests/test_core.py"].role is Role.TEST
    assert nodes["src/broken.py"].status == "not-analysed"
    assert dict(result.external) == {RepoPath("src/app/core.py"): ("requests",)}
    assert dict(result.stdlib) == {RepoPath("src/app/core.py"): ("os",)}
    [missing] = result.unresolved
    assert (missing.path.value, missing.line, missing.module, missing.missing, missing.code) == (
        "src/app/core.py",
        3,
        "app.missing",
        ("app.missing",),
        Code.UNRESOLVED_INTERNAL,
    )
    assert any(d.code is Code.UNRESOLVED_INTERNAL for d in result.diagnostics)


def test_an_edge_never_points_outside_the_node_set() -> None:
    # A file beyond the max_files cap is not in the node list but can still be a target:
    # it becomes a not-analysed node instead of losing the dependency.
    files = {"src/a.py": "import b\n", "src/b.py": ""}
    paths = [RepoPath(p) for p in files]
    outcomes = {RepoPath("src/a.py"): extract_imports(ast.parse(files["src/a.py"]))}
    graph = build_graph([RepoPath("src/a.py")], outcomes, build_layout(paths)).graph
    assert {(n.path.value, n.status) for n in graph.nodes} == {
        ("src/a.py", "parsed"),
        ("src/b.py", "not-analysed"),
    }


def test_a_ghost_target_is_a_ghost_node_e20() -> None:
    files = {"src/admin.py": "import auth\n"}
    paths = [RepoPath(p) for p in files]
    outcomes = {p: extract_imports(ast.parse(files[p.value])) for p in paths}
    layout = build_layout(paths, ghosts=[RepoPath("src/auth.py")])
    graph = build_graph(paths, outcomes, layout).graph
    assert {(n.path.value, n.status) for n in graph.nodes} == {
        ("src/admin.py", "parsed"),
        ("src/auth.py", "ghost"),
    }
    assert _rows(graph) == {("src/admin.py", "src/auth.py", "import", "confirmed", (), (1,))}


E23 = {
    "backend/core/__init__.py": "",
    "backend/core/models.py": "class Tenant:\n    pass\n",
    "backend/billing/__init__.py": "",
    "backend/billing/views.py": "from core.models import Tenant\nfrom . import forms\n",
    "backend/billing/forms.py": "",
}


def _lookalikes(result: GraphResult) -> list[tuple[str, str, int, tuple[str, ...]]]:
    return [(p.name, p.strength, p.count, p.candidates) for p in result.possibly_internal]


def test_ir7_rule4_a_package_directory_match_is_strong_possibly_internal_e23() -> None:
    result = _build(E23)
    assert _lookalikes(result) == [("core", "strong", 1, ("backend/core",))]
    assert Code.POSSIBLY_INTERNAL in {d.code for d in result.diagnostics}
    assert (
        "backend/billing/views.py",
        "backend/billing/forms.py",
        "import",
        "confirmed",
        (),
        (2,),
    ) in _rows(result.graph)
    assert not any(dst.startswith("backend/core") for _, dst, *_ in _rows(result.graph))  # no edge


def test_ir7_rule4_the_match_holds_when_the_pr_deleted_the_directory_e23b() -> None:
    files = {k: v for k, v in E23.items() if not k.startswith("backend/core/")}
    paths = [RepoPath(p) for p in files]
    outcomes = {p: extract_imports(ast.parse(files[p.value])) for p in paths}
    result = build_graph(
        paths, outcomes, build_layout(paths), other_snapshot=[RepoPath("backend/core/__init__.py")]
    )
    assert _lookalikes(result) == [("core", "strong", 1, ("backend/core",))]


def test_ir7_rule4_a_module_stem_match_is_weak_e11() -> None:
    files = {
        "src/utils/__init__.py": "",
        "src/utils/requests.py": "",
        "src/app.py": "import requests\n",
    }
    assert _lookalikes(_build(files)) == [("requests", "weak", 1, ("src/utils/requests.py",))]


def test_ir7_rule4_standard_library_names_never_match_e23c() -> None:
    files = {"myapp/logging.py": "", "app.py": "import logging\nimport numpy\n"}
    assert _lookalikes(_build(files)) == []


def test_ir7_rule4_candidates_are_capped_at_twenty_and_sorted() -> None:
    files = {f"pkg{i:02d}/helpers/x.py": "" for i in range(25)}
    files["app.py"] = "import helpers\nfrom helpers import y\n"
    [(name, strength, count, candidates)] = _lookalikes(_build(files))
    assert (name, strength, count, len(candidates)) == ("helpers", "strong", 25, 20)
    assert list(candidates) == sorted(candidates) and candidates[0] == "pkg00/helpers"


def test_edges_carry_only_confirmed_or_conditional() -> None:
    graph = _build(CYCLES).graph
    assert {e.basis for _, edges in graph.forward for e in edges} <= {
        Basis.CONFIRMED,
        Basis.CONDITIONAL,
    }
    assert all(
        e.kind in (EdgeKind.IMPORT, EdgeKind.PACKAGE_INIT)
        for _, edges in graph.reverse
        for e in edges
    )


MIXED = {
    **CYCLES,
    "src/pkg/__init__.py": "from .core import Engine\n",
    "src/pkg/core.py": "import os\n",
    "src/use.py": "from pkg import Engine\nimport requests\n"
    "try:\n    import pkg.core\nexcept ImportError:\n    pass\n",
}


@settings(max_examples=50)
@given(st.permutations(sorted(MIXED)))
def test_graph_is_independent_of_input_order(order: list[str]) -> None:
    paths = [RepoPath(p) for p in order]
    outcomes = {RepoPath(p): extract_imports(ast.parse(MIXED[p])) for p in reversed(order)}
    shuffled = build_graph(paths, outcomes, build_layout(reversed(paths)))
    assert shuffled == _build(MIXED)


def _suspect(result: GraphResult) -> list[str]:
    return sorted(d.detail for d in result.diagnostics if d.code is Code.ROOTS_SUSPECT)


def test_roots_suspect_when_many_source_modules_have_no_internal_edge() -> None:
    # IR §2, ADR-0004: at least roots_suspect_min_modules (20) and 0 internal edges.
    loose = {f"pkg/m{n:02}.py": "import os\n" for n in range(20)}
    assert _suspect(_build(loose)) == ["no-internal-edges"]
    assert _suspect(_build(dict(list(loose.items())[:19]))) == []
    assert _suspect(_build({**loose, "pkg/m00.py": "import pkg.m01\n"})) == []
    tests_only = {f"tests/test_{n:02}.py": "import os\n" for n in range(25)}
    assert _suspect(_build(tests_only)) == []  # test files are not source modules


def test_roots_suspect_when_python_files_sit_under_a_nested_src_that_is_no_root() -> None:
    nested = {"services/api/src/app/main.py": "import os\n", "README.md": ""}
    assert _suspect(_build(nested)) == ["nested-src"]
    assert _suspect(_build({"src/app/main.py": "import os\n"})) == []  # a default root
    package = {"src/__init__.py": "", "src/app.py": "from . import util\n", "src/util.py": ""}
    assert _suspect(_build(package)) == []  # a top-level src package is not nested


def test_roots_suspect_from_strong_possibly_internal_matches() -> None:
    # ADR-0015: strong matches >= 1 and (>= 20, or 100 * matches >= 10 * internal edges).
    # A match is one file importing a strongly matched top-level name.
    def repo(importers: int, edges: int) -> dict[str, str]:
        files = {"backend/core/models.py": "X = 1\n", "lib/b.py": ""}
        files |= {f"app/v{n:02}.py": "from core.models import X\n" for n in range(importers)}
        files |= {f"lib/e{n:02}.py": "import lib.b\n" for n in range(edges)}
        return files

    assert _suspect(_build(repo(3, 30))) == ["possibly-internal"]  # 300 >= 300
    assert _suspect(_build(repo(3, 31))) == []  # 300 < 310
    assert _suspect(_build(repo(20, 400))) == ["possibly-internal"]  # the count alone
    assert _suspect(_build(repo(0, 5))) == []


def test_a_known_namespace_portion_is_not_a_strong_match_adr_0026() -> None:
    # A28: `src/ns` is a portion of `ns` under root `src`; `plugin` may come from another
    # portion installed elsewhere, so the roots are not wrong.
    files = {"src/ns/mod.py": "", "src/main.py": "from ns import plugin\n"}
    result = _build(files)
    assert _lookalikes(result) == []
    assert _suspect(result) == []
    rooted_at_dot = {"ns/mod.py": "", "app.py": "from ns import plugin\n"}
    assert _lookalikes(_build(rooted_at_dot)) == []


def test_a_same_named_directory_outside_the_roots_stays_strong_adr_0026() -> None:
    files = {"src/ns/mod.py": "", "lib/ns/extra.py": "", "src/main.py": "from ns import plugin\n"}
    assert _lookalikes(_build(files)) == [("ns", "strong", 1, ("lib/ns",))]


def test_a_pr_adding_init_turns_the_namespace_into_a_package_adr_0026() -> None:
    # With src/ns/__init__.py, `plugin` is unresolved-internal, not external: no match.
    files = {
        "src/ns/__init__.py": "",
        "src/ns/mod.py": "",
        "src/main.py": "from ns import plugin\n",
    }
    assert _lookalikes(_build(files)) == []


def test_another_projects_portion_still_signals_adr_0026() -> None:
    # Only portions under roots in the importer's own search order are excused.
    files = {"a/src/ns/mod.py": "", "b/src/use.py": "import ns.thing\n"}
    paths = [RepoPath(p) for p in files]
    outcomes = {p: extract_imports(ast.parse(files[p.value])) for p in paths}
    config = RootsConfig(projects=(Project("a", ("a/src",)), Project("b", ("b/src",))))
    result = build_graph(paths, outcomes, build_layout(paths, config))
    assert _lookalikes(result) == [("ns", "strong", 1, ("a/src/ns",))]
