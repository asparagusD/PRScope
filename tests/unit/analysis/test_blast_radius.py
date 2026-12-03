"""Reverse traversal: hops, why-paths and origins (SPEC §5 F3, §9 cycles, DATA_MODEL §6)."""

from __future__ import annotations

import pytest

from prscope.analysis.blast_radius import dependents, direct, transitive
from prscope.model.basis import Basis
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Affected
from prscope.model.paths import RepoPath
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


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"hops": 0}, "hops"),
        ({"why": (_p("b.py"),)}, "why"),
        ({"why": (_p("x.py"), _p("a.py"))}, "why"),
        ({"origins": ()}, "origins"),
        ({"origins": (_p("z.py"), _p("a.py"))}, "origins"),
        ({"origins": (_p("z.py"),)}, "origins"),
    ],
)
def test_affected_rejects_inconsistent_values(kwargs: dict[str, object], message: str) -> None:
    good: dict[str, object] = {
        "path": _p("b.py"),
        "hops": 1,
        "why": (_p("b.py"), _p("a.py")),
        "origins": (_p("a.py"),),
    }
    with pytest.raises(ValueError, match=message):
        Affected(**{**good, **kwargs})  # type: ignore[arg-type]
