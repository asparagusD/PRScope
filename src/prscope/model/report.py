"""The report, reduced to what the pipeline computes so far (C3.5, C4.5, C5.5, C6.5).

The full contract (DATA_MODEL.md §8, ADR-0011) replaces this in C8.1: its field table,
validator and schema 1.0. Until then the report carries the commits, the merge-base, the
changed files, the stats so far, the blast radius (affected source modules with hops,
why-path, basis and origins; changed files that depend on others), the findings, the
graph induced on the changed and affected files, and the diagnostics. ``status`` stays
``incomplete``: test impact is empty and the score is 0 with the reason
``not-yet-computed`` and no level.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile
from prscope.model.diagnostics import Diagnostic
from prscope.model.graph import NodeInfo
from prscope.model.impact import Affected, ChangedDependency, Finding, TestImpact, TestMapping
from prscope.model.resolution import EdgeKind
from prscope.model.risk import Risk

# Not "1.0": this skeleton does not meet the 1.0 contract, so it must not claim it.
# 0.2 adds the merge-base, changed files, stats and diagnostics (C3.5).
# 0.3 adds parsed, not_analysed and diagnostics_by_code to the stats (C4.5), named as in
# DATA_MODEL §8.
# 0.4 adds the head graph's modules, edges_by_basis, unresolved_imports and cycles (C5.5).
# 0.5 adds affected records, changed_dependencies, findings, the report graph, and the
# stats edges, direct, transitive and package_init_only (C6.5).
# 0.6 adds the test mapping (tests as relation records, no_importing_test, no_related_test,
# ambiguous_name_matches, conftest_scopes), the stats related_tests, no_importing_test and
# no_related_test, the full potential change impact record, and the edge reason `lazy`
# (ADR-0024) (C7.1-C7.4).
# 0.7 adds the `config` section: where the configuration came from, whether the PR changes
# it and which keys, and the roots and projects resolved against (C7.5, A7, ADR-0010).
SKELETON_SCHEMA_VERSION = "0.7"

# At most this many changed configuration keys are listed (DATA_MODEL §8).
MAX_CHANGED_KEYS = 64

# Always printed (honest-impact 8, DATA_MODEL §8); the renderers own the sentences.
PERMANENT_LIMITATIONS = (
    "dynamic-not-traced",
    "merge-base-only",
    "python-version",
    "static-only",
    "unsupported-imports",
)


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    version: str
    python: str
    git: str  # the `git version` line (A16, ADR-0001)


@dataclass(frozen=True, slots=True)
class PullRequestRefs:
    base: str
    head: str
    merge_base: str | None  # None when base and head share no history here
    behind_base: int | None  # commits on base not in head (ADR-0003); None as above


@dataclass(frozen=True, slots=True)
class Stats:
    python_files: int  # regular, non-excluded .py files in the head snapshot, after the cap
    parsed: int  # of those, files whose imports are known
    not_analysed: int  # the rest: refused, over budget, or failed to parse
    diagnostics_by_code: tuple[tuple[str, int], ...]  # sorted by code; every diagnostic
    changed_python: int
    changed_other: int
    python_source_changed: bool  # RISK_MODEL §2: false means nothing is scored
    # The head graph (C5.5): files with a dotted name, edges by basis label (every label
    # present, zero included), imports that name the repository but reach no file, and
    # import cycles (strongly connected components of more than one file).
    modules: int = 0
    edges_by_basis: tuple[tuple[str, int], ...] = (("conditional", 0), ("confirmed", 0))
    unresolved_imports: int = 0
    cycles: int = 0
    # The blast radius (C6.5): every head-graph edge, and the affected source modules at
    # one hop, at two or more, and those reached only through package-init edges.
    edges: int = 0
    direct: int = 0
    transitive: int = 0
    package_init_only: int = 0
    # The test mapping (C7.1, C7.2; ADR-0008): test files with any relation, live changed
    # source modules no test imports (the test-gap input), and changed or affected source
    # modules with no related test at all.
    related_tests: int = 0
    no_importing_test: int = 0
    no_related_test: int = 0


@dataclass(frozen=True, slots=True)
class ReportConfig:
    """Which configuration was applied (DATA_MODEL §8, A7, pre-mortem 1)."""

    source: str  # "merge-base:pyproject.toml", "defaults" or "cli"; never a path
    changed_in_pr: bool  # the PR edits `[tool.prscope]`; the merge-base's still applies
    changed_keys: tuple[str, ...]  # sorted, capped at MAX_CHANGED_KEYS, each at 128
    roots: tuple[str, ...]  # the shared roots resolved against at head, "." last
    projects: tuple[str, ...]  # configured project names present at head


DEFAULT_REPORT_CONFIG = ReportConfig("defaults", False, (), (".",), ())


@dataclass(frozen=True, slots=True)
class ReportEdge:
    """One edge of the report's graph; endpoints are indexes into its nodes (ADR-0011)."""

    src: int
    dst: int
    kind: EdgeKind
    basis: Basis
    reasons: tuple[Reason, ...]
    lines: tuple[int, ...]  # the first max_lines_per_edge source lines
    line_count: int  # every line, before the cap


@dataclass(frozen=True, slots=True)
class ReportGraph:
    """The subgraph induced on the changed and affected files, capped (DATA_MODEL §8)."""

    nodes: tuple[NodeInfo, ...]  # by path
    edges: tuple[ReportEdge, ...]  # by (src path, dst path, kind)
    truncated: bool  # a cap left out nodes or edges


EMPTY_GRAPH = ReportGraph((), (), False)


def test_impact_dict(impact: TestImpact) -> dict[str, object]:
    return {
        "path": impact.path.value,
        "relation": impact.relation.value,
        "basis": impact.basis.label,
        "subject": impact.subject.value,
        "via": impact.via.value if impact.via is not None else None,
        "hops": impact.hops,
        "why": [p.value for p in impact.why],
    }


def tests_dicts(mapping: TestMapping) -> dict[str, object]:
    """The test mapping's lists, each in its DATA_MODEL §6 order."""
    return {
        "tests": [test_impact_dict(t) for t in sorted(mapping.relations, key=lambda t: t.sort_key)],
        "no_importing_test": [
            {"path": u.path.value, "name_matches": [p.value for p in u.name_matches]}
            for u in sorted(mapping.no_importing_test, key=lambda u: u.path)
        ],
        "no_related_test": sorted(p.value for p in mapping.no_related_test),
        "ambiguous_name_matches": [
            {"subject": a.subject.value, "candidates": [p.value for p in a.candidates]}
            for a in sorted(mapping.ambiguous, key=lambda a: a.subject)
        ],
        "conftest_scopes": [
            {
                "conftest": s.conftest.value,
                "directory": s.directory,
                "tests": [p.value for p in s.tests],
                "count": s.count,
            }
            for s in sorted(mapping.conftest, key=lambda s: s.conftest)
        ],
    }


def risk_dict(risk: Risk | None) -> dict[str, object] | None:
    """Potential change impact (DATA_MODEL §7); factors in RISK_MODEL §3's fixed order."""
    if risk is None:
        return None
    return {
        "score": risk.score,
        "level": risk.level,
        "pre_floor": risk.pre_floor,
        "lower_bound": risk.lower_bound,
        "note": risk.note,
        "factors": [
            {
                "id": f.id.value,
                "raw": f.raw,
                "normalised": f.normalised,
                "weight": f.weight,
                "points": f.points,
                "saturation": f.saturation,
                "reason": f.reason,
                "detail": dict(f.detail),
                "subjects": list(f.subjects),
            }
            for f in risk.factors
        ],
        "floors": [
            {
                "id": f.id.value,
                "applied": f.applied,
                "minimum": f.minimum,
                "minimum_level": f.minimum_level,
            }
            for f in sorted(risk.floors, key=lambda f: f.id)
        ],
    }


def changed_file_dict(changed: ChangedFile) -> dict[str, object]:
    return {
        "path": changed.path.value,
        "old_path": changed.old_path.value if changed.old_path is not None else None,
        "kind": changed.kind.value,
        "is_python": changed.is_python,
        "role": changed.role.value,
        "lines_added": changed.lines_added,
        "lines_removed": changed.lines_removed,
    }


def diagnostic_dict(diagnostic: Diagnostic) -> dict[str, object]:
    return {
        "code": diagnostic.code.value,
        "severity": diagnostic.severity.value,
        "path": diagnostic.path.value if diagnostic.path is not None else None,
        "line": diagnostic.line,
        "detail": diagnostic.detail,
    }


def affected_dict(affected: Affected) -> dict[str, object]:
    return {
        "path": affected.path.value,
        "hops": affected.hops,
        "why": [p.value for p in affected.why],
        "basis": affected.basis.label,
        "why_basis": affected.why_basis.label,
        "strongest_why": (
            None if affected.strongest_why is None else [p.value for p in affected.strongest_why]
        ),
        "origins": [p.value for p in affected.origins],
        "package_init_only": affected.package_init_only,
        "type_checking_only": affected.type_checking_only,
    }


def finding_dict(finding: Finding) -> dict[str, object]:
    return {
        "code": finding.code.value,
        "severity": finding.severity,
        "subject": finding.subject.value,
        "evidence": [[key, value] for key, value in finding.evidence],
    }


def graph_dict(graph: ReportGraph) -> dict[str, object]:
    return {
        "nodes": [
            {
                "path": node.path.value,
                "modules": list(node.modules),
                "role": node.role.value,
                "is_init": node.is_init,
                "status": node.status,
                "dynamic_sites": list(node.flags.dynamic_sites),
            }
            for node in graph.nodes
        ],
        "edges": [
            [
                e.src,
                e.dst,
                e.kind.value,
                e.basis.label,
                [r.value for r in e.reasons],
                list(e.lines),
                e.line_count,
            ]
            for e in graph.edges
        ],
        "truncated": graph.truncated,
    }


@dataclass(frozen=True, slots=True)
class Report:
    schema_version: str
    status: Literal["complete", "incomplete"]
    tool: Tool
    pull_request: PullRequestRefs
    stats: Stats
    changed: tuple[ChangedFile, ...]
    affected: tuple[Affected, ...]  # source modules, by (hops, path)
    tests: TestMapping
    findings: tuple[Finding, ...]  # by (code, subject, evidence)
    diagnostics: tuple[Diagnostic, ...]
    risk: Risk | None  # None only when nothing could be compared (no merge-base)
    limitations: tuple[str, ...]
    changed_dependencies: tuple[ChangedDependency, ...] = ()  # by path
    graph: ReportGraph = EMPTY_GRAPH
    config: ReportConfig = DEFAULT_REPORT_CONFIG

    def to_dict(self) -> dict[str, object]:
        refs, stats = self.pull_request, self.stats
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "tool": {
                "name": self.tool.name,
                "version": self.tool.version,
                "python": self.tool.python,
                "git": self.tool.git,
            },
            "pull_request": {
                "base": refs.base,
                "head": refs.head,
                "merge_base": refs.merge_base,
                "behind_base": refs.behind_base,
            },
            "stats": {
                "python_files": stats.python_files,
                "parsed": stats.parsed,
                "not_analysed": stats.not_analysed,
                "diagnostics_by_code": dict(stats.diagnostics_by_code),
                "changed_python": stats.changed_python,
                "changed_other": stats.changed_other,
                "python_source_changed": stats.python_source_changed,
                "modules": stats.modules,
                "edges_by_basis": dict(stats.edges_by_basis),
                "unresolved_imports": stats.unresolved_imports,
                "cycles": stats.cycles,
                "edges": stats.edges,
                "direct": stats.direct,
                "transitive": stats.transitive,
                "package_init_only": stats.package_init_only,
                "related_tests": stats.related_tests,
                "no_importing_test": stats.no_importing_test,
                "no_related_test": stats.no_related_test,
            },
            "config": {
                "source": self.config.source,
                "changed_in_pr": self.config.changed_in_pr,
                "changed_keys": sorted(self.config.changed_keys)[:MAX_CHANGED_KEYS],
                "roots": list(self.config.roots),
                "projects": sorted(self.config.projects),
            },
            "changed": [changed_file_dict(c) for c in sorted(self.changed, key=lambda c: c.path)],
            "affected": [affected_dict(a) for a in sorted(self.affected, key=lambda a: a.sort_key)],
            "changed_dependencies": [
                {"path": d.path.value, "depends_on": [p.value for p in d.depends_on]}
                for d in sorted(self.changed_dependencies, key=lambda d: d.path)
            ],
            "graph": graph_dict(self.graph),
            **tests_dicts(self.tests),
            "findings": [finding_dict(f) for f in sorted(self.findings, key=lambda f: f.sort_key)],
            "diagnostics": [
                diagnostic_dict(d) for d in sorted(self.diagnostics, key=Diagnostic.sort_key)
            ],
            "risk": risk_dict(self.risk),
            "limitations": sorted(self.limitations),
        }

    def to_json(self) -> str:
        """Sorted keys and lists, two-space indent, one final newline; no clock, no paths."""
        text = json.dumps(
            self.to_dict(), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
        )
        return text + "\n"
