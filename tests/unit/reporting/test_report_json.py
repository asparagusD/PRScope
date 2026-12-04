"""The report.json writer (DATA_MODEL §8, ADR-0028, ADR-0029)."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.paths import RepoPath
from prscope.model.policy import ReportPolicy
from prscope.model.report import Report, bounded
from prscope.model.report_schema import CUTTABLE, HALF, PATH_LIST_CAP, SCHEMA_VERSION
from prscope.pipeline import AnalyzeRequest, analyze
from prscope.reporting import report_json
from support.repo_builder import BuiltRepo

WIDE = "\U0001f642"  # four bytes in UTF-8, one code point


def _report(repo: Callable[[str], BuiltRepo], name: str = "worked-example") -> Report:
    built = repo(name)
    return analyze(AnalyzeRequest(built.path, built.base, built.head), repository="o/r", number=7)


def _changed(count: int, width: int = 8) -> tuple[ChangedFile, ...]:
    return tuple(
        ChangedFile(
            RepoPath(f"d/{WIDE * width}{i:05}.txt"), None, ChangeKind.ADDED, False, Role.OTHER, 1, 0
        )
        for i in range(count)
    )


def test_the_bytes_are_canonical_and_stable(repo: Callable[[str], BuiltRepo]) -> None:
    report = _report(repo)
    first, second = report_json.write(report), report_json.write(_report(repo))
    assert first == second
    assert first.endswith(b"}\n") and not first.endswith(b"\n\n") and b"\r" not in first
    data = json.loads(first.decode("utf-8"))
    assert data["schema_version"] == SCHEMA_VERSION and data["status"] == "complete"
    assert data["pull_request"]["repository"] == "o/r" and data["pull_request"]["number"] == 7
    assert data["truncation"] == {}
    again = json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    assert again.encode("utf-8") == first  # sorted keys, two-space indent, UTF-8 as is


def test_no_absolute_path_or_working_directory_reaches_the_report(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("worked-example")
    data = report_json.write(_report(repo)).decode("utf-8")
    for needle in (str(built.path), built.path.as_posix(), str(Path.cwd()), str(tmp_path)):
        assert needle not in data


def test_limitations_carry_counts(repo: Callable[[str], BuiltRepo]) -> None:
    data = json.loads(report_json.write(_report(repo)))
    codes = {entry["code"]: entry["count"] for entry in data["limitations"]}
    assert codes["static-only"] == 1
    assert codes["merge-base-only"] == data["pull_request"]["behind_base"]
    assert [e["code"] for e in data["limitations"]] == sorted(codes)


def test_a_long_path_keeps_its_ends() -> None:
    path = [f"m{i}.py" for i in range(PATH_LIST_CAP + 9)]
    kept = bounded(path)
    assert len(kept) == PATH_LIST_CAP
    assert kept[:HALF] == path[:HALF] and kept[HALF:] == path[-HALF:]
    assert bounded(path[:PATH_LIST_CAP]) == path[:PATH_LIST_CAP]


def test_a_count_cap_cuts_the_tail_and_records_the_total(
    repo: Callable[[str], BuiltRepo],
) -> None:
    report = replace(_report(repo), changed=_changed(12))
    policy = ReportPolicy(max_report_list=5)
    data = json.loads(report_json.write(report, policy))
    assert [c["path"] for c in data["changed"]] == sorted(c.path.value for c in report.changed)[:5]
    assert data["truncation"] == {"changed": 12}
    hit = {"code": "limit-hit", "detail": "max_report_list:changed"}
    assert any(hit.items() <= d.items() for d in data["diagnostics"])
    assert data["stats"]["diagnostics_by_code"]["limit-hit"] == 1


def test_over_the_byte_budget_the_graph_goes_first_then_lists_shrink_to_fit(
    repo: Callable[[str], BuiltRepo],
) -> None:
    report = replace(_report(repo), changed=_changed(400, width=200))
    whole = len(report_json.write(report))
    budget = whole // 3
    data_bytes = report_json.write(report, ReportPolicy(max_report_bytes=budget))
    assert len(data_bytes) <= budget
    data = json.loads(data_bytes)
    assert data["graph"] == {"edges": [], "nodes": [], "truncated": True}
    assert set(data["truncation"]) <= set(CUTTABLE)
    assert data["truncation"]["changed"] == 400 and len(data["changed"]) < 400
    assert data["truncation"]["graph.nodes"] == len(report.graph.nodes)
    assert data["affected"] == [] and data["tests"] == []  # cut before `changed`
    # Binary search keeps the largest prefix: the same cut with one more entry is over.
    kept = len(data["changed"])
    graphless = report_json._drop_graph(report)
    for name in report_json.BYTE_CUT_ORDER[:-1]:
        graphless = report_json._cut(graphless, name, 0, "max_report_bytes")
    longer = report_json._cut(graphless, "changed", kept + 1, "max_report_bytes")
    assert kept >= 1 and len(report_json.encode(longer)) > budget


def test_hostile_wide_paths_still_fit_the_budget(repo: Callable[[str], BuiltRepo]) -> None:
    """ADR-0029's worst case in small: paths of 1,024 four-byte code points everywhere the
    report can list them."""
    long_paths = _changed(60, width=1_000)
    diagnostics = tuple(Diagnostic.of(Code.TOO_LARGE, path=c.path, detail="1") for c in long_paths)
    report = replace(_report(repo), changed=long_paths, diagnostics=diagnostics)
    budget = 120_000
    data = report_json.write(report, ReportPolicy(max_report_bytes=budget))
    assert len(data) <= budget
    assert json.loads(data)["truncation"]["changed"] == 60


def test_a_report_that_cannot_fit_is_refused(repo: Callable[[str], BuiltRepo]) -> None:
    with pytest.raises(report_json.OverBudget):
        report_json.write(_report(repo), ReportPolicy(max_report_bytes=10))


def test_the_fixed_part_fits_the_default_budget_at_every_cap() -> None:
    """What the writer cannot cut (stats, config, risk, limitations, tool) at its caps, with
    every string at its longest in four-byte characters, stays far inside the budget."""
    longest = WIDE * 1_024
    fixed = {
        "config": {
            "roots": [longest] * 64,
            "projects": [WIDE * 128] * 64,
            "changed_keys": [WIDE * 128] * 64,
        },
        "risk": {
            "factors": [
                {
                    "subjects": [longest] * PATH_LIST_CAP,
                    "detail": {f"k{i}": longest for i in range(16)},
                }
            ]
            * 6
        },
        "limitations": [{"code": "x" * 64, "count": 2**53 - 1}] * 80,
        "stats": {"diagnostics_by_code": {f"{i:064}": 2**53 - 1 for i in range(80)}},
        "tool": {"git": WIDE * 128, "python": WIDE * 128, "version": WIDE * 128},
    }
    size = len(json.dumps(fixed, indent=2, ensure_ascii=False).encode("utf-8"))
    assert size < ReportPolicy().max_report_bytes // 4
