"""The report, reduced to what the C2.4 walking skeleton carries.

The full contract (DATA_MODEL.md §8, ADR-0011) replaces this in C8.1: its field table,
validator and schema 1.0. Until then the report says plainly that nothing was analysed:
``status`` is ``incomplete``, every finding list is empty, and the score is 0 with the
reason ``not-yet-computed`` and no level.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

# Not "1.0": this skeleton does not meet the 1.0 contract, so it must not claim it.
SKELETON_SCHEMA_VERSION = "0.1"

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


@dataclass(frozen=True, slots=True)
class PullRequestRefs:
    base: str
    head: str


@dataclass(frozen=True, slots=True)
class Risk:
    score: int
    level: Literal["low", "medium", "high"] | None
    reason: Literal["not-yet-computed"] | None


NOT_YET_COMPUTED = Risk(score=0, level=None, reason="not-yet-computed")


@dataclass(frozen=True, slots=True)
class Report:
    schema_version: str
    status: Literal["complete", "incomplete"]
    tool: Tool
    pull_request: PullRequestRefs
    changed: tuple[str, ...]
    affected: tuple[str, ...]
    tests: tuple[str, ...]
    findings: tuple[str, ...]
    diagnostics: tuple[str, ...]
    risk: Risk
    limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "tool": {
                "name": self.tool.name,
                "version": self.tool.version,
                "python": self.tool.python,
            },
            "pull_request": {"base": self.pull_request.base, "head": self.pull_request.head},
            "changed": sorted(self.changed),
            "affected": sorted(self.affected),
            "tests": sorted(self.tests),
            "findings": sorted(self.findings),
            "diagnostics": sorted(self.diagnostics),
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
