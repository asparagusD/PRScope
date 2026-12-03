"""DepGraph, Edge and NodeInfo (DATA_MODEL §5, ADR-0006), built directly from values."""

from __future__ import annotations

import pytest

from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _node(path: str) -> NodeInfo:
    return NodeInfo(_p(path), (), Role.SOURCE, False, "parsed")


def _edge(src: str, dst: str, kind: EdgeKind = EdgeKind.IMPORT) -> Edge:
    return Edge(_p(src), _p(dst), kind, Basis.CONFIRMED, (), (1,))


def _graph(*pairs: tuple[str, str]) -> DepGraph:
    names = sorted({name for pair in pairs for name in pair})
    return DepGraph.of(
        (_node(n) for n in reversed(names)), (_edge(s, d) for s, d in reversed(pairs))
    )


TWO_AND_FIVE = (
    ("a.py", "b.py"),
    ("b.py", "a.py"),
    ("c.py", "a.py"),
    *((f"p{i}.py", f"p{i % 5 + 1}.py") for i in range(1, 6)),
)


def test_adjacency_is_sorted_whatever_the_input_order() -> None:
    graph = _graph(*TWO_AND_FIVE)
    assert [n.path.value for n in graph.nodes] == sorted(n.path.value for n in graph.nodes)
    assert [src.value for src, _ in graph.forward] == sorted(src.value for src, _ in graph.forward)
    assert [e.src.value for e in graph.edges_to(_p("a.py"))] == ["b.py", "c.py"]
    assert graph == _graph(*reversed(TWO_AND_FIVE))


def test_imports_importers_and_fan_count_distinct_files_by_kind() -> None:
    graph = DepGraph.of(
        [_node("a.py"), _node("pkg/__init__.py"), _node("b.py")],
        [
            _edge("a.py", "pkg/__init__.py"),
            _edge("a.py", "pkg/__init__.py", EdgeKind.PACKAGE_INIT),
            _edge("b.py", "pkg/__init__.py", EdgeKind.PACKAGE_INIT),
        ],
    )
    init = _p("pkg/__init__.py")
    assert graph.importers_of(init) == (_p("a.py"), _p("b.py"))
    assert graph.fan_in(init) == 2
    assert graph.fan_in(init, kinds={EdgeKind.IMPORT}) == 1
    assert graph.fan_out(_p("a.py")) == 1
    assert graph.imports_of(_p("b.py"), kinds={EdgeKind.IMPORT}) == ()


def test_cycles_of_length_two_and_five_are_components() -> None:
    assert [[p.value for p in c] for c in _graph(*TWO_AND_FIVE).components()] == [
        ["a.py", "b.py"],
        ["p1.py", "p2.py", "p3.py", "p4.py", "p5.py"],
    ]


def test_an_acyclic_graph_has_no_components() -> None:
    assert _graph(("a.py", "b.py"), ("b.py", "c.py"), ("a.py", "c.py")).components() == ()


def test_components_are_found_without_recursion_on_a_long_cycle() -> None:
    ring = [(f"m{i:05d}.py", f"m{(i + 1) % 20_000:05d}.py") for i in range(20_000)]
    [component] = _graph(*ring).components()
    assert len(component) == 20_000


def test_subgraph_is_induced_on_the_node_set() -> None:
    sub = _graph(*TWO_AND_FIVE).subgraph({_p("a.py"), _p("b.py"), _p("c.py"), _p("p1.py")})
    assert [n.path.value for n in sub.nodes] == ["a.py", "b.py", "c.py", "p1.py"]
    assert {(e.src.value, e.dst.value) for _, edges in sub.forward for e in edges} == {
        ("a.py", "b.py"),
        ("b.py", "a.py"),
        ("c.py", "a.py"),
    }


@pytest.mark.parametrize(
    ("basis", "reasons", "lines"),
    [
        (Basis.CONFIRMED, (Reason.GUARDED,), (1,)),  # confirmed carries no reason
        (Basis.CONDITIONAL, (), (1,)),  # conditional says why
        (Basis.HEURISTIC, (Reason.GUARDED,), (1,)),  # heuristic links are never edges
        (Basis.CONDITIONAL, (Reason.LOCAL, Reason.GUARDED), (1,)),  # unsorted reasons
        (Basis.CONFIRMED, (), ()),  # an edge has a line
        (Basis.CONFIRMED, (), (3, 1)),
    ],
)
def test_edge_invariants(basis: Basis, reasons: tuple[Reason, ...], lines: tuple[int, ...]) -> None:
    with pytest.raises(ValueError):
        Edge(_p("a.py"), _p("b.py"), EdgeKind.IMPORT, basis, reasons, lines)


def test_self_edges_and_dangling_edges_are_refused() -> None:
    with pytest.raises(ValueError):
        _edge("a.py", "a.py")
    with pytest.raises(ValueError):
        DepGraph.of([_node("a.py")], [_edge("a.py", "b.py")])
