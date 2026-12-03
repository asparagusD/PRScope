"""The report, reduced to what the pipeline computes so far (C3.5, C4.5).

The full contract (DATA_MODEL.md §8, ADR-0011) replaces this in C8.1: its field table,
validator and schema 1.0. Until then the report carries the git stages only: the commits,
the merge-base, the changed files with kind and role, the stats so far and the
diagnostics. ``status`` stays ``incomplete``, the finding lists are empty, and the score is
0 with the reason ``not-yet-computed`` and no level.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from prscope.model.changes import ChangedFile
from prscope.model.diagnostics import Diagnostic

# Not "1.0": this skeleton does not meet the 1.0 contract, so it must not claim it.
# 0.2 adds the merge-base, changed files, stats and diagnostics (C3.5).
# 0.3 adds parsed, not_analysed and diagnostics_by_code to the stats (C4.5), named as in
# DATA_MODEL §8.
# 0.4 adds the head graph's modules, edges_by_basis, unresolved_imports and cycles (C5.5).
SKELETON_SCHEMA_VERSION = "0.4"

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


@dataclass(frozen=True, slots=True)
class Risk:
    score: int
    level: Literal["low", "medium", "high"] | None
    reason: Literal["not-yet-computed"] | None


NOT_YET_COMPUTED = Risk(score=0, level=None, reason="not-yet-computed")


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


@dataclass(frozen=True, slots=True)
class Report:
    schema_version: str
    status: Literal["complete", "incomplete"]
    tool: Tool
    pull_request: PullRequestRefs
    stats: Stats
    changed: tuple[ChangedFile, ...]
    affected: tuple[str, ...]
    tests: tuple[str, ...]
    findings: tuple[str, ...]
    diagnostics: tuple[Diagnostic, ...]
    risk: Risk
    limitations: tuple[str, ...]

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
            },
            "changed": [changed_file_dict(c) for c in sorted(self.changed, key=lambda c: c.path)],
            "affected": sorted(self.affected),
            "tests": sorted(self.tests),
            "findings": sorted(self.findings),
            "diagnostics": [
                diagnostic_dict(d) for d in sorted(self.diagnostics, key=Diagnostic.sort_key)
            ],
            "risk": {
                "score": self.risk.score,
                "level": self.risk.level,
                "reason": self.risk.reason,
            },
            "limitations": sorted(self.limitations),
        }

    def to_json(self) -> str:
        """Sorted keys and lists, two-space indent, one final newline; no clock, no paths."""
        text = json.dumps(
            self.to_dict(), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
        )
        return text + "\n"
