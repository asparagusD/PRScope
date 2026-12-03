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

**Roots that look wrong (IR §2, ADR-0004, ADR-0015).** One `roots-suspect` warning per
reason, never a change to resolution: `no-internal-edges` (at least
`roots_suspect_min_modules` source modules and no internal import edge), `nested-src`
(Python files under a `src` directory below the top level that is not a root), and
`possibly-internal` (files importing a strongly matched top-level name number at least 1
and reach `possibly_internal_min_count`, or `possibly_internal_min_percent` of the internal
import edges, in integer arithmetic).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from prscope.analysis.classify import role
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import INIT, PY_SUFFIX, Layout
from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.graph import DepGraph, Edge, NodeInfo, PossiblyInternal, UnresolvedImport
from prscope.model.imports import FileFlags, ParseOutcome
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_GRAPH, DEFAULT_ROLES, GraphPolicy, RolePolicy
from prscope.model.resolution import EdgeKind, Status

_UNRESOLVED_CODES = (Code.UNRESOLVED_INTERNAL, Code.UNRESOLVED_RELATIVE)
NamesByFile = tuple[tuple[RepoPath, tuple[str, ...]], ...]


@dataclass(frozen=True, slots=True)
class GraphResult:
    graph: DepGraph
    unresolved: tuple[UnresolvedImport, ...]  # by (path, line, module)
    external: NamesByFile  # by path; names sorted
    stdlib: NamesByFile
    diagnostics: tuple[Diagnostic, ...]  # resolution and look-alike diagnostics, sorted
    possibly_internal: tuple[PossiblyInternal, ...] = ()  # by name


def _names(by_file: dict[RepoPath, set[str]]) -> NamesByFile:
    return tuple((path, tuple(sorted(by_file[path]))) for path in sorted(by_file))


def _portions(external: Mapping[RepoPath, set[str]], layout: Layout) -> dict[str, set[str]]:
    """ADR-0026: for each external top-level name, the directories that are its namespace
    portions in this snapshot's layout, under a root in the search order of a file that
    imports it. Resolution saw them, so they say nothing about wrong roots."""
    found: dict[str, set[str]] = {}
    for path, names in external.items():
        order = layout.search_order(path)
        for top in {name.split(".")[0] for name in names}:
            for root in order:
                if layout.index(root).is_namespace(top):
                    portion = top if root == "." else f"{root}{SEPARATOR}{top}"
                    found.setdefault(top, set()).add(portion)
    return found


def _lookalikes(
    names: set[str],
    python: Iterable[str],
    policy: GraphPolicy,
    portions: Mapping[str, set[str]],
) -> tuple[PossiblyInternal, ...]:
    """IR §7 rule 4, ADR-0015 as superseded by ADR-0026: an external top-level name that
    equals a directory holding ``.py`` files (strong, namespace directories included,
    except the name's own namespace portions under the importers' roots) or a module stem
    (weak) in either snapshot. External names are never stdlib names, so weak matches
    exclude them."""
    directories: dict[str, set[str]] = {}
    stems: dict[str, set[str]] = {}
    for path in python:
        *dirs, filename = path.split(SEPARATOR)
        for depth, name in enumerate(dirs, start=1):
            directories.setdefault(name, set()).add(SEPARATOR.join(dirs[:depth]))
        if filename != INIT:
            stems.setdefault(filename.removesuffix(PY_SUFFIX), set()).add(path)
    found = []
    for name in sorted(names):
        strong = directories.get(name, set()) - portions.get(name, set())
        matches = sorted(strong or stems.get(name, set()))
        if matches:
            cap = policy.max_possibly_internal_candidates
            strength: Literal["strong", "weak"] = "strong" if strong else "weak"
            found.append(PossiblyInternal(name, strength, len(matches), tuple(matches[:cap])))
    return tuple(found)


def _roots_suspect(
    nodes: list[NodeInfo],
    edges: list[Edge],
    external: Mapping[RepoPath, set[str]],
    lookalikes: tuple[PossiblyInternal, ...],
    layout: Layout,
    policy: GraphPolicy,
) -> list[Diagnostic]:
    internal = sum(1 for edge in edges if edge.kind is EdgeKind.IMPORT)
    sources = sum(1 for node in nodes if node.role is Role.SOURCE and node.status != "ghost")
    reasons = []
    if sources >= policy.roots_suspect_min_modules and internal == 0:
        reasons.append("no-internal-edges")
    roots = {*layout.shared_roots, *(r for project in layout.projects for r in project.roots)}
    for node in nodes:
        parents = node.path.value.split(SEPARATOR)[:-1]
        nested = (
            SEPARATOR.join(parents[: depth + 1])
            for depth in range(1, len(parents))
            if parents[depth] == "src"
        )
        if node.status != "ghost" and any(directory not in roots for directory in nested):
            reasons.append("nested-src")
            break
    strong = {item.name for item in lookalikes if item.strength == "strong"}
    matches = sum(
        1
        for names in external.values()
        for top in {n.split(".")[0] for n in names}
        if top in strong
    )
    if matches >= 1 and (
        matches >= policy.possibly_internal_min_count
        or 100 * matches >= policy.possibly_internal_min_percent * internal
    ):
        reasons.append("possibly-internal")
    return [Diagnostic.of(Code.ROOTS_SUSPECT, detail=reason) for reason in reasons]


def build_graph(
    files: Iterable[RepoPath],
    outcomes: Mapping[RepoPath, ParseOutcome],
    layout: Layout,
    roles: RolePolicy = DEFAULT_ROLES,
    dependencies: frozenset[str] = frozenset(),
    other_snapshot: Iterable[RepoPath] = (),
    policy: GraphPolicy = DEFAULT_GRAPH,
) -> GraphResult:
    """The graph of the snapshot's Python ``files`` (after the ``max_files`` cap). A file
    with no analysed outcome is a ``not-analysed`` node with no outgoing edges; a target
    outside ``files`` still becomes a node, so no dependency is lost. ``other_snapshot``
    holds the other snapshot's Python files, for ``possibly-internal`` (ADR-0015)."""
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
        for name, file in (*index.modules, *index.ghosts):
            names.setdefault(file, []).append(name)
    nodes = []
    listed = set(python)
    ghosts = layout.ghost_paths
    for path in sorted({*python, *(e.dst for e in edges)}):
        outcome = outcomes.get(path) if path in listed else None
        parsed = outcome is not None and outcome.analysed
        ghost = path not in listed and path in ghosts  # deleted or renamed by the PR (A6)
        nodes.append(
            NodeInfo(
                path=path,
                modules=tuple(sorted(names.get(path, ()))),
                role=role(path, roles),
                is_init=path.value.rsplit(SEPARATOR, 1)[-1] == INIT,
                status="parsed" if parsed else "ghost" if ghost else "not-analysed",
                flags=outcome.flags if outcome is not None and parsed else FileFlags(),
            )
        )
    tops = {name.split(".")[0] for _, names in external.items() for name in names}
    every = {p.value for p in python} | {p.value for p in other_snapshot}
    lookalikes = _lookalikes(tops, sorted(every), policy, _portions(external, layout))
    for item in lookalikes:  # one per name; the path names the first candidate
        where = RepoPath(item.candidates[0])
        notes.add(Diagnostic.of(Code.POSSIBLY_INTERNAL, path=where, detail=item.strength))
    notes.update(_roots_suspect(nodes, edges, external, lookalikes, layout, policy))
    return GraphResult(
        graph=DepGraph.of(nodes, edges),
        unresolved=tuple(sorted(unresolved, key=lambda u: (u.path, u.line, u.module))),
        external=_names(external),
        stdlib=_names(stdlib),
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
        possibly_internal=lookalikes,
    )
