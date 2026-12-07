"""Reverse traversal: hops, why-paths and origins (SPEC §5 F3, §9 cycles, DATA_MODEL §6)."""

from __future__ import annotations

import pytest

from prscope.analysis.blast_radius import dependents, direct, transitive
from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Affected, Finding, FindingCode
from prscope.model.paths import RepoPath
from prscope.model.policy import BlastPolicy
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _graph(*pairs: tuple[str, str], extra: tuple[str, ...] = ()) -> DepGraph:
    """``(a, b)`` means a imports b. Given in reverse so input order cannot help."""
    names = sorted({name for pair in pairs for name in pair} | set(extra))
    nodes = (NodeInfo(_p(n), (), Role.SOURCE, False, "parsed") for n in reversed(names))
    edges = (
        Edge(_p(s), _p(d), EdgeKind.IMPORT, Basis.CONFIRMED, (), (1,)) for s, d in reversed(pairs)
    )
    return DepGraph.of(nodes, edges)


def _rows(found: list[Affected]) -> list[tuple[str, int, tuple[str, ...], tuple[str, ...]]]:
    return [
        (a.path.value, a.hops, tuple(p.value for p in a.why), tuple(p.value for p in a.origins))
        for a in found
    ]


F3 = (
    ("main.py", "users.py"),
    ("users.py", "auth.py"),
    ("payments.py", "auth.py"),
    ("admin.py", "auth.py"),
)


def test_spec_f3_example_exactly() -> None:
    found = dependents(_graph(*F3), [_p("auth.py")])
    assert _rows(found) == [
        ("admin.py", 1, ("admin.py", "auth.py"), ("auth.py",)),
        ("payments.py", 1, ("payments.py", "auth.py"), ("auth.py",)),
        ("users.py", 1, ("users.py", "auth.py"), ("auth.py",)),
        ("main.py", 2, ("main.py", "users.py", "auth.py"), ("auth.py",)),
    ]
    assert [a.path.value for a in direct(found)] == ["admin.py", "payments.py", "users.py"]
    assert [a.path.value for a in transitive(found)] == ["main.py"]


def test_diamond_takes_the_smallest_predecessor_at_equal_distance() -> None:
    # top imports left and right, both import base: two shortest paths of length 2.
    graph = _graph(
        ("top.py", "right.py"),
        ("top.py", "left.py"),
        ("left.py", "base.py"),
        ("right.py", "base.py"),
    )
    found = dependents(graph, [_p("base.py")])
    assert _rows(found) == [
        ("left.py", 1, ("left.py", "base.py"), ("base.py",)),
        ("right.py", 1, ("right.py", "base.py"), ("base.py",)),
        ("top.py", 2, ("top.py", "left.py", "base.py"), ("base.py",)),
    ]


def test_cycle_through_the_origin_terminates_and_never_lists_the_origin() -> None:
    # a <-> b, c -> a, and a five-cycle that does not touch a.
    graph = _graph(
        ("a.py", "b.py"),
        ("b.py", "a.py"),
        ("c.py", "a.py"),
        ("d.py", "c.py"),
        ("c.py", "d.py"),
        *((f"p{i}.py", f"p{i % 5 + 1}.py") for i in range(1, 6)),
    )
    found = dependents(graph, [_p("a.py")])
    assert _rows(found) == [
        ("b.py", 1, ("b.py", "a.py"), ("a.py",)),
        ("c.py", 1, ("c.py", "a.py"), ("a.py",)),
        ("d.py", 2, ("d.py", "c.py", "a.py"), ("a.py",)),
    ]
    assert all(len(set(a.why)) == len(a.why) for a in found)  # no repeated node (SPEC §9)


def test_two_origins_union_without_duplicates_and_the_nearest_origin_wins() -> None:
    # api -> billing -> auth, users -> auth, report -> api; auth and billing both changed.
    graph = _graph(
        ("api.py", "billing.py"),
        ("billing.py", "auth.py"),
        ("users.py", "auth.py"),
        ("report.py", "api.py"),
        ("far.py", "users.py"),
    )
    found = dependents(graph, [_p("billing.py"), _p("auth.py")])
    assert _rows(found) == [
        ("api.py", 1, ("api.py", "billing.py"), ("auth.py", "billing.py")),
        ("users.py", 1, ("users.py", "auth.py"), ("auth.py",)),
        ("far.py", 2, ("far.py", "users.py", "auth.py"), ("auth.py",)),
        ("report.py", 2, ("report.py", "api.py", "billing.py"), ("auth.py", "billing.py")),
    ]
    assert [a.path.value for a in found].count("api.py") == 1
    assert "billing.py" not in [a.path.value for a in found]  # an origin, though it imports auth


def test_origins_lists_every_reachable_changed_file_not_only_the_nearest() -> None:
    # x -> a, x -> m -> b: hops come from a, but b is reachable too.
    graph = _graph(("x.py", "a.py"), ("x.py", "m.py"), ("m.py", "b.py"))
    found = dependents(graph, [_p("b.py"), _p("a.py")])
    assert _rows(found) == [
        ("m.py", 1, ("m.py", "b.py"), ("b.py",)),
        ("x.py", 1, ("x.py", "a.py"), ("a.py", "b.py")),
    ]


def test_a_module_with_no_dependents_gives_an_empty_list() -> None:
    graph = _graph(("leaf.py", "base.py"))
    assert dependents(graph, [_p("leaf.py")]) == []
    assert dependents(graph, []) == []


def test_an_origin_outside_the_graph_is_a_seed_with_no_importers() -> None:
    assert dependents(_graph(*F3), [_p("README.md")]) == []


def test_package_init_edges_are_followed_too() -> None:
    nodes = [
        NodeInfo(_p(n), (), Role.SOURCE, n.endswith("__init__.py"), "parsed")
        for n in ("app.py", "pkg/__init__.py")
    ]
    edge = Edge(
        _p("app.py"), _p("pkg/__init__.py"), EdgeKind.PACKAGE_INIT, Basis.CONFIRMED, (), (1,)
    )
    found = dependents(DepGraph.of(nodes, [edge]), [_p("pkg/__init__.py")])
    assert _rows(found) == [("app.py", 1, ("app.py", "pkg/__init__.py"), ("pkg/__init__.py",))]
    # A parent-package edge (Via.PARENT_PACKAGE) says the path runs through a package __init__.
    assert found[0].why_notes == ("package-init",)
    assert found[0].basis is Basis.CONFIRMED and found[0].limiting_edge is None


def test_result_is_independent_of_origin_order_and_duplicates() -> None:
    graph = _graph(*F3, ("api.py", "users.py"))
    one = dependents(graph, [_p("auth.py"), _p("users.py")])
    two = dependents(graph, [_p("users.py"), _p("auth.py"), _p("users.py")])
    assert one == two


def test_long_chain_does_not_recurse() -> None:
    n = 3_000  # well past the default recursion limit of 1,000
    graph = _graph(*((f"m{i:05}.py", f"m{i - 1:05}.py") for i in range(1, n)))
    found = dependents(graph, [_p("m00000.py")])
    assert len(found) == n - 1
    assert found[-1].hops == n - 1 and len(found[-1].why) == n


def _edge(
    src: str,
    dst: str,
    basis: Basis = Basis.CONFIRMED,
    reasons: tuple[Reason, ...] = (),
    line: int = 1,
    kind: EdgeKind = EdgeKind.IMPORT,
) -> Edge:
    return Edge(_p(src), _p(dst), kind, basis, reasons, (line,))


def _typed(*edges: Edge) -> DepGraph:
    names = sorted({e.src.value for e in edges} | {e.dst.value for e in edges})
    return DepGraph.of((NodeInfo(_p(n), (), Role.SOURCE, False, "parsed") for n in names), edges)


TYPE_ONLY_SHORTCUT = (
    _edge("users.py", "auth.py", Basis.CONDITIONAL, (Reason.TYPE_CHECKING,), line=4),
    _edge("users.py", "session.py"),
    _edge("session.py", "auth.py"),
)


def test_type_only_shortcut_is_conditional_with_a_longer_confirmed_path() -> None:
    found = {a.path.value: a for a in dependents(_typed(*TYPE_ONLY_SHORTCUT), [_p("auth.py")])}
    users = found["users.py"]
    assert users.hops == 1
    assert [p.value for p in users.why] == ["users.py", "auth.py"]
    assert users.why_basis is Basis.CONDITIONAL
    assert users.limiting_edge == TYPE_ONLY_SHORTCUT[0]  # "type-checking import at users.py:4"
    assert users.why_notes == ("type-checking",)
    # ADR-0006: the node's basis is its best path's; the stronger path is shown beside why.
    assert users.basis is Basis.CONFIRMED
    assert users.strongest_why is not None
    assert [p.value for p in users.strongest_why] == ["users.py", "session.py", "auth.py"]
    assert found["session.py"].basis is Basis.CONFIRMED
    assert found["session.py"].strongest_why is None


def test_only_conditional_reach_is_conditional_and_names_its_edge() -> None:
    graph = _typed(
        _edge("app.py", "plugins.py", Basis.CONDITIONAL, (Reason.GUARDED,), line=7),
        _edge("plugins.py", "core.py"),
    )
    found = dependents(graph, [_p("core.py")])
    app = found[-1]
    assert (app.path.value, app.hops, app.basis, app.strongest_why) == (
        "app.py",
        2,
        Basis.CONDITIONAL,
        None,
    )
    assert app.limiting_edge is not None
    assert (app.limiting_edge.src.value, app.limiting_edge.lines) == ("app.py", (7,))


def test_among_equal_lengths_the_stronger_path_wins_before_the_smaller_one() -> None:
    graph = _typed(
        _edge("top.py", "a_mid.py", Basis.CONDITIONAL, (Reason.LOCAL,)),
        _edge("top.py", "b_mid.py"),
        _edge("a_mid.py", "base.py"),
        _edge("b_mid.py", "base.py"),
    )
    top = dependents(graph, [_p("base.py")])[-1]
    assert [p.value for p in top.why] == ["top.py", "b_mid.py", "base.py"]
    assert top.why_basis is Basis.CONFIRMED and top.strongest_why is None


def test_the_strongest_continuation_is_not_always_the_predecessors_own_why() -> None:
    # v -cond-> u; u reaches base by a confirmed path via z and a conditional one via a.
    # Every path through u is conditional, so v's why takes u's smaller route, via a.
    graph = _typed(
        _edge("v.py", "u.py", Basis.CONDITIONAL, (Reason.LOCAL,)),
        _edge("u.py", "z.py"),
        _edge("u.py", "a.py", Basis.CONDITIONAL, (Reason.GUARDED,)),
        _edge("z.py", "base.py"),
        _edge("a.py", "base.py"),
    )
    found = {a.path.value: a for a in dependents(graph, [_p("base.py")])}
    assert [p.value for p in found["u.py"].why] == ["u.py", "z.py", "base.py"]
    assert [p.value for p in found["v.py"].why] == ["v.py", "u.py", "a.py", "base.py"]


def test_narrowing_the_followed_set_to_confirmed_drops_conditional_edges() -> None:
    graph = _typed(
        *TYPE_ONLY_SHORTCUT, _edge("cli.py", "auth.py", Basis.CONDITIONAL, (Reason.LOCAL,))
    )
    found = dependents(graph, [_p("auth.py")], follow=(Basis.CONFIRMED,))
    rows = [(a.path.value, a.hops, a.basis, a.strongest_why) for a in found]
    assert rows == [
        ("session.py", 1, Basis.CONFIRMED, None),
        ("users.py", 2, Basis.CONFIRMED, None),
    ]
    assert all(e.basis is Basis.CONFIRMED for a in found for e in a.why_edges)


def test_with_two_kinds_between_a_pair_the_import_edge_is_on_the_path() -> None:
    graph = _typed(
        _edge("app.py", "pkg/__init__.py", kind=EdgeKind.PACKAGE_INIT),
        _edge("app.py", "pkg/__init__.py"),
    )
    (app,) = dependents(graph, [_p("pkg/__init__.py")])
    assert app.why_edges[0].kind is EdgeKind.IMPORT and app.why_notes == ()


@pytest.mark.parametrize(
    "follow",
    [(), (Basis.HEURISTIC,), (Basis.CONDITIONAL, Basis.CONFIRMED), (Basis.CONFIRMED,) * 2],
)
def test_blast_policy_rejects_bad_followed_sets(follow: tuple[Basis, ...]) -> None:
    with pytest.raises(ValueError, match="follow_bases"):
        BlastPolicy(follow_bases=follow)


def _good() -> dict[str, object]:
    return {
        "path": _p("b.py"),
        "hops": 1,
        "why": (_p("b.py"), _p("a.py")),
        "why_edges": (_edge("b.py", "a.py"),),
        "why_basis": Basis.CONFIRMED,
        "basis": Basis.CONFIRMED,
        "strongest_why": None,
        "origins": (_p("a.py"),),
        "package_init_only": False,
        "type_checking_only": False,
    }


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"hops": 0}, "hops"),
        ({"why": (_p("b.py"),)}, "why"),
        ({"why": (_p("x.py"), _p("a.py"))}, "why"),
        ({"why_edges": ()}, "why_edges"),
        ({"why_edges": (_edge("b.py", "c.py"),)}, "why_edges"),
        ({"basis": Basis.CONDITIONAL}, "basis"),
        ({"strongest_why": (_p("b.py"), _p("c.py"), _p("a.py"))}, "strongest_why"),
        ({"origins": ()}, "origins"),
        ({"origins": (_p("z.py"), _p("a.py"))}, "origins"),
        ({"origins": (_p("z.py"),)}, "origins"),
    ],
)
def test_affected_rejects_inconsistent_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Affected(**{**_good(), **kwargs})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("evidence", "message"),
    [
        ((("module", "a"), ("line", "1")), "sorted"),
        ((("line", "1"), ("line", "2")), "sorted"),
        ((("text", "x"),), "vocabulary"),
        ((("line", "1" * 65),), "64"),
    ],
)
def test_finding_rejects_bad_evidence(evidence: tuple[tuple[str, str], ...], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Finding(FindingCode.IMPORT_NO_LONGER_RESOLVES, "notice", _p("a.py"), evidence)


def test_finding_keeps_long_paths_in_module_and_target() -> None:
    long = "d/" * 100 + "m.py"
    found = Finding(
        FindingCode.IMPORT_NO_LONGER_RESOLVES,
        "notice",
        _p("a.py"),
        (("line", "3"), ("module", "m"), ("target", long)),
    )
    assert found.sort_key == ("import-no-longer-resolves", _p("a.py"), found.evidence)


def test_spec_case_3_four_level_chain_with_its_shortest_paths() -> None:
    """SPEC §11 case 3: d -> c -> b -> a; changing a gives b direct, c and d transitive."""
    found = dependents(_graph(("d.py", "c.py"), ("c.py", "b.py"), ("b.py", "a.py")), [_p("a.py")])
    assert _rows(found) == [
        ("b.py", 1, ("b.py", "a.py"), ("a.py",)),
        ("c.py", 2, ("c.py", "b.py", "a.py"), ("a.py",)),
        ("d.py", 3, ("d.py", "c.py", "b.py", "a.py"), ("a.py",)),
    ]
    assert [a.path.value for a in direct(found)] == ["b.py"]
    assert [a.path.value for a in transitive(found)] == ["c.py", "d.py"]
