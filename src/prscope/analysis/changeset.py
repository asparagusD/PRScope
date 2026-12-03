"""From a change set to traversal origins, the blast radius and structural findings
(DATA_MODEL §2, §6; SPEC §5 F3, §9; A3, A5; ADR-0006, ADR-0007).

**Origins.** Added and modified Python files and the new path of renames, all at head; and
the ghosts of deleted, renamed-away and type-changed Python files, which stand at head for
the merge-base paths (ADR-0007: one head graph with ghosts, not a second graph). Changed
test files are origins too.

**The split (A3).** Dependents that are test or test-support files go to
``test_dependents`` for the test mapping (C7); ``affected`` holds source modules only. No
changed file is ever listed: a changed file that depends on another changed file is noted
once, as a ``ChangedDependency``.

**Structural findings.** Facts about the change set, with evidence and no words:
- ``init-changed``: a changed ``__init__.py`` with source dependents; the evidence counts
  them, and separately those that reach it only through package-init edges (A5).
- ``packaging-changed``: a file matching the policy's packaging names.
- ``parse-failed-in-change``: a changed Python file not analysed at head. Its dependents
  are still found: their edges come from their own parses, and only the file's outgoing
  edges are lost. The evidence counts them.
- ``dynamic-import-in-change``: a changed file with imports whose names are computed.

Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from fnmatch import fnmatchcase

from prscope.analysis.blast_radius import (
    changed_dependencies,
    dependents,
    not_package_init,
    reachable,
)
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.graph import DepGraph
from prscope.model.impact import BlastRadius, Finding, FindingCode
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_BLAST, BlastPolicy

_PY = ".py"
_INIT = "__init__.py"
_GONE = (ChangeKind.DELETED, ChangeKind.TYPE_CHANGED)


def ghost_paths(files: Iterable[ChangedFile]) -> tuple[RepoPath, ...]:
    """Merge-base paths of Python files deleted, renamed away or type-changed: their names
    stay importable as ghosts (A6, ADR-0007)."""
    gone: set[RepoPath] = set()
    for changed in files:
        if not changed.is_python:
            continue
        if changed.kind is ChangeKind.RENAMED and changed.old_path is not None:
            if changed.old_path.value.endswith(_PY):
                gone.add(changed.old_path)
        elif changed.kind in _GONE and changed.path.value.endswith(_PY):
            gone.add(changed.path)
    return tuple(sorted(gone))


def _present(files: Iterable[ChangedFile]) -> list[RepoPath]:
    """Changed Python files that exist at head as Python files."""
    return sorted(
        c.path for c in files if c.is_python and c.path.value.endswith(_PY) and c.kind not in _GONE
    )


def origins(files: Iterable[ChangedFile]) -> tuple[RepoPath, ...]:
    """The traversal's seeds, sorted (SPEC §5 F3, §9)."""
    files = list(files)
    return tuple(sorted({*_present(files), *ghost_paths(files)}))


def blast_radius(
    graph: DepGraph, files: Iterable[ChangedFile], policy: BlastPolicy = DEFAULT_BLAST
) -> BlastRadius:
    """Every dependent of the change set, split into source modules and tests (A3)."""
    seeds = origins(files)
    found = dependents(graph, seeds, policy.follow_bases)
    roles = {node.path: node.role for node in graph.nodes}
    return BlastRadius(
        origins=seeds,
        affected=tuple(a for a in found if roles.get(a.path) is not Role.TEST),
        test_dependents=tuple(a for a in found if roles.get(a.path) is Role.TEST),
        changed=tuple(changed_dependencies(graph, seeds, policy.follow_bases)),
    )


def _name(path: RepoPath) -> str:
    return path.value.rsplit(SEPARATOR, 1)[-1]


def _count(radius: BlastRadius, origin: RepoPath) -> int:
    return sum(1 for a in radius.affected if origin in a.origins)


def structural_findings(
    files: Iterable[ChangedFile],
    graph: DepGraph,
    radius: BlastRadius,
    parse_failures: Mapping[RepoPath, str],
    policy: BlastPolicy = DEFAULT_BLAST,
) -> list[Finding]:
    """The structural findings of a change set, sorted. ``parse_failures`` maps a changed
    Python file not analysed at head to its diagnostic code."""
    files = list(files)
    nodes = {node.path: node for node in graph.nodes}
    found: list[Finding] = []
    for changed in files:
        pattern = next(
            (g for g in policy.packaging_files if fnmatchcase(_name(changed.path), g)), None
        )
        if pattern is not None:
            found.append(
                Finding(FindingCode.PACKAGING_CHANGED, "notice", changed.path, (("file", pattern),))
            )
    for path in _present(files):
        node = nodes.get(path)
        count = _count(radius, path)
        if _name(path) == _INIT and count:
            direct_way = reachable(graph, [path], policy.follow_bases, not_package_init)
            only_init = sum(
                1 for a in radius.affected if path in a.origins and a.path not in direct_way
            )
            evidence = [("dependents", str(count)), ("package_init_only", str(only_init))]
            if node is not None and node.modules:
                evidence.append(("package", node.modules[0]))
            found.append(Finding(FindingCode.INIT_CHANGED, "notice", path, tuple(sorted(evidence))))
        if path in parse_failures:
            evidence = [("dependents", str(count)), ("diagnostic", parse_failures[path])]
            found.append(
                Finding(FindingCode.PARSE_FAILED_IN_CHANGE, "notice", path, tuple(evidence))
            )
        sites = node.flags.dynamic_sites if node is not None else ()
        if sites:
            evidence = [("line", str(sites[0])), ("sites", str(len(sites)))]
            found.append(
                Finding(FindingCode.DYNAMIC_IMPORT_IN_CHANGE, "notice", path, tuple(evidence))
            )
    return sorted(found, key=lambda finding: finding.sort_key)
