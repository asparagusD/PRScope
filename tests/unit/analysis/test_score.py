"""The score (RISK_MODEL §2, §4, §9; ADR-0009, ADR-0016): normalisation as exact
fractions, integer points, floors and bands, from hand-built raw values."""

from __future__ import annotations

import itertools

import pytest

from prscope.analysis.risk import band, score
from prscope.model.policy import DEFAULT_RISK, FLAG_NAMES, RiskPolicy
from prscope.model.risk import FactorId, FloorId, RawFactor, RawFactors


def _raw(
    *,
    direct: int = 0,
    conditional: int = 0,
    affected: int = 0,
    population: int = 6,
    below: int = 0,
    fan_in: int = 0,
    changed: int = 1,
    untested: int = 0,
    flags: tuple[str, ...] = (),
    floors: tuple[FloorId, ...] = (),
    policy: RiskPolicy = DEFAULT_RISK,
) -> RawFactors:
    points = {flag: policy.points_for(flag) for flag in flags}
    others = max(1, population - 1)
    factors = (
        RawFactor(FactorId.DIRECT_REACH, direct, tuple(sorted({
            "direct": direct, "conditional": conditional, "package_init_only": 0,
            "type_checking_only": 0}.items())), ()),
        RawFactor(FactorId.TRANSITIVE_REACH, affected, tuple(sorted({
            "affected": affected, "population": population,
            "denominator": max(population, policy.reach_min_denominator),
            "through_package_init": 0, "package_init_only": 0,
            "type_checking_only": 0}.items())), ()),
        RawFactor(FactorId.HUB_POSITION, below, tuple(sorted({
            "below": below, "fan_in": fan_in, "others": others,
            "population": population}.items())), ("src/hub.py",) if changed else ()),
        RawFactor(FactorId.CHANGE_BREADTH, changed, (("changed", changed), ("deleted", 0),
                  ("renamed", 0)), ()),
        RawFactor(FactorId.TEST_GAP, untested, (("live", changed), ("untested", untested)), ()),
        RawFactor(FactorId.STRUCTURAL_FLAGS, sum(points.values()),
                  tuple(sorted(points.items())), flags),
    )  # fmt: skip
    return RawFactors(factors, source_changed=changed > 0, floor_conditions=floors)


def _points(raw: RawFactors, policy: RiskPolicy = DEFAULT_RISK) -> list[int]:
    return [f.points for f in score(raw, policy).factors]


INLR = FloorId.IMPORT_NO_LONGER_RESOLVES


@pytest.mark.parametrize(
    ("name", "raw", "points", "total", "level"),
    [
        ("R0", _raw(direct=3, affected=4, below=5, fan_in=3), [8, 8, 15, 2, 0, 0], 33, "medium"),
        ("R1", _raw(population=2_000, untested=1), [0, 0, 0, 2, 5, 0], 7, "low"),
        ("R2", _raw(direct=9, affected=11, population=12, below=11, fan_in=9),
         [16, 20, 15, 2, 0, 0], 53, "medium"),
        ("R4", _raw(direct=1, affected=1, population=60, below=40, fan_in=1,
                    flags=("import_no_longer_resolves",), floors=(INLR,)),
         [4, 1, 10, 2, 0, 8], 30, "medium"),
        ("R5", _raw(population=300, changed=20, untested=5), [0, 0, 0, 10, 15, 0], 25, "low"),
        ("R7", _raw(population=501, flags=("init_changed_with_dependents", "packaging_changed")),
         [0, 0, 0, 2, 0, 9], 11, "low"),
        ("R8", _raw(affected=400, population=420, untested=1, flags=("init_changed_active",)),
         [0, 20, 0, 2, 5, 8], 35, "medium"),
        ("R8b", _raw(affected=400, population=420, flags=("init_changed_active",)),
         [0, 20, 0, 2, 0, 8], 30, "medium"),
        ("DATA_MODEL §11", _raw(direct=3, affected=4, below=5, fan_in=3, changed=2,
                                flags=("import_no_longer_resolves",), floors=(INLR,)),
         [8, 8, 15, 4, 0, 8], 43, "medium"),
    ],
)  # fmt: skip
def test_worked_examples_to_the_point(
    name: str, raw: RawFactors, points: list[int], total: int, level: str
) -> None:
    risk = score(raw)
    assert [f.points for f in risk.factors] == points, name
    assert (risk.score, risk.level) == (total, level), name
    assert risk.pre_floor == sum(points)


def test_r4_records_the_floor_that_fired() -> None:
    raw = _raw(direct=1, affected=1, population=60, below=40, fan_in=1,
               flags=("import_no_longer_resolves",), floors=(INLR,))  # fmt: skip
    risk = score(raw)
    assert (risk.pre_floor, risk.score) == (25, 30)
    assert [(f.id, f.applied, f.minimum) for f in risk.floors] == [
        (FloorId.ANALYSIS_TRUNCATED, False, 30),
        (FloorId.IMPORT_NO_LONGER_RESOLVES, True, 30),
    ]
    assert risk.lower_bound is False


def test_a_truncated_analysis_is_a_lower_bound_of_at_least_medium() -> None:
    risk = score(_raw(floors=(FloorId.ANALYSIS_TRUNCATED,)))
    assert (risk.pre_floor, risk.score, risk.level, risk.lower_bound) == (2, 30, "medium", True)


def test_a_floor_never_lowers_a_higher_score() -> None:
    raw = _raw(direct=32, affected=40, population=40, below=39, fan_in=9, floors=(INLR,))
    risk = score(raw)
    assert risk.score == risk.pre_floor == 25 + 20 + 15 + 2


def test_no_python_source_change_scores_zero_with_one_statement() -> None:
    risk = score(_raw(changed=0, floors=(FloorId.ANALYSIS_TRUNCATED,)))
    assert (risk.score, risk.level, risk.note) == (0, "low", "no-python-source-change")
    assert [f.points for f in risk.factors] == [0] * 6  # every factor kept, at 0
    assert not any(f.applied for f in risk.floors)


def test_normalised_and_saturation_are_shown() -> None:
    risk = score(_raw(direct=3, affected=4, below=5, fan_in=3))
    rows = [(f.id.value, f.raw, f.normalised, f.weight, f.saturation) for f in risk.factors]
    assert rows == [
        ("direct_reach", 3, 333, 25, 32),
        ("transitive_reach", 4, 400, 20, 10),  # 25 % of D = 40
        ("hub_position", 5, 1000, 15, 5),
        ("change_breadth", 1, 200, 10, 16),
        ("test_gap", 0, 0, 15, 3),
        ("structural_flags", 0, 0, 15, 15),
    ]
    assert all(f.reason == f.id.value.replace("_", "-") for f in risk.factors)


def test_the_parts_always_sum_to_the_total() -> None:
    # Each factor's points are rounded once (floor division of the exact fraction), so the
    # sum is the pre-floor score by construction; checked over a grid of inputs.
    grid = itertools.product((0, 1, 2, 7, 31, 32, 99), (0, 1, 13, 400), (1, 5, 17), (0, 1, 3, 9))
    for direct, affected, changed, untested in grid:
        raw = _raw(direct=direct, affected=affected, population=413, below=direct,
                   fan_in=1, changed=changed, untested=untested,
                   flags=("packaging_changed", "dynamic_import_in_change"))  # fmt: skip
        risk = score(raw)
        assert risk.pre_floor == sum(f.points for f in risk.factors)
        assert all(0 <= f.points <= f.weight for f in risk.factors)
        assert 0 <= risk.score <= 100


@pytest.mark.parametrize(
    ("value", "level"), [(0, "low"), (29, "low"), (30, "medium"), (59, "medium"), (60, "high"),
                         (100, "high")]
)  # fmt: skip
def test_band_edges(value: int, level: str) -> None:
    assert band(value, DEFAULT_RISK) == level


def _weights(direct: int, gap: int) -> RiskPolicy:
    return RiskPolicy(weights=(("direct_reach", direct), ("transitive_reach", 0),
                               ("hub_position", 0), ("change_breadth", 0),
                               ("test_gap", gap), ("structural_flags", 0)))  # fmt: skip


@pytest.mark.parametrize(
    ("direct", "gap", "total", "level"),
    [(29, 71, 29, "low"), (30, 70, 30, "medium"), (59, 41, 59, "medium"), (60, 40, 60, "high")],
)
def test_custom_weights_at_the_band_edges(direct: int, gap: int, total: int, level: str) -> None:
    policy = _weights(direct, gap)
    risk = score(_raw(direct=32, affected=1, population=40, policy=policy), policy)
    assert (risk.score, risk.level) == (total, level)
    assert [f.weight for f in risk.factors] == [direct, 0, 0, 0, gap, 0]


def _flag_sets() -> dict[str, tuple[str, ...]]:
    """One flag set below, exactly at and above the flag saturation (SPEC §11, C13.4)."""
    found: dict[str, tuple[str, ...]] = {}
    for size in range(len(FLAG_NAMES) + 1):
        for flags in itertools.combinations(FLAG_NAMES, size):
            total = sum(DEFAULT_RISK.points_for(flag) for flag in flags)
            kind = (
                "zero"
                if total == 0
                else "below"
                if total < DEFAULT_RISK.flag_saturation
                else "at"
                if total == DEFAULT_RISK.flag_saturation
                else "above"
            )
            found.setdefault(kind, flags)
    return found


@pytest.mark.parametrize("kind", ["zero", "below", "at", "above"])
def test_structural_flags_at_zero_below_at_and_above_the_cap(kind: str) -> None:
    flags = _flag_sets()[kind]
    factor = score(_raw(flags=flags)).factors[-1]
    assert factor.id is FactorId.STRUCTURAL_FLAGS
    if kind == "zero":
        assert factor.points == 0
    elif kind == "below":
        assert 0 < factor.points < factor.weight
    else:
        assert factor.points == factor.weight


@pytest.mark.parametrize(
    ("affected", "kind"), [(0, "zero"), (5, "below"), (10, "at"), (30, "above")]
)
def test_transitive_reach_at_zero_below_at_and_above_its_saturation(
    affected: int, kind: str
) -> None:
    """Population 40: saturation is 25% of 40, 10 modules (RISK_MODEL §3.2). Hub position
    cannot go above its cap: its raw value is at most the number of other modules."""
    assert DEFAULT_RISK.reach_saturation_percent * 40 // 100 == 10
    factor = score(_raw(affected=affected, population=40)).factors[1]
    assert factor.id is FactorId.TRANSITIVE_REACH
    expected = {"zero": 0, "at": factor.weight, "above": factor.weight}
    if kind == "below":
        assert 0 < factor.points < factor.weight
    else:
        assert factor.points == expected[kind]
