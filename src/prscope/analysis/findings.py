"""Findings about the change: imports that no longer resolve (ADR-0007, SPEC §9, A6).

ADR-0007 keeps one graph, the head's. Deleted, renamed-away and type-changed Python files
are ghosts there, so their unchanged importers still reach them and are found by the blast
radius. What changed is resolution, and this module states it as a fact:

``import-no-longer-resolves``: an import of a file that existed at the merge-base resolved
there to a repository file, and at head it reaches only a ghost, or no repository file at
all, whatever the cause (deletion, rename, type change, a root move). The record is resolved
twice: at head with the head layout, and at the merge-base with the merge-base's names
(a layout built from ``ls-tree`` names, no parse). Only records that did not reach a real
file at head are resolved again. The importer must exist at the merge-base (its old path
when it was renamed); a file added in the pull request has nothing that "no longer" holds.

Package-init targets (an ancestor ``__init__.py``) are not counted: the import itself may
still resolve. The merge-base resolution uses the head's ``__init__`` bindings, which only
choose between submodule and attribute, never whether a name is internal.

The evidence says what resolved where; the words are the renderers' (honest-impact 6).
Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from prscope.analysis.graph import GraphResult
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import Layout
from prscope.model.impact import Finding, FindingCode
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.resolution import Resolution, Status, Target, Via


def roots_changed(base: Layout, head: Layout) -> bool:
    """Whether the roots or projects differ between the snapshots (ADR-0007 caveat)."""
    return (base.shared_roots, base.projects) != (head.shared_roots, head.projects)


def _tops(layout: Layout) -> frozenset[str]:
    names = {name for index in layout.indexes for name, _ in index.modules}
    names |= {name for index in layout.indexes for name in index.namespaces}
    return frozenset(name.split(".")[0] for name in names)


def _candidates(head: GraphResult, base_tops: frozenset[str]) -> list[RepoPath]:
    """Files with a head import that may have stopped resolving: an unresolved import, an
    edge to a ghost, or an external name whose top level was internal at the merge-base."""
    graph = head.graph
    ghosts = {node.path for node in graph.nodes if node.status == "ghost"}
    found = {u.path for u in head.unresolved}
    found |= {e.src for ghost in ghosts for e in graph.edges_to(ghost)}
    found |= {
        path
        for path, names in head.external
        if any(name.split(".")[0] in base_tops for name in names)
    }
    return sorted(found)


def _real(targets: Iterable[Target], ghosts: frozenset[RepoPath]) -> list[Target]:
    return [t for t in targets if t.via is not Via.PARENT_PACKAGE and t.path not in ghosts]


def _lost_target(
    now: Resolution, before: Resolution, ghosts: frozenset[RepoPath]
) -> RepoPath | None:
    """The merge-base path the import no longer reaches, or None if nothing was lost."""
    reached_before = _real(before.targets, frozenset())
    if before.status is not Status.INTERNAL or not reached_before:
        return None
    gone = [t.path for t in now.targets if t.via is not Via.PARENT_PACKAGE and t.path in ghosts]
    if gone:
        return gone[0]
    if now.status is Status.INTERNAL and _real(now.targets, ghosts):
        return None
    return reached_before[0].path


def no_longer_resolves(
    head: GraphResult,
    outcomes: Mapping[RepoPath, ParseOutcome],
    head_layout: Layout,
    base_layout: Layout,
    at_merge_base: Mapping[RepoPath, RepoPath],
) -> list[Finding]:
    """One ``import-no-longer-resolves`` finding per head import record that lost its
    target, sorted. ``at_merge_base`` maps a head path to the importer's merge-base path,
    for every Python file present at both."""
    ghosts = head_layout.ghost_paths
    bindings = {path: outcome.flags.bindings for path, outcome in outcomes.items()}
    moved = roots_changed(base_layout, head_layout)
    found: set[Finding] = set()
    for path in _candidates(head, _tops(base_layout)):
        outcome = outcomes.get(path)
        before_path = at_merge_base.get(path)
        if outcome is None or not outcome.analysed or before_path is None:
            continue
        for record in outcome.imports:
            now = resolve(record, path, head_layout, bindings=bindings)
            if now.status is Status.INTERNAL and not any(t.path in ghosts for t in now.targets):
                continue  # still reaches only real files
            before = resolve(record, before_path, base_layout, bindings=bindings)
            lost = _lost_target(now, before, ghosts)
            if lost is None:
                continue
            evidence = [("line", str(record.line)), ("module", now.module), ("target", lost.value)]
            if moved:
                evidence.append(("roots_changed", "true"))
            found.add(
                Finding(
                    FindingCode.IMPORT_NO_LONGER_RESOLVES,
                    "notice",
                    path,
                    tuple(sorted(evidence)),
                )
            )
    return sorted(found, key=lambda finding: finding.sort_key)
