"""Potential change impact: the raw factor values and their inputs (RISK_MODEL §2-§3,
DATA_MODEL §7, ADR-0009, ADR-0016).

The code calls it risk; every output calls it potential change impact (A15). A raw value is
an integer count with the integer inputs it was computed from, so a report can say
"4 of 6 source modules" and a reviewer can recompute it. Normalisation, weights, points,
floors and the level are C7.4's.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from prscope.model.changes import ChangedFile
from prscope.model.impact import BlastRadius, Finding, TestMapping
from prscope.model.paths import RepoPath
from prscope.model.policy import FACTOR_NAMES, FLAG_NAMES


class FactorId(StrEnum):
    """The six factors in RISK_MODEL §3's fixed order (the report keeps this order)."""

    DIRECT_REACH = "direct_reach"
    TRANSITIVE_REACH = "transitive_reach"
    HUB_POSITION = "hub_position"
    CHANGE_BREADTH = "change_breadth"
    TEST_GAP = "test_gap"
    STRUCTURAL_FLAGS = "structural_flags"


class Flag(StrEnum):
    """Structural flags (RISK_MODEL §3.6), named as the policy's `flag_points` keys."""

    IMPORT_NO_LONGER_RESOLVES = "import_no_longer_resolves"
    INIT_CHANGED_WITH_DEPENDENTS = "init_changed_with_dependents"
    INIT_CHANGED_ACTIVE = "init_changed_active"
    PACKAGING_CHANGED = "packaging_changed"
    PARSE_FAILED_IN_CHANGE = "parse_failed_in_change"
    DYNAMIC_IMPORT_IN_CHANGE = "dynamic_import_in_change"


if tuple(FactorId) != FACTOR_NAMES or tuple(Flag) != FLAG_NAMES:  # one vocabulary
    raise RuntimeError("model.risk and model.policy name the factors and flags differently")


@dataclass(frozen=True, slots=True)
class RawFactor:
    id: FactorId
    raw: int  # the factor's main count: direct, A, below, |C|, u, or flag points
    inputs: tuple[tuple[str, int], ...]  # sorted by name: every count raw was computed from
    subjects: tuple[str, ...]  # the hub module, the untested modules, or the flags present

    def __post_init__(self) -> None:
        names = [name for name, _ in self.inputs]
        if names != sorted(set(names)):
            raise ValueError("inputs are sorted by name and unique")
        if self.raw < 0 or any(value < 0 for _, value in self.inputs):
            raise ValueError("counts are never negative")


@dataclass(frozen=True, slots=True)
class RawFactors:
    factors: tuple[RawFactor, ...]  # exactly one per FactorId, in its order
    source_changed: bool  # RISK_MODEL §2: false means nothing is scored

    def __post_init__(self) -> None:
        if tuple(f.id for f in self.factors) != tuple(FactorId):
            raise ValueError("every factor appears once, in RISK_MODEL §3's order")

    def get(self, factor: FactorId) -> RawFactor:
        return self.factors[list(FactorId).index(factor)]


@dataclass(frozen=True, slots=True)
class RiskInputs:
    """The report so far, as the score reads it: changes, blast radius, test mapping and
    findings, plus two facts from the snapshots."""

    files: tuple[ChangedFile, ...]
    radius: BlastRadius
    tests: TestMapping
    findings: tuple[Finding, ...]
    # Source files at the merge-base, deleted and renamed-away ones (the ghosts) included:
    # N and the hub population, so files the PR adds cannot dilute reach (ADR-0009). Sorted.
    population: tuple[RepoPath, ...]
    # Changed `__init__.py` files whose change is active (ADR-0016), by head path or, for a
    # deleted one, its merge-base path. Sorted.
    active_inits: tuple[RepoPath, ...]
