"""The strict report.json validator on hostile input (ADR-0011, ADR-0029, THREAT_MODEL T8)."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.model.policy import ReportPolicy
from prscope.reporting.validate import MAX_PROBLEMS, Problem, check

GOLDEN = Path(__file__).resolve().parents[2] / "golden"
BASE = json.loads((GOLDEN / "worked-example" / "report.json").read_bytes())


def _bytes(document: Any) -> bytes:
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _mutated(change: Callable[[dict[str, Any]], None]) -> list[Problem]:
    document = copy.deepcopy(BASE)
    change(document)
    result = check(_bytes(document))
    assert not result.valid and result.report is None
    return list(result.problems)


def _codes_at(problems: list[Problem]) -> set[tuple[str, str]]:
    return {(p.pointer, p.code) for p in problems}


@pytest.mark.parametrize("golden", sorted(p.parent.name for p in GOLDEN.glob("*/report.json")))
def test_every_golden_report_is_valid(golden: str) -> None:
    result = check((GOLDEN / golden / "report.json").read_bytes())
    assert result.problems == () and result.report is not None


# --- the brief's hostile set --------------------------------------------------------------


def test_a_wrong_type_is_named_by_pointer() -> None:
    problems = _mutated(lambda d: d["stats"].__setitem__("direct", "3"))
    assert ("/stats/direct", "wrong-type") in _codes_at(problems)


def test_a_bool_is_not_an_integer_and_a_float_is_refused() -> None:
    assert ("/stats/edges", "wrong-type") in _codes_at(
        _mutated(lambda d: d["stats"].__setitem__("edges", True))
    )
    raw = _bytes(BASE).replace(b'"edges": 8', b'"edges": 8.0', 1)
    assert [p.code for p in check(raw).problems] == ["float"]


def test_an_extra_key_is_refused() -> None:
    problems = _mutated(lambda d: d["affected"][0].__setitem__("note", "x"))
    assert ("/affected/0/note", "unknown-key") in _codes_at(problems)


def test_a_ten_megabyte_string_is_refused() -> None:
    problems = _mutated(lambda d: d["tool"].__setitem__("git", "g" * 10_000_000))
    assert ("/tool/git", "too-long") in _codes_at(problems)


def test_a_million_entries_are_refused() -> None:
    problems = _mutated(lambda d: d.__setitem__("no_related_test", ["a.py"] * 1_000_000))
    assert ("/no_related_test", "too-many") in _codes_at(problems)


def test_ten_thousand_levels_of_nesting_are_refused_before_parsing() -> None:
    deep = b"[" * 10_000 + b"]" * 10_000
    raw = _bytes(BASE)[:-2] + b', "x": ' + deep + b"}\n"
    assert [(p.pointer, p.code) for p in check(raw).problems] == [("", "too-deep")]


@pytest.mark.parametrize(
    "path",
    ["src/../etc/passwd.py", "../up.py", "/abs.py", "a//b.py", "a\\b.py", "a\nb.py", "./a.py"],
)
def test_a_path_that_is_not_a_repository_path_is_refused(path: str) -> None:
    problems = _mutated(lambda d: d["affected"][0].__setitem__("path", path))
    assert any(p.pointer == "/affected/0/path" for p in problems)
    assert {p.code for p in problems if p.pointer == "/affected/0/path"} <= {
        "bad-pattern",
        "bad-path",
    }


def test_a_lone_surrogate_in_a_path_is_refused() -> None:
    raw = _bytes(BASE).replace(b'"src/admin.py"', b'"src/\\ud800.py"', 1)
    assert any(p.code in ("bad-path", "bad-pattern") for p in check(raw).problems)


def test_a_score_that_does_not_match_its_factors_is_refused() -> None:
    problems = _mutated(lambda d: d["risk"]["factors"][0].__setitem__("points", 9))
    assert ("/risk/pre_floor", "risk-arithmetic") in _codes_at(problems)
    problems = _mutated(lambda d: d["risk"].__setitem__("score", 44))
    assert ("/risk/score", "risk-arithmetic") in _codes_at(problems)
    problems = _mutated(lambda d: d["risk"].__setitem__("level", "high"))
    assert ("/risk/level", "risk-arithmetic") in _codes_at(problems)


def test_a_why_path_must_start_at_its_record_and_end_at_a_changed_file() -> None:
    wrong_start = _mutated(lambda d: d["affected"][0]["why"].__setitem__(0, "src/main.py"))
    assert ("/affected/0/why", "bad-why") in _codes_at(wrong_start)
    wrong_end = _mutated(lambda d: d["affected"][0]["why"].__setitem__(1, "src/main.py"))
    assert ("/affected/0/why", "bad-why") in _codes_at(wrong_end)
    wrong_hops = _mutated(lambda d: d["affected"][0].__setitem__("hops", 2))
    assert any(p.code in ("bad-why", "not-sorted") for p in wrong_hops)


# --- parsing ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b'{"a": 1, "a": 2}', "duplicate-key"),
        (b'{"a": NaN}', "float"),
        (b'{"a": Infinity}', "float"),
        (b'{"a": 1' + b"0" * 30 + b"}", "out-of-range"),
        (b"\xef\xbb\xbf{}", "not-utf8"),
        (b'{"a": "\xff"}', "not-utf8"),
        (b"{", "not-json"),
        (b"", "not-json"),
    ],
)
def test_parsing_refuses_hostile_json(raw: bytes, code: str) -> None:
    assert [p.code for p in check(raw).problems] == [code]


def test_the_size_cap_is_checked_before_parsing() -> None:
    policy = ReportPolicy(max_report_read_bytes=100)
    assert [p.code for p in check(b" " * 101, policy).problems] == ["too-large"]


def test_the_number_of_problems_is_capped() -> None:
    document = copy.deepcopy(BASE)
    document.update({f"extra{i}": i for i in range(500)})
    assert len(check(_bytes(document)).problems) == MAX_PROBLEMS


@given(st.binary(max_size=4096))
def test_the_validator_never_raises(raw: bytes) -> None:
    result = check(raw)
    assert result.valid == (result.report is not None)


# --- mutation corpus (ADR-0011): drop each key, add one, change each type ---------------


def _objects(node: Any, at: str = "") -> Iterator[tuple[str, dict[str, Any]]]:
    work: list[tuple[str, Any]] = [(at, node)]
    while work:
        pointer, value = work.pop()
        if isinstance(value, dict):
            yield pointer, value
            work.extend((f"{pointer}/{k}", v) for k, v in value.items())
        elif isinstance(value, list):
            work.extend((f"{pointer}/{i}", v) for i, v in enumerate(value))


def _resolve(document: Any, pointer: str) -> Any:
    for part in [p for p in pointer.split("/") if p]:
        document = document[int(part)] if isinstance(document, list) else document[part]
    return document


TABLES = ("/stats/diagnostics_by_code", "/stats/edges_by_basis", "/truncation")
POINTERS = [
    (pointer, key)
    for pointer, value in _objects(BASE)
    if pointer not in TABLES and not pointer.endswith("/detail")
    for key in value
]


@pytest.mark.parametrize(("pointer", "key"), POINTERS)
def test_every_mutation_of_a_golden_is_refused(pointer: str, key: str) -> None:
    dropped = _mutated(lambda d: _resolve(d, pointer).pop(key))
    assert (f"{pointer}/{key}", "missing-key") in _codes_at(dropped)
    added = _mutated(lambda d: _resolve(d, pointer).__setitem__(key + "_x", 0))
    assert (f"{pointer}/{key}_x", "unknown-key") in _codes_at(added)
    retyped = _mutated(lambda d: _resolve(d, pointer).__setitem__(key, {"wrong": []}))
    assert any(p.pointer.startswith(f"{pointer}/{key}") for p in retyped)


# --- free text in fields the renderers print (C13.3a, THREAT_MODEL T8) ------------------

DELETED = json.loads((GOLDEN / "deleted-module" / "report.json").read_bytes())
MARKUP = "1) [x](https://evil.example) @octocat ![p](https://evil.example/p.png)"


def _forged(change: Callable[[dict[str, Any]], None]) -> list[Problem]:
    document = copy.deepcopy(DELETED)
    change(document)
    result = check(_bytes(document))
    assert not result.valid and result.report is None
    return list(result.problems)


def _flags(document: dict[str, Any]) -> dict[str, Any]:
    return next(f for f in document["risk"]["factors"] if f["id"] == "structural_flags")


def _evidence(key: str, value: str) -> Callable[[dict[str, Any]], None]:
    def change(document: dict[str, Any]) -> None:
        evidence = [p for p in document["findings"][0]["evidence"] if p[0] != key]
        document["findings"][0]["evidence"] = sorted([*evidence, [key, value]])

    return change


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("line", MARKUP),
        ("line", "²"),
        ("line", "01"),
        ("sites", "3 [x](y)"),
        ("dependents", "-1"),
        ("keys", "two"),
        ("package_init_only", " 1"),
        ("roots_changed", "yes"),
        ("diagnostic", "syntax-error` [x](y) `"),
    ],
)
def test_a_word_or_number_evidence_value_holds_nothing_else(key: str, value: str) -> None:
    problems = _forged(_evidence(key, value))
    assert ("/findings/0/evidence", "bad-evidence") in _codes_at(problems)


def test_structural_flags_name_only_flags() -> None:
    problems = _forged(lambda d: _flags(d).__setitem__("subjects", [MARKUP]))
    assert ("/risk/factors/5/subjects", "bad-flag") in _codes_at(problems)


def test_factor_details_are_numbers() -> None:
    def change(document: dict[str, Any]) -> None:
        factor = document["risk"]["factors"][0]
        factor["detail"] = {key: MARKUP for key in factor["detail"]}

    problems = _forged(change)
    assert ("/risk/factors/0/detail", "bad-detail") in _codes_at(problems)
