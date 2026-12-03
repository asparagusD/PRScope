"""Traversal oracle (TEST_STRATEGY §1, ADR-0006): on small random graphs the breadth-first
blast radius equals a brute force over every simple path, and shuffling the adjacency
tuples changes nothing.

Graphs have 2-8 nodes, both edge kinds, both edge bases, cycles allowed, and a followed set
of confirmed+conditional or confirmed only. Checked per dependent: hops, why (shortest, then
strongest, then the smallest sequence), the basis of why, the best basis over any path,
strongest_why (shortest, then smallest, among the strongest paths), origins, and whether
every path uses a package-init edge or an edge whose only reason is type-checking.
"""

from __future__ import annotations

import random
from collections.abc import Iterable

from hypothesis import given
from hypothesis import strategies as st

from prscope.analysis.blast_radius import dependents
from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Affected
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind

FOLLOW_SETS = ((Basis.CONFIRMED, Basis.CONDITIONAL), (Basis.CONFIRMED,))


@st.composite
def cases(draw: st.DrawFn) -> tuple[DepGraph, list[RepoPath], tuple[Basis, ...]]:
    n = draw(st.integers(2, 8))
    names = [RepoPath(f"m{i}.py") for i in range(n)]
    slots = [(s, d, k) for s in names for d in names if s != d for k in EdgeKind]
    chosen = draw(st.lists(st.sampled_from(slots), unique=True, max_size=18))
    edges = []
    for src, dst, kind in chosen:
        if draw(st.booleans()):
            edges.append(Edge(src, dst, kind, Basis.CONFIRMED, (), (1,)))
        else:
            reasons = draw(st.lists(st.sampled_from(list(Reason)), min_size=1, unique=True))
            edges.append(Edge(src, dst, kind, Basis.CONDITIONAL, tuple(sorted(reasons)), (1,)))
    nodes = [NodeInfo(p, (), Role.SOURCE, False, "parsed") for p in names]
    seeds = draw(st.lists(st.sampled_from(names), min_size=1, max_size=3))
    return DepGraph.of(nodes, edges), seeds, draw(st.sampled_from(FOLLOW_SETS))


def _shuffled(graph: DepGraph, rng: random.Random) -> DepGraph:
    def mix(adjacency: Iterable[tuple[RepoPath, tuple[Edge, ...]]]) -> tuple:  # type: ignore[type-arg]
        rows = [(key, tuple(rng.sample(edges, len(edges)))) for key, edges in adjacency]
        return tuple(rng.sample(rows, len(rows)))

    return DepGraph(graph.nodes, mix(graph.forward), mix(graph.reverse))


def _oracle(
    graph: DepGraph, seeds: list[RepoPath], follow: tuple[Basis, ...]
) -> dict[RepoPath, tuple[object, ...]]:
    origin_set = set(seeds)
    # The strongest followed edge per (importer, imported); its kind does not change a basis.
    step: dict[tuple[RepoPath, RepoPath], Basis] = {}
    for _, edges in graph.forward:
        for e in edges:
            if e.basis in follow:
                step[(e.src, e.dst)] = max(step.get((e.src, e.dst), e.basis), e.basis)
    out: dict[RepoPath, list[RepoPath]] = {}
    for src, dst in step:
        out.setdefault(src, []).append(dst)

    def paths(start: RepoPath) -> list[tuple[tuple[RepoPath, ...], Basis]]:
        found = []
        stack: list[tuple[tuple[RepoPath, ...], Basis]] = [((start,), Basis.CONFIRMED)]
        while stack:
            path, basis = stack.pop()
            for nxt in out.get(path[-1], []):
                if nxt in path:
                    continue
                strength = min(basis, step[(path[-1], nxt)])
                if nxt in origin_set:  # a path ends at the first changed file it meets
                    found.append(((*path, nxt), strength))
                else:
                    stack.append(((*path, nxt), strength))
        return found

    def reachable(start: RepoPath, keep: object = None) -> tuple[RepoPath, ...]:
        """Origins reachable from start over followed edges (only ``keep`` ones if given)."""
        steps: dict[RepoPath, set[RepoPath]] = {}
        for _, edges in graph.forward:
            for e in edges:
                if e.basis in follow and (keep is None or keep(e)):  # type: ignore[operator]
                    steps.setdefault(e.src, set()).add(e.dst)
        seen, todo = {start}, [start]
        while todo:
            for nxt in steps.get(todo.pop(), set()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return tuple(sorted(seen & origin_set))

    def no_package_init(e: Edge) -> bool:
        return e.kind is not EdgeKind.PACKAGE_INIT

    def not_type_only(e: Edge) -> bool:
        return e.reasons != (Reason.TYPE_CHECKING,)

    result: dict[RepoPath, tuple[object, ...]] = {}
    for node in graph.nodes:
        if node.path in origin_set or not (every := paths(node.path)):
            continue
        hops = min(len(p) - 1 for p, _ in every)
        shortest = [(p, b) for p, b in every if len(p) - 1 == hops]
        why_basis = max(b for _, b in shortest)
        why = min(p for p, b in shortest if b == why_basis)
        best = max(b for _, b in every)
        strongest = None
        if best > why_basis:
            strongest = min((len(p), p) for p, b in every if b == best)[1]
        result[node.path] = (
            hops,
            why,
            why_basis,
            best,
            strongest,
            reachable(node.path),
            not reachable(node.path, no_package_init),
            not reachable(node.path, not_type_only),
        )
    return result


def _facts(found: list[Affected]) -> dict[RepoPath, tuple[object, ...]]:
    return {
        a.path: (
            a.hops,
            a.why,
            a.why_basis,
            a.basis,
            a.strongest_why,
            a.origins,
            a.package_init_only,
            a.type_checking_only,
        )
        for a in found
    }


@given(cases(), st.randoms(use_true_random=False))
def test_traversal_equals_the_simple_path_oracle_under_any_adjacency_order(
    case: tuple[DepGraph, list[RepoPath], tuple[Basis, ...]], rng: random.Random
) -> None:
    graph, seeds, follow = case
    found = dependents(graph, seeds, follow=follow)
    assert _facts(found) == _oracle(graph, seeds, follow)
    assert [a.sort_key for a in found] == sorted(a.sort_key for a in found)
    assert dependents(_shuffled(graph, rng), list(reversed(seeds)), follow=follow) == found
