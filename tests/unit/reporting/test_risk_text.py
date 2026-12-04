"""Reason sentences for potential change impact (RISK_MODEL §1-§4, A15, honest-impact 6-7):
fixed templates, one per factor, kept at 0 points; renderers own the words."""

from __future__ import annotations

import re
from pathlib import Path

from prscope.analysis.risk import score
from prscope.model.risk import FactorId, FloorId, RawFactor, RawFactors
from prscope.reporting.escape import code
from prscope.reporting.risk import (
    SCORE_STATEMENT,
    floor_sentences,
    reason_sentence,
    risk_sentences,
)

FORBIDDEN = re.compile(
    r"will break|broken by|\bbug|probability|likelihood|safe to merge|covered by|\bcovers?\b",
    re.I,
)


def _raw(**counts: int) -> RawFactors:
    c = {"direct": 0, "conditional": 0, "affected": 0, "population": 6, "below": 0,
         "fan_in": 0, "changed": 1, "untested": 0, "pinit": 0, "also": 0, **counts}  # fmt: skip
    others = max(1, c["population"] - 1)
    factors = (
        RawFactor(FactorId.DIRECT_REACH, c["direct"], tuple(sorted({
            "direct": c["direct"], "conditional": c["conditional"], "package_init_only": 0,
            "type_checking_only": 0}.items())), ()),
        RawFactor(FactorId.TRANSITIVE_REACH, c["affected"], tuple(sorted({
            "affected": c["affected"], "population": c["population"], "denominator": 40,
            "through_package_init": c["pinit"], "package_init_only": 0,
            "type_checking_only": 0}.items())), ()),
        RawFactor(FactorId.HUB_POSITION, c["below"], tuple(sorted({
            "also_changed": c["also"], "below": c["below"], "fan_in": c["fan_in"], "others": others,
            "population": c["population"]}.items())), ("src/auth.py",)),
        RawFactor(FactorId.CHANGE_BREADTH, c["changed"], (("changed", c["changed"]),
                  ("deleted", 0), ("renamed", 0)), ()),
        RawFactor(FactorId.TEST_GAP, c["untested"], (("live", c["changed"]),
                  ("untested", c["untested"])), ("src/a.py",) * min(1, c["untested"])),
        RawFactor(FactorId.STRUCTURAL_FLAGS, 0, (), ()),
    )  # fmt: skip
    return RawFactors(factors, source_changed=c["changed"] > 0, floor_conditions=())


def test_r0_sentences() -> None:
    risk = score(_raw(direct=3, affected=4, below=5, fan_in=3))
    assert risk_sentences(risk) == [
        "3 modules import a changed module directly.",
        "4 of 6 source modules import a changed module directly or through other modules.",
        "src/auth.py is imported by 3 modules; 5 of the 5 other source modules are "
        "imported by fewer.",
        "1 Python source module changed.",
        "Every changed source module has a test file that imports it.",
        "No structural flags.",
    ]


def test_counts_conditional_and_package_init_reach_are_disclosed() -> None:
    risk = score(
        _raw(direct=1, conditional=1, affected=12, population=40, pinit=11, untested=1, changed=2)
    )
    sentences = risk_sentences(risk)
    assert sentences[0] == "1 module imports a changed module directly (1 of them conditionally)."
    assert sentences[1] == (
        "12 of 40 source modules import a changed module directly or through other modules "
        "(11 of them only through package initialisation)."
    )
    assert sentences[4] == "1 changed source module has no test file that imports it."


def test_flags_are_named() -> None:
    raw = _raw()
    flags = RawFactor(
        FactorId.STRUCTURAL_FLAGS,
        12,
        (("import_no_longer_resolves", 8), ("packaging_changed", 4)),
        ("import_no_longer_resolves", "packaging_changed"),
    )
    raw = RawFactors((*raw.factors[:5], flags), True, ())
    factor = score(raw).factors[5]
    assert reason_sentence(factor) == "Flags: import-no-longer-resolves, packaging-changed."


def test_no_python_source_change_is_one_statement() -> None:
    risk = score(_raw(changed=0))
    assert risk_sentences(risk) == ["No Python source module changed; no impact was scored."]


def test_floor_sentences() -> None:
    raw = _raw()
    truncated = RawFactors(raw.factors, True, (FloorId.ANALYSIS_TRUNCATED,))
    assert floor_sentences(score(truncated)) == [
        "Analysis truncated: the score is a lower bound, and at least 30 (medium)."
    ]
    resolved = RawFactors(raw.factors, True, (FloorId.IMPORT_NO_LONGER_RESOLVES,))
    assert floor_sentences(score(resolved)) == [
        "An import no longer resolves, so the score is at least 30 (medium)."
    ]
    assert floor_sentences(score(raw)) == []


def test_no_sentence_uses_a_forbidden_word() -> None:
    risk = score(_raw(direct=40, affected=30, untested=3, below=5, fan_in=9))
    for sentence in risk_sentences(risk) + floor_sentences(risk):
        assert not FORBIDDEN.search(sentence), sentence


def test_paths_in_sentences_go_through_the_output_escaper() -> None:
    raw = _raw(below=5, fan_in=3)
    hub = RawFactor(FactorId.HUB_POSITION, 5, raw.factors[2].inputs, ("a</code>@b.py",))
    factor = score(RawFactors((*raw.factors[:2], hub, *raw.factors[3:]), True, ())).factors[2]
    sentence = reason_sentence(factor, name=code)
    assert sentence.startswith(
        "<code>a&#60;/code&#62;&#64;b&#46;py</code> is imported by 3 modules"
    )


def test_the_score_statement_is_risk_model_section_1_verbatim() -> None:
    model = (Path(__file__).parents[3] / "docs/architecture/RISK_MODEL.md").read_text(
        encoding="utf-8"
    )
    quoted = model.split("## 1. What the score is", 1)[1].split("## 2.", 1)[0]
    line = next(x for x in quoted.splitlines() if x.startswith("> "))
    assert SCORE_STATEMENT == line.removeprefix("> ").replace("**", "")


def test_singular_reach_and_a_change_set_with_nothing_left_to_import() -> None:
    risk = score(_raw(affected=1, changed=1))
    assert risk_sentences(risk)[1].startswith("1 of 6 source modules imports a changed module")
    raw = _raw()
    gone = RawFactor(FactorId.TEST_GAP, 0, (("live", 0), ("untested", 0)), ())
    factors = (*raw.factors[:4], gone, raw.factors[5])
    sentence = reason_sentence(score(RawFactors(factors, True, ())).factors[4])
    assert sentence == "No changed source module is left at head for a test to import."


def test_the_hub_sentence_discloses_modules_counted_only_as_changed() -> None:
    # ADR-0027: other changed modules count below the hub; the sentence says how many.
    hub = score(_raw(below=3, fan_in=1, population=4, changed=2, also=1)).factors[2]
    assert reason_sentence(hub) == (
        "src/auth.py is imported by 1 module; 3 of the 3 other source modules are imported "
        "by fewer or changed with it (1 of them counted as changed)."
    )
    plain = score(_raw(below=3, fan_in=1, population=4)).factors[2]
    assert reason_sentence(plain).endswith("3 of the 3 other source modules are imported by fewer.")
