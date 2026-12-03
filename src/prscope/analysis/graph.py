"""Build the dependency graph of one snapshot (IMPORT_RESOLUTION §4, ADR-0005, ADR-0006).

Every record of every parsed file is resolved; each target becomes an edge ``importer →
target``. Statements that give the same ``(src, dst, kind)`` merge into one edge (§4 step
6): its basis is the strongest of them, since one unconditional statement is enough
evidence; its reasons are those of the statements at that basis; its lines are every
statement's line. ``import`` and ``package-init`` edges never merge, so one kind's evidence
never strengthens the other's (ADR-0005). Self-edges were already dropped by the resolver.

External and standard-library names are kept per file for the report's statistics, never as
nodes. Unresolved imports are kept with their missing names: C6 compares them across
snapshots (A6).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from prscope.analysis.classify import role
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import INIT, Layout
from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.imports import FileFlags, ParseOutcome
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_ROLES, RolePolicy
from prscope.model.resolution import EdgeKind, Status

_UNRESOLVED_CODES = (Code.UNRESOLVED_INTERNAL, Code.UNRESOLVED_RELATIVE)
NamesByFile = tuple[tuple[RepoPath, tuple[str, ...]], ...]


@dataclass(frozen=True, slots=True)
class UnresolvedImport:
    path: RepoPath
    line: int
    module: str  # the dotted name looked up, or the relative spelling when there was none
    missing: tuple[str, ...]  # dotted names that did not resolve
    code: Code  # unresolved-internal or unresolved-relative


@dataclass(frozen=True, slots=True)
class GraphResult:
    graph: DepGraph
    unresolved: tuple[UnresolvedImport, ...]  # by (path, line, module)
    external: NamesByFile  # by path; names sorted
    stdlib: NamesByFile
    diagnostics: tuple[Diagnostic, ...]  # resolution diagnostics, sorted and unique


def _names(by_file: dict[RepoPath, set[str]]) -> NamesByFile:
    return tuple((path, tuple(sorted(by_file[path]))) for path in sorted(by_file))


def build_graph(
    files: Iterable[RepoPath],
    outcomes: Mapping[RepoPath, ParseOutcome],
    layout: Layout,
    roles: RolePolicy = DEFAULT_ROLES,
    dependencies: frozenset[str] = frozenset(),
) -> GraphResult:
    """The graph of the snapshot's Python ``files`` (after the ``max_files`` cap). A file
    with no analysed outcome is a ``not-analysed`` node with no outgoing edges; a target
    outside ``files`` still becomes a node, so no dependency is lost."""
    python = sorted(set(files))
    bindings = {path: outcome.flags.bindings for path, outcome in outcomes.items()}
    evidence: dict[
        tuple[RepoPath, RepoPath, EdgeKind], list[tuple[Basis, tuple[Reason, ...], int]]
    ] = {}
    external: dict[RepoPath, set[str]] = {}
    stdlib: dict[RepoPath, set[str]] = {}
    unresolved: list[UnresolvedImport] = []
    notes: set[Diagnostic] = set()
    for path in python:
        outcome = outcomes.get(path)
        if outcome is None or not outcome.analysed:
            continue
        for record in outcome.imports:
            found = resolve(record, path, layout, bindings=bindings, dependencies=dependencies)
            notes.update(found.diagnostics)
            if found.status is Status.EXTERNAL:
                external.setdefault(path, set()).add(found.module)
            elif found.status is Status.STDLIB:
                stdlib.setdefault(path, set()).add(found.module)
            code = next((d.code for d in found.diagnostics if d.code in _UNRESOLVED_CODES), None)
            if code is not None:
                unresolved.append(
                    UnresolvedImport(path, record.line, found.module, found.missing, code)
                )
            for target in found.targets:
                key = (path, target.path, target.kind)
                evidence.setdefault(key, []).append((target.basis, target.reasons, record.line))
    edges = []
    for (src, dst, kind), items in evidence.items():
        best = max(basis for basis, _, _ in items)
        reasons = sorted({r for basis, rs, _ in items if basis is best for r in rs})
        lines = tuple(sorted({line for _, _, line in items}))
        edges.append(Edge(src, dst, kind, best, tuple(reasons), lines))
    names: dict[RepoPath, list[str]] = {}
    for index in layout.indexes:
        for name, file in index.modules:
            names.setdefault(file, []).append(name)
    nodes = []
    for path in sorted({*python, *(e.dst for e in edges)}):
        outcome = outcomes.get(path) if path in python else None
        parsed = outcome is not None and outcome.analysed
        nodes.append(
            NodeInfo(
                path=path,
                modules=tuple(sorted(names.get(path, ()))),
                role=role(path, roles),
                is_init=path.value.rsplit(SEPARATOR, 1)[-1] == INIT,
                status="parsed" if parsed else "not-analysed",
                flags=outcome.flags if outcome is not None and parsed else FileFlags(),
            )
        )
    return GraphResult(
        graph=DepGraph.of(nodes, edges),
        unresolved=tuple(sorted(unresolved, key=lambda u: (u.path, u.line, u.module))),
        external=_names(external),
        stdlib=_names(stdlib),
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
    )
