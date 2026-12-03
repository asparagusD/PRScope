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
from typing import Literal

from prscope.model.changes import ChangedFile
from prscope.model.diagnostics import Diagnostic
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


class FloorId(StrEnum):
    """RISK_MODEL §4, in id order (the report's order for floors)."""

    ANALYSIS_TRUNCATED = "analysis-truncated"
    IMPORT_NO_LONGER_RESOLVES = "import-no-longer-resolves"


@dataclass(frozen=True, slots=True)
class RawFactors:
    factors: tuple[RawFactor, ...]  # exactly one per FactorId, in its order
    source_changed: bool  # RISK_MODEL §2: false means nothing is scored
    floor_conditions: tuple[FloorId, ...] = ()  # the floors whose condition holds, sorted

    def __post_init__(self) -> None:
        if tuple(f.id for f in self.factors) != tuple(FactorId):
            raise ValueError("every factor appears once, in RISK_MODEL §3's order")
        if list(self.floor_conditions) != sorted(set(self.floor_conditions)):
            raise ValueError("floor conditions are sorted and unique")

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
    # The analysis's diagnostics, for the analysis-truncated floor (RISK_MODEL §4). Sorted.
    diagnostics: tuple[Diagnostic, ...] = ()
    # Directories of strong `possibly-internal` matches (ADR-0015, ADR-0026), sorted; each
    # name's list is capped at max_possibly_internal_candidates.
    strong_directories: tuple[str, ...] = ()


Level = Literal["low", "medium", "high"]


@dataclass(frozen=True, slots=True)
class RiskFactor:
    """One factor's row of the score (DATA_MODEL §7): its raw value, the exact fraction
    shown as ‰, its weight, the points it gives, and where it saturates."""

    id: FactorId
    raw: int
    normalised: int  # num * 1000 // den, for display only
    weight: int  # the factor's maximum points
    points: int  # weight * num // den: rounded once, down, from the exact fraction
    saturation: int  # the raw value at which the factor reaches full points
    reason: str  # fixed template id, e.g. "direct-reach"; renderers own the wording
    detail: tuple[tuple[str, str], ...]  # the raw value's inputs, sorted by key
    subjects: tuple[str, ...]  # the hub module, the untested modules, or the flags
    # The exact fraction num/den in [0, 1] (RISK_MODEL §2): points and normalised are
    # computed from it. Not in report.json; `prscope explain-risk` shows it.
    num: int = 0
    den: int = 1

    def __post_init__(self) -> None:
        if not 0 <= self.num <= self.den or self.den < 1:
            raise ValueError("the fraction is num/den with 0 <= num <= den and den >= 1")
        if self.points != self.weight * self.num // self.den:
            raise ValueError("points are weight * num // den, rounded once")
        if self.normalised != self.num * 1000 // self.den:
            raise ValueError("normalised is num * 1000 // den")


@dataclass(frozen=True, slots=True)
class Floor:
    id: FloorId
    applied: bool  # the condition holds and a source module changed
    minimum: int
    minimum_level: Level


@dataclass(frozen=True, slots=True)
class Risk:
    """Potential change impact (RISK_MODEL §2). Never a chance of a defect (A15)."""

    score: int  # 0..100
    level: Level
    pre_floor: int  # the sum of the factors' points
    factors: tuple[RiskFactor, ...]  # all six, in RISK_MODEL §3's order, 0 points included
    floors: tuple[Floor, ...]  # both, by id
    lower_bound: bool  # analysis-truncated applied: the score may be higher
    note: Literal["no-python-source-change"] | None  # RISK_MODEL §2: nothing scored

    def __post_init__(self) -> None:
        if tuple(f.id for f in self.factors) != tuple(FactorId):
            raise ValueError("every factor appears once, in RISK_MODEL §3's order")
        if self.pre_floor != sum(f.points for f in self.factors):
            raise ValueError("the pre-floor score is exactly the sum of the points (P5)")
        minimums = [f.minimum for f in self.floors if f.applied]
        if self.score != min(100, max(0, self.pre_floor, *minimums)):
            raise ValueError("the score is the pre-floor sum, raised by applied floors, clamped")
