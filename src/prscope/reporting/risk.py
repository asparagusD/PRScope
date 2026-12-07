"""Sentences for potential change impact (RISK_MODEL §1-§4, A15, honest-impact 6-7).

The report carries each factor's template id and integer details; these fixed templates
are the only place the words live. Every factor gets a sentence, 0 points included, so a
reviewer sees what did not contribute. Nothing here says or implies a chance of a defect,
and "related" or "imports" is the strongest word used for tests. Paths are returned as
given; each output escapes them (A14).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from typing import Protocol

from prscope.model.policy import FLAG_NAMES
from prscope.model.risk import FactorId, FloorId


class FactorLike(Protocol):
    """A factor row: the model's RiskFactor or the report view's FactorView."""

    @property
    def id(self) -> FactorId: ...
    @property
    def raw(self) -> int: ...
    @property
    def detail(self) -> tuple[tuple[str, str], ...]: ...
    @property
    def subjects(self) -> tuple[str, ...]: ...


class FloorLike(Protocol):
    @property
    def id(self) -> FloorId: ...
    @property
    def applied(self) -> bool: ...
    @property
    def minimum(self) -> int: ...
    @property
    def minimum_level(self) -> str: ...


class RiskLike(Protocol):
    @property
    def note(self) -> str | None: ...
    @property
    def factors(self) -> Sequence[FactorLike]: ...
    @property
    def floors(self) -> Sequence[FloorLike]: ...


NO_SOURCE_CHANGE = "No Python source module changed; no impact was scored."

# RISK_MODEL §1, quoted verbatim in every report (a unit test compares the two).
SCORE_STATEMENT = (
    "Potential change impact summarises, from 0 to 100, how far this change reaches "
    "through the repository's import graph: how many modules import the changed code, how "
    "central the changed modules are, how many changed, whether a test imports them, and "
    "structural signals such as an import that no longer resolves. It is not the chance "
    "that the change contains a defect, it is not a judgement of code quality, and it is "
    "not advice to merge or not to merge. Its weights are uncalibrated: no defect data was "
    "used to choose them."
)

FACTOR_TITLES = {
    FactorId.DIRECT_REACH: "Direct reach",
    FactorId.TRANSITIVE_REACH: "Transitive reach",
    FactorId.HUB_POSITION: "Hub position",
    FactorId.CHANGE_BREADTH: "Change breadth",
    FactorId.TEST_GAP: "Test gap",
    FactorId.STRUCTURAL_FLAGS: "Structural flags",
}


def _plain(text: str) -> str:
    return text


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def reason_sentence(factor: FactorLike, name: Callable[[str], str] = _plain) -> str:
    """One sentence for one factor, from its template id and details; ``name`` escapes
    the repository paths it mentions for the output at hand (A14)."""
    # A detail that is missing or not a number reads as 0: even an unvalidated report
    # cannot make this raise (C13.3a).
    d: defaultdict[str, int] = defaultdict(int)
    d.update((k, int(v)) for k, v in factor.detail if v.isascii() and v.isdigit())
    if factor.id is FactorId.DIRECT_REACH:
        conditional = d.get("conditional", 0)
        extra = f" ({conditional} of them conditionally)" if conditional else ""
        verb = "imports" if factor.raw == 1 else "import"
        return f"{_n(factor.raw, 'module', 'modules')} {verb} a changed module directly{extra}."
    if factor.id is FactorId.TRANSITIVE_REACH:
        through = d.get("through_package_init", 0)
        extra = f" ({through} of them only through package initialisation)" if through else ""
        verb = "imports" if factor.raw == 1 else "import"
        return (
            f"{factor.raw} of {_n(d['population'], 'source module', 'source modules')} {verb} "
            f"a changed module directly or through other modules{extra}."
        )
    if factor.id is FactorId.HUB_POSITION:
        if not factor.subjects:
            return "No changed source module to rank."
        return (
            f"{name(factor.subjects[0])} is imported by {_n(d['fan_in'], 'module', 'modules')}; "
            f"{factor.raw} of the {d['others']} other source modules are imported by fewer"
            + (
                f" or changed with it ({d['also_changed']} of them counted as changed)."
                if d.get("also_changed", 0)
                else "."
            )
        )
    if factor.id is FactorId.CHANGE_BREADTH:
        return f"{_n(factor.raw, 'Python source module', 'Python source modules')} changed."
    if factor.id is FactorId.TEST_GAP:
        if d.get("live", 0) == 0:
            return "No changed source module is left at head for a test to import."
        if factor.raw == 0:
            return "Every changed source module has a test file that imports it."
        if factor.raw == 1:
            return "1 changed source module has no test file that imports it."
        return f"{factor.raw} changed source modules have no test file that imports them."
    if not factor.subjects:
        return "No structural flags."
    # Only our own flag names are printed, whatever the report holds (C13.3a).
    flags = [s.replace("_", "-") for s in factor.subjects if s in FLAG_NAMES]
    return "Flags: " + (", ".join(flags) or "?") + "."


def risk_sentences(risk: RiskLike, name: Callable[[str], str] = _plain) -> list[str]:
    """One sentence per factor in order, or the single no-source statement."""
    if risk.note == "no-python-source-change":
        return [NO_SOURCE_CHANGE]
    return [reason_sentence(factor, name) for factor in risk.factors]


def _floor_sentence(floor: FloorLike) -> str:
    at_least = f"at least {floor.minimum} ({floor.minimum_level})"
    if floor.id is FloorId.ANALYSIS_TRUNCATED:
        return f"Analysis truncated: the score is a lower bound, and {at_least}."
    return f"An import no longer resolves, so the score is {at_least}."


def floor_sentences(risk: RiskLike) -> list[str]:
    """A sentence for each floor that applied, by id."""
    return [_floor_sentence(floor) for floor in risk.floors if floor.applied]
