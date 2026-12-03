"""The report's graph: the subgraph induced on the changed files and the affected modules,
capped by policy, nearest hops first (DATA_MODEL §8, §10, ADR-0011)."""

from __future__ import annotations

import pytest

from prscope.analysis.blast_radius import dependents
from prscope.analysis.report_graph import report_graph
from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.paths import RepoPath
from prscope.model.policy import ReportPolicy
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _graph(*pairs: tuple[str, str], lines: tuple[int, ...] = (1,)) -> DepGraph:
    names = sorted({n for pair in pairs for n in pair} | {"lonely.py"})
    nodes = [NodeInfo(_p(n), (n.removesuffix(".py"),), Role.SOURCE, False, "parsed") for n in names]
    edges = [Edge(_p(s), _p(d), EdgeKind.IMPORT, Basis.CONFIRMED, (), lines) for s, d in pairs]
    return DepGraph.of(nodes, edges)


CHAIN = (
    ("d.py", "c.py"),
    ("c.py", "b.py"),
    ("b.py", "a.py"),
    ("x.py", "a.py"),
    ("x.py", "lonely.py"),
)


def _keep(graph: DepGraph, policy: ReportPolicy) -> tuple[list[str], list[tuple[str, str]], bool]:
    origins = [_p("a.py")]
    found = report_graph(graph, origins, dependents(graph, origins), policy)
    names = [n.path.value for n in found.nodes]
    edges = [(names[e.src], names[e.dst]) for e in found.edges]
    return names, edges, found.truncated


def test_the_subgraph_is_induced_on_changed_and_affected_files() -> None:
    names, edges, truncated = _keep(_graph(*CHAIN), ReportPolicy())
    assert names == ["a.py", "b.py", "c.py", "d.py", "x.py"]  # lonely.py is neither
    assert edges == [("b.py", "a.py"), ("c.py", "b.py"), ("d.py", "c.py"), ("x.py", "a.py")]
    assert truncated is False


def test_the_node_cap_keeps_the_nearest_hops_first() -> None:
    names, edges, truncated = _keep(_graph(*CHAIN), ReportPolicy(report_graph_node_cap=3))
    assert names == ["a.py", "b.py", "x.py"]  # the origin, then hop 1; c and d are cut
    assert edges == [("b.py", "a.py"), ("x.py", "a.py")]
    assert truncated is True


def test_the_edge_cap_keeps_edges_between_the_nearest_nodes() -> None:
    names, edges, truncated = _keep(_graph(*CHAIN), ReportPolicy(report_graph_edge_cap=2))
    assert len(names) == 5
    assert edges == [("b.py", "a.py"), ("x.py", "a.py")]
    assert truncated is True


def test_lines_are_capped_with_the_full_count_kept() -> None:
    graph = _graph(("b.py", "a.py"), lines=tuple(range(1, 31)))
    origins = [_p("a.py")]
    found = report_graph(graph, origins, dependents(graph, origins), ReportPolicy())
    (edge,) = found.edges
    assert edge.lines == tuple(range(1, 21)) and edge.line_count == 30
    assert found.truncated is False  # a line cap is not a truncation of the graph


def test_conditional_edges_keep_their_basis_and_reasons() -> None:
    nodes = [NodeInfo(_p(n), (), Role.SOURCE, False, "parsed") for n in ("a.py", "b.py")]
    edge = Edge(_p("b.py"), _p("a.py"), EdgeKind.IMPORT, Basis.CONDITIONAL, (Reason.LOCAL,), (3,))
    graph = DepGraph.of(nodes, [edge])
    found = report_graph(graph, [_p("a.py")], dependents(graph, [_p("a.py")]), ReportPolicy())
    (kept,) = found.edges
    assert (kept.basis, kept.reasons, kept.kind) == (
        Basis.CONDITIONAL,
        (Reason.LOCAL,),
        EdgeKind.IMPORT,
    )


@pytest.mark.parametrize(
    "field",
    ["report_graph_node_cap", "report_graph_edge_cap", "max_lines_per_edge", "max_report_affected"],
)
def test_report_policy_values_are_positive(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        ReportPolicy(**{field: 0})
