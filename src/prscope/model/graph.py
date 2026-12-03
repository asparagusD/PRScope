"""The dependency graph: path nodes and basis-carrying import edges (DATA_MODEL §5, ADR-0006).

``A → B`` means A imports B. Nodes are repository paths (ADR-0004), never module names, and
never external packages. An edge is ``confirmed`` or ``conditional``; ``heuristic`` links
live only in test impact, and ``not-analysed`` belongs to nodes (ADR-0006). Adjacency is
stored as sorted tuples; lookups use dictionaries built from them, so iteration order never
reaches an output (HC4). Strongly connected components are found iteratively (static-only 4).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Literal

from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.diagnostics import Code
from prscope.model.imports import FileFlags
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind

NodeStatus = Literal["parsed", "not-analysed", "ghost"]
ALL_KINDS: frozenset[EdgeKind] = frozenset(EdgeKind)


@dataclass(frozen=True, slots=True)
class Edge:
    src: RepoPath
    dst: RepoPath
    kind: EdgeKind
    basis: Basis  # CONFIRMED or CONDITIONAL only
    reasons: tuple[Reason, ...]  # sorted, unique; () exactly when CONFIRMED
    lines: tuple[int, ...]  # sorted, unique source lines of the statements merged here

    def __post_init__(self) -> None:
        if self.src == self.dst:
            raise ValueError("self-edges are dropped (IMPORT_RESOLUTION §4)")
        if self.basis not in (Basis.CONFIRMED, Basis.CONDITIONAL):
            raise ValueError("an edge is confirmed or conditional")
        if list(self.reasons) != sorted(set(self.reasons)):
            raise ValueError("reasons are sorted and unique")
        if (self.basis is Basis.CONFIRMED) != (not self.reasons):
            raise ValueError("reasons are given exactly when conditional")
        if not self.lines or list(self.lines) != sorted(set(self.lines)) or self.lines[0] < 1:
            raise ValueError("lines are sorted, unique and start at 1")


@dataclass(frozen=True, slots=True)
class NodeInfo:
    path: RepoPath
    modules: tuple[str, ...]  # every dotted name the file has, one per root; sorted
    role: Role
    is_init: bool
    status: NodeStatus
    flags: FileFlags = FileFlags()  # the parse's flags; empty unless parsed


@dataclass(frozen=True, slots=True)
class UnresolvedImport:
    """An import that names this repository but reaches no file (IMPORT_RESOLUTION §5-§6)."""

    path: RepoPath
    line: int
    module: str  # the dotted name looked up, or the relative spelling when there was none
    missing: tuple[str, ...]  # dotted names that did not resolve (C6 compares snapshots)
    code: Code  # unresolved-internal or unresolved-relative


@dataclass(frozen=True, slots=True)
class PossiblyInternal:
    """An external top-level name that looks like this repository's code (IR §7 rule 4,
    ADR-0015). Information only: resolution never changes."""

    name: str
    strength: Literal["strong", "weak"]  # a directory with .py files, or only a module stem
    count: int  # matching candidates, before the cap
    candidates: tuple[str, ...]  # repository paths of directories or files, sorted, capped


Adjacency = tuple[tuple[RepoPath, tuple[Edge, ...]], ...]


@dataclass(frozen=True, slots=True)
class DepGraph:
    nodes: tuple[NodeInfo, ...]  # sorted by path
    forward: Adjacency  # by src; each node's edges by (dst, kind)
    reverse: Adjacency  # by dst; each node's edges by (src, kind)
    _out: dict[RepoPath, tuple[Edge, ...]] = field(init=False, repr=False, compare=False)
    _in: dict[RepoPath, tuple[Edge, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        paths = [node.path for node in self.nodes]
        if paths != sorted(set(paths)):
            raise ValueError("nodes are sorted and unique by path")
        known = set(paths)
        if any(
            e.src not in known or e.dst not in known for _, edges in self.forward for e in edges
        ):
            raise ValueError("every edge joins two nodes")
        object.__setattr__(self, "_out", dict(self.forward))
        object.__setattr__(self, "_in", dict(self.reverse))

    @classmethod
    def of(cls, nodes: Iterable[NodeInfo], edges: Iterable[Edge]) -> DepGraph:
        """The graph of these nodes and edges, sorted as DATA_MODEL §5 says."""
        out: dict[RepoPath, list[Edge]] = {}
        into: dict[RepoPath, list[Edge]] = {}
        for edge in edges:
            out.setdefault(edge.src, []).append(edge)
            into.setdefault(edge.dst, []).append(edge)
        return cls(
            nodes=tuple(sorted(nodes, key=lambda node: node.path)),
            forward=tuple(
                (src, tuple(sorted(out[src], key=lambda e: (e.dst, e.kind.value))))
                for src in sorted(out)
            ),
            reverse=tuple(
                (dst, tuple(sorted(into[dst], key=lambda e: (e.src, e.kind.value))))
                for dst in sorted(into)
            ),
        )

    def edges_from(self, path: RepoPath) -> tuple[Edge, ...]:
        return self._out.get(path, ())

    def edges_to(self, path: RepoPath) -> tuple[Edge, ...]:
        return self._in.get(path, ())

    def imports_of(
        self, path: RepoPath, kinds: Collection[EdgeKind] = ALL_KINDS
    ) -> tuple[RepoPath, ...]:
        """The files ``path`` imports, sorted and distinct."""
        return tuple(sorted({e.dst for e in self.edges_from(path) if e.kind in kinds}))

    def importers_of(
        self, path: RepoPath, kinds: Collection[EdgeKind] = ALL_KINDS
    ) -> tuple[RepoPath, ...]:
        """The files that import ``path``, sorted and distinct."""
        return tuple(sorted({e.src for e in self.edges_to(path) if e.kind in kinds}))

    def fan_in(self, path: RepoPath, kinds: Collection[EdgeKind] = ALL_KINDS) -> int:
        return len(self.importers_of(path, kinds))

    def fan_out(self, path: RepoPath, kinds: Collection[EdgeKind] = ALL_KINDS) -> int:
        return len(self.imports_of(path, kinds))

    def components(self) -> tuple[tuple[RepoPath, ...], ...]:
        """Strongly connected components of more than one file (import cycles, SPEC §9),
        each sorted, sorted by first path. Tarjan's algorithm with an explicit stack."""
        index: dict[RepoPath, int] = {}
        low: dict[RepoPath, int] = {}
        stack: list[RepoPath] = []
        on_stack: set[RepoPath] = set()
        found: list[tuple[RepoPath, ...]] = []
        for start in (node.path for node in self.nodes):
            if start in index:
                continue
            index[start] = low[start] = len(index)
            stack.append(start)
            on_stack.add(start)
            work = [(start, iter(self.imports_of(start)))]
            while work:
                node, successors = work[-1]
                nxt = next(successors, None)
                if nxt is not None:
                    if nxt not in index:
                        index[nxt] = low[nxt] = len(index)
                        stack.append(nxt)
                        on_stack.add(nxt)
                        work.append((nxt, iter(self.imports_of(nxt))))
                    elif nxt in on_stack:
                        low[node] = min(low[node], index[nxt])
                    continue
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    component: list[RepoPath] = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        component.append(member)
                        if member == node:
                            break
                    if len(component) > 1:
                        found.append(tuple(sorted(component)))
        return tuple(sorted(found))

    def subgraph(self, paths: Collection[RepoPath]) -> DepGraph:
        """The graph induced on ``paths``: those nodes and the edges between them."""
        keep = set(paths)
        return DepGraph.of(
            (node for node in self.nodes if node.path in keep),
            (e for src, edges in self.forward if src in keep for e in edges if e.dst in keep),
        )
