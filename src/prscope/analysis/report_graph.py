"""The report's graph: the subgraph induced on the changed files and the affected modules
(DATA_MODEL §8, §10, ADR-0011).

Kept, in this order until ``report_graph_node_cap``: the origins that are graph nodes, by
path, then the affected modules by (hops, path), so the nearest hops always survive a cut.
Edges between kept nodes are ranked by the later of their two endpoints in that order, then
by (src, dst, kind), and kept until ``report_graph_edge_cap``. Each kept edge carries at most
``max_lines_per_edge`` lines and its full line count. ``truncated`` says whether either cap
left out a node or an edge; the line cap is not a truncation. Output is sorted by path and
by (src, dst, kind); endpoints are indexes into the sorted nodes. Pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from prscope.model.graph import DepGraph, Edge
from prscope.model.impact import Affected
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_REPORT, ReportPolicy
from prscope.model.report import ReportEdge, ReportGraph


def report_graph(
    graph: DepGraph,
    origins: Iterable[RepoPath],
    affected: Sequence[Affected],
    policy: ReportPolicy = DEFAULT_REPORT,
) -> ReportGraph:
    nodes = {node.path: node for node in graph.nodes}
    order = [p for p in sorted(set(origins)) if p in nodes]
    order += [a.path for a in sorted(affected, key=lambda a: a.sort_key) if a.path not in order]
    kept = order[: policy.report_graph_node_cap]
    rank = {path: i for i, path in enumerate(kept)}
    edges: list[Edge] = [e for path in kept for e in graph.edges_from(path) if e.dst in rank]
    edges.sort(key=lambda e: (max(rank[e.src], rank[e.dst]), e.src, e.dst, e.kind.value))
    chosen = edges[: policy.report_graph_edge_cap]
    paths = sorted(kept)
    index = {path: i for i, path in enumerate(paths)}
    cap = policy.max_lines_per_edge
    return ReportGraph(
        nodes=tuple(nodes[p] for p in paths),
        edges=tuple(
            ReportEdge(
                index[e.src], index[e.dst], e.kind, e.basis, e.reasons, e.lines[:cap], len(e.lines)
            )
            for e in sorted(chosen, key=lambda e: (e.src, e.dst, e.kind.value))
        ),
        truncated=len(kept) < len(order) or len(chosen) < len(edges),
    )
