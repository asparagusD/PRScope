"""Blast radius: every module that depends on the changed files (SPEC §5 F3, §9, ADR-0006).

A multi-source breadth-first search over the reversed graph, with every origin at distance 0
and only edges whose basis the policy follows. Each node is visited once, so cycles
terminate; the walk is iterative (static-only 4). Every collection is sorted before use, so
no adjacency, origin or dict order can change a result.

- **hops** is the distance to the nearest origin; a module direct for one origin and
  transitive for another is direct.
- **why** is one shortest path. Among shortest paths it is the strongest (by its weakest
  edge), then the lexicographically smallest. The smallest sequence is not always built
  from the predecessor's own ``why``: when the edge into the predecessor is conditional,
  any conditional continuation qualifies, and a smaller one may exist. So each node keeps
  one predecessor per basis level, the smallest that keeps the path at that level.
- **basis** is the best over every followed path (ADR-0006): the strongest level at which
  the node is still reachable using only edges at least that strong. A second walk per
  stronger level finds it, and its ``why`` at that level is ``strongest_why``.
- **origins** is every origin reachable from the node, at any distance (DATA_MODEL §6).
- **package_init_only** and **type_checking_only**: every followed path uses a package-init
  edge, or an edge whose only reason is type-checking; that is, the node is not reachable
  without such edges (ADR-0005, ADR-0006). Listed, never scored (ADR-0009).

Between one importer and one imported file, the strongest followed edge is the step, an
``import`` edge before a ``package-init`` edge of the same basis. Origins are never in the
result. Pure: the graph is read, nothing else.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from prscope.model.basis import Basis, Reason
from prscope.model.graph import DepGraph, Edge
from prscope.model.impact import Affected, ChangedDependency
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_BLAST
from prscope.model.resolution import EdgeKind


def _rank(edge: Edge) -> tuple[Basis, bool]:
    return (edge.basis, edge.kind is EdgeKind.IMPORT)


def _steps_into(
    graph: DepGraph, node: RepoPath, follow: frozenset[Basis]
) -> list[tuple[RepoPath, Edge]]:
    """``(importer, its strongest followed edge to node)``, sorted by importer."""
    best: dict[RepoPath, Edge] = {}
    for edge in graph.edges_to(node):
        if edge.basis in follow and (edge.src not in best or _rank(edge) > _rank(best[edge.src])):
            best[edge.src] = edge
    return sorted(best.items())


@dataclass(frozen=True, slots=True)
class _Walk:
    hops: dict[RepoPath, int]
    level: dict[RepoPath, Basis]  # the strongest basis among the node's shortest paths
    step: dict[tuple[RepoPath, Basis], Edge]  # (node, level) -> edge to the chosen predecessor
    # (node, level) -> its path at that level. Paths share their suffixes: a node's path is
    # its step onto its predecessor's path at the same level, built once, so a chain of n
    # modules costs n lookups and tuple copies, not n * n lookups.
    _paths: dict[tuple[RepoPath, Basis], tuple[tuple[RepoPath, ...], tuple[Edge, ...]]] = field(
        default_factory=dict
    )

    def path(self, node: RepoPath, level: Basis) -> tuple[tuple[RepoPath, ...], tuple[Edge, ...]]:
        pending: list[RepoPath] = []
        here = node
        while (here, level) not in self._paths and (here, level) in self.step:
            pending.append(here)  # origins have no step
            here = self.step[(here, level)].dst
        nodes, edges = self._paths.get((here, level), ((here,), ()))
        for closer in reversed(pending):
            edge = self.step[(closer, level)]
            nodes, edges = (closer, *nodes), (edge, *edges)
            self._paths[(closer, level)] = (nodes, edges)
        return nodes, edges


def _walk(graph: DepGraph, seeds: list[RepoPath], levels: Sequence[Basis]) -> _Walk:
    """Layered search over edges whose basis is in ``levels`` (strongest first)."""
    follow = frozenset(levels)
    top = max(Basis)  # a path of no edges is as strong as anything
    hops = dict.fromkeys(seeds, 0)
    level = dict.fromkeys(seeds, top)
    step: dict[tuple[RepoPath, Basis], Edge] = {}
    frontier = seeds
    distance = 0
    while frontier:
        distance += 1
        candidates: dict[RepoPath, list[Edge]] = {}
        for closer in frontier:
            for importer, edge in _steps_into(graph, closer, follow):
                if importer not in hops:
                    candidates.setdefault(importer, []).append(edge)
        for node in sorted(candidates):
            hops[node] = distance
            for at in levels:
                fit = [e for e in candidates[node] if e.basis >= at and level[e.dst] >= at]
                if fit:
                    step[(node, at)] = min(fit, key=lambda e: e.dst)
            level[node] = next(at for at in levels if (node, at) in step)
        frontier = sorted(candidates)
    return _Walk(hops, level, step)


def _origin_masks(
    graph: DepGraph, seeds: list[RepoPath], follow: frozenset[Basis]
) -> dict[RepoPath, int]:
    """Bit i set when seed i is reachable from the node; a fixpoint, so order is irrelevant."""
    masks = {seed: 1 << i for i, seed in enumerate(seeds)}
    work = deque(seeds)
    while work:
        node = work.popleft()
        mask = masks[node]
        for importer, _ in _steps_into(graph, node, follow):
            old = masks.get(importer, 0)
            if old | mask != old:
                masks[importer] = old | mask
                work.append(importer)
    return masks


def reachable(
    graph: DepGraph,
    seeds: Iterable[RepoPath],
    follow: Sequence[Basis] = DEFAULT_BLAST.follow_bases,
    keep: Callable[[Edge], bool] = lambda edge: True,
) -> frozenset[RepoPath]:
    """Every node that reaches a seed over followed edges that ``keep`` accepts, seeds
    included; the walk goes on through seeds, as ``origins`` does."""
    allowed = frozenset(follow)
    seen = set(seeds)
    work = deque(sorted(seen))
    while work:
        node = work.popleft()
        for edge in graph.edges_to(node):
            if edge.basis in allowed and keep(edge) and edge.src not in seen:
                seen.add(edge.src)
                work.append(edge.src)
    return frozenset(seen)


def not_package_init(edge: Edge) -> bool:
    return edge.kind is not EdgeKind.PACKAGE_INIT


def not_type_checking_only(edge: Edge) -> bool:
    return edge.reasons != (Reason.TYPE_CHECKING,)


def changed_dependencies(
    graph: DepGraph,
    origins: Iterable[RepoPath],
    follow: Sequence[Basis] = DEFAULT_BLAST.follow_bases,
) -> list[ChangedDependency]:
    """Each origin that reaches other origins over followed edges, with those it reaches:
    a changed file is never affected, so its dependence is noted here instead."""
    seeds = sorted(set(origins))
    masks = _origin_masks(graph, seeds, frozenset(follow))
    found = []
    for i, seed in enumerate(seeds):
        others = tuple(s for j, s in enumerate(seeds) if j != i and masks[seed] >> j & 1)
        if others:
            found.append(ChangedDependency(seed, others))
    return found


def dependents(
    graph: DepGraph,
    origins: Iterable[RepoPath],
    follow: Sequence[Basis] = DEFAULT_BLAST.follow_bases,
) -> list[Affected]:
    """Every module that imports an origin directly or through others over followed edges,
    sorted by (hops, path)."""
    seeds = sorted(set(origins))
    levels = sorted(set(follow), reverse=True)
    main = _walk(graph, seeds, levels)
    stronger = {at: _walk(graph, seeds, [b for b in levels if b >= at]) for at in levels[:-1]}
    masks = _origin_masks(graph, seeds, frozenset(levels))
    by_import = reachable(graph, seeds, levels, not_package_init)
    by_runtime = reachable(graph, seeds, levels, not_type_checking_only)
    found: list[Affected] = []
    for node in sorted(set(main.hops) - set(seeds)):
        why, why_edges = main.path(node, main.level[node])
        best = max([main.level[node], *(at for at, w in stronger.items() if node in w.hops)])
        strongest_why = None
        if best > main.level[node]:
            strongest_why = stronger[best].path(node, best)[0]
        mask = masks[node]
        found.append(
            Affected(
                path=node,
                hops=main.hops[node],
                why=why,
                why_edges=why_edges,
                why_basis=main.level[node],
                basis=best,
                strongest_why=strongest_why,
                origins=tuple(seed for i, seed in enumerate(seeds) if mask >> i & 1),
                package_init_only=node not in by_import,
                type_checking_only=node not in by_runtime,
            )
        )
    return sorted(found, key=lambda affected: affected.sort_key)


def direct(found: Iterable[Affected]) -> list[Affected]:
    """Modules one import away from a changed file (SPEC §5 F3)."""
    return [affected for affected in found if affected.hops == 1]


def transitive(found: Iterable[Affected]) -> list[Affected]:
    """Modules two or more imports away from a changed file (SPEC §5 F3)."""
    return [affected for affected in found if affected.hops >= 2]
