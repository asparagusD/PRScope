"""`prscope explain-risk`: the score as the C7 debug ladder (RISK_MODEL §2-§4, P5).

Configuration, then the raw values with their inputs, the exact fractions and their per
mille, the points (weight x num // den, rounded once), the pre-floor total, each floor
and the band. Every number comes from the record; a reviewer can recompute each step by
hand. Paths and other repository text pass through ``terminal`` (A14).
"""

from __future__ import annotations

from prscope.model.policy import DEFAULT_RISK, RiskPolicy
from prscope.model.risk import FactorId, Risk
from prscope.reporting.risk import (
    NO_SOURCE_CHANGE,
    SCORE_STATEMENT,
    floor_sentences,
    risk_sentences,
)
from prscope.reporting.text import terminal

_SUBJECTS = {
    FactorId.HUB_POSITION: "hub module",
    FactorId.TEST_GAP: "untested",
    FactorId.STRUCTURAL_FLAGS: "flags",
}


def render_text(
    risk: Risk,
    source: str,
    roots: tuple[str, ...],
    refs: tuple[str, str, str],
    policy: RiskPolicy = DEFAULT_RISK,
) -> str:
    """The ladder for one pull request; ``refs`` are (base, head, merge-base)."""
    base, head, merge_base = refs
    lines = [
        f"Potential change impact: {risk.level.upper()} ({risk.score}/100)",
        f"Base {base} head {head} merge-base {merge_base}",
        f"Configuration: {terminal(source)}; roots: {', '.join(terminal(r) for r in roots)}",
        "",
    ]
    if risk.note == "no-python-source-change":
        return "\n".join([*lines, NO_SOURCE_CHANGE, "", SCORE_STATEMENT]) + "\n"
    lines.append("1. Raw values and their inputs")
    for factor in risk.factors:
        inputs = " ".join(f"{key}={value}" for key, value in factor.detail) or "(none)"
        lines.append(f"  {factor.id.value:<18} {factor.raw:>6}   {inputs}")
        label = _SUBJECTS.get(factor.id)
        if label is not None and factor.subjects:
            names = ", ".join(terminal(s) for s in factor.subjects)
            lines.append(f"  {'':<18} {label}: {names}")
    lines += ["", "2. Normalised (num/den, and per 1000) and 3. points (weight x num // den)"]
    fractions = [f"{factor.num}/{factor.den}" for factor in risk.factors]
    width = max(len(fraction) for fraction in fractions)
    for factor, fraction in zip(risk.factors, fractions, strict=True):
        points = f"{factor.weight} x {factor.num} // {factor.den} = {factor.points}"
        per_mille = f"{factor.normalised}/1000"
        lines.append(f"  {factor.id.value:<18} {fraction:>{width}} {per_mille:>9}   {points}")
    parts = " + ".join(str(f.points) for f in risk.factors)
    lines += ["", f"Pre-floor total: {parts} = {risk.pre_floor}", "", "4. Floors"]
    for floor in risk.floors:
        state = "applied" if floor.applied else "not applied"
        lines.append(
            f"  {floor.id.value}: {state} (minimum {floor.minimum}, {floor.minimum_level})"
        )
    lines += [
        "",
        "5. Band",
        f"  {risk.score} -> {risk.level} (low below {policy.medium_at}, medium from "
        f"{policy.medium_at}, high from {policy.high_at})",
        "",
        *risk_sentences(risk, terminal),
        *floor_sentences(risk),
        "",
        SCORE_STATEMENT,
    ]
    return "\n".join(line.rstrip() for line in lines) + "\n"
