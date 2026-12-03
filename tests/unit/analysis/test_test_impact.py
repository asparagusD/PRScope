"""Import-confirmed test impact (SPEC §5 F4 heuristic 1, ADR-0008, DATA_MODEL §6), on
hand-built graphs: a test file that depends on a changed module is related, with the same
why-path and basis as any dependent."""

from __future__ import annotations

import pytest

from prscope.analysis.changeset import blast_radius
from prscope.analysis.test_impact import import_impact
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Relation, TestImpact
from prscope.model.imports import FileFlags
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _role(path: str) -> Role:
    return Role.TEST if path.startswith("tests/") else Role.SOURCE


def _changed(path: str) -> ChangedFile:
    return ChangedFile(_p(path), None, ChangeKind.MODIFIED, True, _role(path), 1, 1)


def _edge(
    src: str, dst: str, basis: Basis = Basis.CONFIRMED, reasons: tuple[Reason, ...] = ()
) -> Edge:
    return Edge(_p(src), _p(dst), EdgeKind.IMPORT, basis, reasons, (1,))


def _graph(*edges: Edge) -> DepGraph:
    names = sorted({e.src for e in edges} | {e.dst for e in edges})
    nodes = [NodeInfo(p, (), _role(p.value), False, "parsed", FileFlags()) for p in names]
    return DepGraph.of(nodes, edges)


def _rows(graph: DepGraph, *changed: str) -> list[tuple[object, ...]]:
    radius = blast_radius(graph, [_changed(c) for c in changed])
    return [
        (
            t.path.value,
            t.relation.value,
            t.subject.value,
            t.via.value if t.via else None,
            t.basis.label,
            t.hops,
        )
        for t in import_impact(radius.test_dependents)
    ]


def test_spec_section_2_example() -> None:
    # SPEC §5 F4: test_auth imports auth; test_payments and test_users depend on it via
    # payments and users.
    graph = _graph(
        _edge("src/users.py", "src/auth.py"),
        _edge("src/payments.py", "src/auth.py"),
        _edge("src/admin.py", "src/auth.py"),
        _edge("src/main.py", "src/users.py"),
        _edge("tests/test_auth.py", "src/auth.py"),
        _edge("tests/test_users.py", "src/users.py"),
        _edge("tests/test_payments.py", "src/payments.py"),
    )
    assert _rows(graph, "src/auth.py") == [
        ("tests/test_auth.py", "imports-changed", "src/auth.py", None, "confirmed", 1),
        (
            "tests/test_payments.py",
            "imports-affected",
            "src/auth.py",
            "src/payments.py",
            "confirmed",
            2,
        ),
        ("tests/test_users.py", "imports-affected", "src/auth.py", "src/users.py", "confirmed", 2),
    ]


def test_a_test_importing_through_a_helper_in_tests() -> None:
    graph = _graph(
        _edge("tests/helpers.py", "src/auth.py"),
        _edge("tests/test_login.py", "tests/helpers.py"),
    )
    assert _rows(graph, "src/auth.py") == [
        ("tests/helpers.py", "imports-changed", "src/auth.py", None, "confirmed", 1),
        (
            "tests/test_login.py",
            "imports-affected",
            "src/auth.py",
            "tests/helpers.py",
            "confirmed",
            2,
        ),
    ]


def test_a_type_checking_only_import_is_conditional() -> None:
    graph = _graph(
        _edge("tests/test_types.py", "src/auth.py", Basis.CONDITIONAL, (Reason.TYPE_CHECKING,))
    )
    assert _rows(graph, "src/auth.py") == [
        ("tests/test_types.py", "imports-changed", "src/auth.py", None, "conditional", 1)
    ]


def test_the_basis_is_the_best_path_not_only_the_shortest() -> None:
    # ADR-0006: a conditional import at 1 hop and a confirmed path at 2 give `confirmed`,
    # with `why` still the shortest path.
    graph = _graph(
        _edge("tests/test_a.py", "src/auth.py", Basis.CONDITIONAL, (Reason.LOCAL,)),
        _edge("tests/test_a.py", "src/users.py"),
        _edge("src/users.py", "src/auth.py"),
    )
    (impact,) = import_impact(blast_radius(graph, [_changed("src/auth.py")]).test_dependents)
    assert (impact.relation, impact.hops, impact.basis) == (
        Relation.IMPORTS_CHANGED,
        1,
        Basis.CONFIRMED,
    )
    assert [p.value for p in impact.why] == ["tests/test_a.py", "src/auth.py"]


def test_changed_test_files_are_never_impacted() -> None:
    graph = _graph(
        _edge("tests/test_auth.py", "src/auth.py"),
        _edge("tests/test_users.py", "tests/test_auth.py"),
    )
    rows = _rows(graph, "src/auth.py", "tests/test_auth.py")
    assert [r[0] for r in rows] == ["tests/test_users.py"]
    assert rows[0][1:4] == ("imports-changed", "tests/test_auth.py", None)


def test_order_is_path_then_relation_then_subject() -> None:
    graph = _graph(
        _edge("tests/test_z.py", "src/auth.py"),
        _edge("tests/test_a.py", "src/users.py"),
        _edge("src/users.py", "src/auth.py"),
    )
    assert [r[0] for r in _rows(graph, "src/auth.py")] == ["tests/test_a.py", "tests/test_z.py"]


def test_records_are_checked() -> None:
    why = (_p("tests/t.py"), _p("src/a.py"))
    with pytest.raises(ValueError, match="one hop"):
        TestImpact(_p("tests/t.py"), Relation.IMPORTS_AFFECTED, Basis.CONFIRMED, _p("src/a.py"),
                   None, 1, why)  # fmt: skip
    with pytest.raises(ValueError, match="why"):
        TestImpact(_p("tests/t.py"), Relation.IMPORTS_CHANGED, Basis.CONFIRMED, _p("src/b.py"),
                   None, 1, why)  # fmt: skip
    with pytest.raises(ValueError, match="basis"):
        TestImpact(_p("tests/t.py"), Relation.IMPORTS_CHANGED, Basis.HEURISTIC, _p("src/a.py"),
                   None, 1, why)  # fmt: skip
    with pytest.raises(ValueError, match="heuristic"):
        TestImpact(_p("tests/t.py"), Relation.NAME_MATCH, Basis.CONFIRMED, _p("src/a.py"),
                   None, None, ())  # fmt: skip
    ok = TestImpact(
        _p("tests/test_a.py"), Relation.NAME_MATCH, Basis.HEURISTIC, _p("src/a.py"), None, None, ()
    )
    assert ok.via is None and ok.hops is None
