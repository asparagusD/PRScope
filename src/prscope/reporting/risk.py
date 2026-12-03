"""Sentences for potential change impact (RISK_MODEL §1-§4, A15, honest-impact 6-7).

The report carries each factor's template id and integer details; these fixed templates
are the only place the words live. Every factor gets a sentence, 0 points included, so a
reviewer sees what did not contribute. Nothing here says or implies a chance of a defect,
and "related" or "imports" is the strongest word used for tests. Paths are returned as
given; each output escapes them (A14).
"""

from __future__ import annotations

from prscope.model.risk import FactorId, Floor, FloorId, Risk, RiskFactor

NO_SOURCE_CHANGE = "No Python source module changed; no impact was scored."


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def reason_sentence(factor: RiskFactor) -> str:
    """One sentence for one factor, from its template id and details."""
    d = {key: int(value) for key, value in factor.detail if value.isdigit()}
    if factor.id is FactorId.DIRECT_REACH:
        conditional = d.get("conditional", 0)
        extra = f" ({conditional} of them conditionally)" if conditional else ""
        verb = "imports" if factor.raw == 1 else "import"
        return f"{_n(factor.raw, 'module', 'modules')} {verb} a changed module directly{extra}."
    if factor.id is FactorId.TRANSITIVE_REACH:
        through = d.get("through_package_init", 0)
        extra = f" ({through} of them only through package initialisation)" if through else ""
        return (
            f"{factor.raw} of {_n(d['population'], 'source module', 'source modules')} import "
            f"a changed module directly or through other modules{extra}."
        )
    if factor.id is FactorId.HUB_POSITION:
        if not factor.subjects:
            return "No changed source module to rank."
        return (
            f"{factor.subjects[0]} is imported by {_n(d['fan_in'], 'module', 'modules')}; "
            f"{factor.raw} of the {d['others']} other source modules are imported by fewer."
        )
    if factor.id is FactorId.CHANGE_BREADTH:
        return f"{_n(factor.raw, 'Python source module', 'Python source modules')} changed."
    if factor.id is FactorId.TEST_GAP:
        if factor.raw == 0:
            return "Every changed source module has a test file that imports it."
        if factor.raw == 1:
            return "1 changed source module has no test file that imports it."
        return f"{factor.raw} changed source modules have no test file that imports them."
    if not factor.subjects:
        return "No structural flags."
    return "Flags: " + ", ".join(s.replace("_", "-") for s in factor.subjects) + "."


def risk_sentences(risk: Risk) -> list[str]:
    """One sentence per factor in order, or the single no-source statement."""
    if risk.note == "no-python-source-change":
        return [NO_SOURCE_CHANGE]
    return [reason_sentence(factor) for factor in risk.factors]


def _floor_sentence(floor: Floor) -> str:
    at_least = f"at least {floor.minimum} ({floor.minimum_level})"
    if floor.id is FloorId.ANALYSIS_TRUNCATED:
        return f"Analysis truncated; the score is a lower bound, raised to {at_least}."
    return f"An import no longer resolves; the score is raised to {at_least}."


def floor_sentences(risk: Risk) -> list[str]:
    """A sentence for each floor that applied, by id."""
    return [_floor_sentence(floor) for floor in risk.floors if floor.applied]
