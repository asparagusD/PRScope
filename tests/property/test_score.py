"""RISK_MODEL §7 P1 and P3-P7 on the score, over random raw factors and random valid
policies (gate G5, TEST_STRATEGY §5). Runs under the loaded Hypothesis profile:
500 derandomised examples per property under `prscope-ci`.

P2 (determinism) is end to end in tests/integration/test_gate_g5.py: report.json is
byte-identical across runs and hash seeds.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from prscope.analysis.risk import score
from prscope.model.policy import FACTOR_NAMES, FLAG_NAMES, RiskPolicy
from prscope.model.risk import FactorId, FloorId, RawFactor, RawFactors, Risk


@st.composite
def policies(draw: st.DrawFn) -> RiskPolicy:
    cuts = sorted(draw(st.lists(st.integers(0, 100), min_size=5, max_size=5)))
    bounds = [0, *cuts, 100]
    weights = tuple(zip(FACTOR_NAMES, (b - a for a, b in pairwise(bounds)), strict=True))
    return RiskPolicy(
        weights=weights,
        direct_saturation=draw(st.integers(1, 64)),
        reach_min_denominator=draw(st.integers(1, 80)),
        reach_saturation_percent=draw(st.integers(1, 100)),
        breadth_saturation=draw(st.integers(1, 32)),
        test_gap_saturation=draw(st.integers(1, 8)),
        flag_points=tuple((name, draw(st.integers(0, 12))) for name in FLAG_NAMES),
    )


@dataclass(frozen=True)
class Inputs:
    """The counts one RawFactors is built from (RISK_MODEL §2's inputs)."""

    direct: int
    affected: int
    population: int
    below: int
    changed: int
    untested: int
    flags: frozenset[str]
    floors: frozenset[FloorId]

    def raw(self, policy: RiskPolicy) -> RawFactors:
        flag_points = {flag: policy.points_for(flag) for flag in sorted(self.flags)}
        others = max(1, self.population - 1)
        factors = (
            RawFactor(FactorId.DIRECT_REACH, self.direct, (("direct", self.direct),), ()),
            RawFactor(FactorId.TRANSITIVE_REACH, self.affected, (
                ("affected", self.affected),
                ("denominator", max(self.population, policy.reach_min_denominator)),
                ("population", self.population)), ()),
            RawFactor(FactorId.HUB_POSITION, min(self.below, others),
                      (("others", others),), ()),
            RawFactor(FactorId.CHANGE_BREADTH, self.changed, (("changed", self.changed),), ()),
            RawFactor(FactorId.TEST_GAP, self.untested, (("untested", self.untested),), ()),
            RawFactor(FactorId.STRUCTURAL_FLAGS, sum(flag_points.values()),
                      tuple(flag_points.items()), tuple(flag_points)),
        )  # fmt: skip
        return RawFactors(factors, self.changed > 0, tuple(sorted(self.floors)))


@st.composite
def inputs(draw: st.DrawFn) -> Inputs:
    population = draw(st.integers(1, 5_000))
    changed = draw(st.integers(0, 40))
    return Inputs(
        direct=draw(st.integers(0, 100)),
        affected=draw(st.integers(0, population)),
        population=population,
        below=draw(st.integers(0, population)),
        changed=changed,
        untested=draw(st.integers(0, changed)),
        flags=frozenset(draw(st.sets(st.sampled_from(FLAG_NAMES)))),
        floors=frozenset(draw(st.sets(st.sampled_from(tuple(FloorId))))),
    )


def _risk(found: Inputs, policy: RiskPolicy) -> Risk:
    return score(found.raw(policy), policy)


@given(inputs(), policies())
def test_p1_p5_bounded_and_attributable(found: Inputs, policy: RiskPolicy) -> None:
    risk = _risk(found, policy)
    assert [f.id for f in risk.factors] == list(FactorId)
    assert all(0 <= f.points <= f.weight for f in risk.factors)
    assert risk.pre_floor == sum(f.points for f in risk.factors)
    applied = [f.minimum for f in risk.floors if f.applied]
    assert risk.score == min(100, max(0, risk.pre_floor, *applied))
    assert 0 <= risk.score <= 100


GROW = ("direct", "affected", "below", "changed", "untested")


@given(inputs(), policies(), st.sampled_from(GROW), st.integers(1, 200))
def test_p3_growing_an_input_never_lowers_the_score(
    found: Inputs, policy: RiskPolicy, field: str, step: int
) -> None:
    grown = replace(found, **{field: getattr(found, field) + step})
    if field == "affected":
        grown = replace(grown, affected=min(grown.affected, found.population))
    if field == "untested":
        grown = replace(grown, changed=max(found.changed, grown.untested))
    assert _risk(grown, policy).score >= _risk(found, policy).score


@given(inputs(), policies(), st.sampled_from(FLAG_NAMES))
def test_p3_adding_a_flag_never_lowers_the_score(
    found: Inputs, policy: RiskPolicy, flag: str
) -> None:
    flagged = replace(found, flags=found.flags | {flag})
    assert _risk(flagged, policy).score >= _risk(found, policy).score


@given(inputs(), policies())
def test_p4_a_confirmed_test_for_an_untested_module_never_raises_the_score(
    found: Inputs, policy: RiskPolicy
) -> None:
    tested = replace(found, untested=max(0, found.untested - 1))
    assert _risk(tested, policy).score <= _risk(found, policy).score


@given(inputs(), policies(), st.integers(1, 1_000))
def test_p6_beyond_saturation_a_factor_gives_the_same_points(
    found: Inputs, policy: RiskPolicy, extra: int
) -> None:
    risk = _risk(found, policy)
    saturated = {f.id: f.saturation for f in risk.factors}
    at = replace(found, direct=saturated[FactorId.DIRECT_REACH],
                 changed=max(saturated[FactorId.CHANGE_BREADTH], found.untested),
                 untested=saturated[FactorId.TEST_GAP])  # fmt: skip
    at = replace(at, changed=max(at.changed, at.untested))
    beyond = replace(at, direct=at.direct + extra, changed=at.changed + extra,
                     untested=at.untested + extra)  # fmt: skip
    beyond = replace(beyond, changed=max(beyond.changed, beyond.untested))
    kept = (FactorId.DIRECT_REACH, FactorId.CHANGE_BREADTH, FactorId.TEST_GAP)
    for factor in kept:
        before = _risk(at, policy).factors[list(FactorId).index(factor)]
        after = _risk(beyond, policy).factors[list(FactorId).index(factor)]
        assert after.points == before.points == before.weight, factor


@given(inputs(), policies())
def test_p7_no_source_change_gives_zero(found: Inputs, policy: RiskPolicy) -> None:
    risk = _risk(replace(found, changed=0, untested=0), policy)
    assert [f.points for f in risk.factors] == [0] * 6
    assert (risk.score, risk.level, risk.note) == (0, "low", "no-python-source-change")
    assert not any(f.applied for f in risk.floors)
