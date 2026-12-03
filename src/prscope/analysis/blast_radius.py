"""Blast radius: every module that depends on the changed files (SPEC §5 F3, §9 cycles).

A multi-source breadth-first search over the reversed graph (``importers_of``), with every
origin at distance 0. Each node is visited once, so cycles terminate and the walk is
O(V + E); it is iterative, so a long chain cannot reach the recursion limit (static-only 4).

- **hops** is the distance to the nearest origin; a module direct for one origin and
  transitive for another is direct.
- **why** is one shortest path back to an origin. The frontier is walked in path order, so a
  node's predecessor is the smallest path one hop closer, which makes ``why`` the
  lexicographically smallest shortest path (DATA_MODEL §6's last tie-break; C6.2 puts the
  strongest basis before it).
- **origins** is every origin reachable from the node, at any distance (DATA_MODEL §6),
  found as a fixpoint of origin bitmasks over the same reversed edges.

Origins are never in the result. Pure: the graph is read, nothing else.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

from prscope.model.graph import DepGraph
from prscope.model.impact import Affected
from prscope.model.paths import RepoPath


def _distances(
    graph: DepGraph, seeds: list[RepoPath]
) -> tuple[dict[RepoPath, int], dict[RepoPath, RepoPath]]:
    """Hops and the chosen predecessor of every node reached from ``seeds``."""
    hops = dict.fromkeys(seeds, 0)
    pred: dict[RepoPath, RepoPath] = {}
    frontier = seeds
    distance = 0
    while frontier:
        distance += 1
        reached: list[RepoPath] = []
        for closer in frontier:  # sorted, so the first predecessor found is the smallest
            for importer in graph.importers_of(closer):
                if importer not in hops:
                    hops[importer] = distance
                    pred[importer] = closer
                    reached.append(importer)
        frontier = sorted(reached)
    return hops, pred


def _origin_masks(graph: DepGraph, seeds: list[RepoPath]) -> dict[RepoPath, int]:
    """Bit i set when seed i is reachable from the node; a fixpoint, so order is irrelevant."""
    masks = {seed: 1 << i for i, seed in enumerate(seeds)}
    work = deque(seeds)
    while work:
        node = work.popleft()
        mask = masks[node]
        for importer in graph.importers_of(node):
            old = masks.get(importer, 0)
            if old | mask != old:
                masks[importer] = old | mask
                work.append(importer)
    return masks


def dependents(graph: DepGraph, origins: Iterable[RepoPath]) -> list[Affected]:
    """Every module that imports an origin directly or through others, by (hops, path)."""
    seeds = sorted(set(origins))
    hops, pred = _distances(graph, seeds)
    masks = _origin_masks(graph, seeds)
    found: list[Affected] = []
    for node in sorted(pred):
        why = [node]
        while why[-1] in pred:
            why.append(pred[why[-1]])
        mask = masks[node]
        reachable = tuple(seed for i, seed in enumerate(seeds) if mask >> i & 1)
        found.append(Affected(node, hops[node], tuple(why), reachable))
    return sorted(found, key=lambda affected: affected.sort_key)


def direct(found: Iterable[Affected]) -> list[Affected]:
    """Modules one import away from a changed file (SPEC §5 F3)."""
    return [affected for affected in found if affected.hops == 1]


def transitive(found: Iterable[Affected]) -> list[Affected]:
    """Modules two or more imports away from a changed file (SPEC §5 F3)."""
    return [affected for affected in found if affected.hops >= 2]
