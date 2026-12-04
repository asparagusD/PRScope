"""The report.json writer (DATA_MODEL §8, ADR-0011, ADR-0029).

UTF-8, sorted keys, every list in its DATA_MODEL order, two-space indent, one trailing
newline; no clock, no absolute path, nothing from the environment but the versions A16
requires. Before writing, the writer applies the count caps, then the byte budget measured
on the exact bytes it writes. Each list it cuts keeps its first entries in the report's own
order, gains a `truncation` entry with its true total and a `limit-hit` diagnostic naming
the cap and the list. Over the budget the graph goes first, whole, then the lists in
``BYTE_CUT_ORDER``, each to the largest prefix that fits (binary search).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.policy import DEFAULT_REPORT, ReportPolicy
from prscope.model.report import EMPTY_GRAPH, Report


def encode(report: Report) -> bytes:
    text = json.dumps(
        report.to_dict(), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
    )
    return (text + "\n").encode("utf-8")


@dataclass(frozen=True, slots=True)
class _List:
    """One cuttable list: its items in report order, and how to put a prefix back."""

    get: Callable[[Report], Sequence[Any]]
    put: Callable[[Report, Sequence[Any]], Report]


def _tests(report: Report, **changes: Any) -> Report:
    return replace(report, tests=replace(report.tests, **changes))


def _keep_limits(report: Report) -> list[Diagnostic]:
    return [d for d in report.diagnostics if d.code is Code.LIMIT_HIT]


def _other_diagnostics(report: Report) -> list[Diagnostic]:
    rest = (d for d in report.diagnostics if d.code is not Code.LIMIT_HIT)
    return sorted(rest, key=Diagnostic.sort_key)


LISTS: dict[str, _List] = {
    "affected": _List(
        lambda r: sorted(r.affected, key=lambda a: a.sort_key),
        lambda r, kept: replace(r, affected=tuple(kept)),
    ),
    "tests": _List(
        lambda r: sorted(r.tests.relations, key=lambda t: t.sort_key),
        lambda r, kept: _tests(r, relations=tuple(kept)),
    ),
    "diagnostics": _List(
        _other_diagnostics,
        lambda r, kept: replace(r, diagnostics=(*_keep_limits(r), *kept)),
    ),
    "findings": _List(
        lambda r: sorted(r.findings, key=lambda f: f.sort_key),
        lambda r, kept: replace(r, findings=tuple(kept)),
    ),
    "changed_dependencies": _List(
        lambda r: sorted(r.changed_dependencies, key=lambda d: d.path),
        lambda r, kept: replace(r, changed_dependencies=tuple(kept)),
    ),
    "no_importing_test": _List(
        lambda r: sorted(r.tests.no_importing_test, key=lambda u: u.path),
        lambda r, kept: _tests(r, no_importing_test=tuple(kept)),
    ),
    "no_related_test": _List(
        lambda r: sorted(r.tests.no_related_test),
        lambda r, kept: _tests(r, no_related_test=tuple(kept)),
    ),
    "ambiguous_name_matches": _List(
        lambda r: sorted(r.tests.ambiguous, key=lambda a: a.subject),
        lambda r, kept: _tests(r, ambiguous=tuple(kept)),
    ),
    "conftest_scopes": _List(
        lambda r: sorted(r.tests.conftest, key=lambda s: s.conftest),
        lambda r, kept: _tests(r, conftest=tuple(kept)),
    ),
    "changed": _List(
        lambda r: sorted(r.changed, key=lambda c: c.path),
        lambda r, kept: replace(r, changed=tuple(kept)),
    ),
}
BYTE_CUT_ORDER = (
    "tests",
    "affected",
    "diagnostics",
    "findings",
    "changed_dependencies",
    "no_importing_test",
    "no_related_test",
    "ambiguous_name_matches",
    "conftest_scopes",
    "changed",
)


def _count_cap(name: str, policy: ReportPolicy) -> tuple[str, int]:
    special = {
        "affected": ("max_report_affected", policy.max_report_affected),
        "tests": ("max_report_tests", policy.max_report_tests),
        "diagnostics": ("max_report_diagnostics", policy.max_report_diagnostics),
    }
    return special.get(name, ("max_report_list", policy.max_report_list))


def _note(report: Report, cap: str, name: str, total: int) -> Report:
    """Record a cut: the list's true total and one `limit-hit` naming the cap and list."""
    hit = Diagnostic.of(Code.LIMIT_HIT, detail=f"{cap}:{name}")
    by_code = Counter(dict(report.stats.diagnostics_by_code))
    by_code[Code.LIMIT_HIT.value] += 1
    stats = replace(report.stats, diagnostics_by_code=tuple(sorted(by_code.items())))
    truncation = dict(report.truncation)
    truncation[name] = total
    return replace(
        report,
        diagnostics=(*report.diagnostics, hit),
        stats=stats,
        truncation=tuple(sorted(truncation.items())),
    )


def _total(report: Report, name: str) -> int:
    items = len(LISTS[name].get(report))
    return items + (len(_keep_limits(report)) if name == "diagnostics" else 0)


def _cut(report: Report, name: str, keep: int, cap: str) -> Report:
    """``report`` with list ``name`` cut to its first ``keep`` entries, noted."""
    total = _total(report, name)
    noted = _note(report, cap, name, total + 1 if name == "diagnostics" else total)
    entry = LISTS[name]
    return entry.put(noted, entry.get(noted)[:keep])


def apply_count_caps(report: Report, policy: ReportPolicy = DEFAULT_REPORT) -> Report:
    for name in LISTS:
        cap, limit = _count_cap(name, policy)
        if len(LISTS[name].get(report)) > limit:
            report = _cut(report, name, limit, cap)
    return report


def _drop_graph(report: Report) -> Report:
    graph = report.graph
    report = _note(report, "max_report_bytes", "graph.nodes", len(graph.nodes))
    report = _note(report, "max_report_bytes", "graph.edges", len(graph.edges))
    return replace(report, graph=replace(EMPTY_GRAPH, truncated=True))


def _fit(report: Report, name: str, budget: int) -> Report:
    """The largest prefix of list ``name`` that brings the report within ``budget``."""
    size = len(LISTS[name].get(report))
    low, high = 0, size - 1  # keeping everything is already known not to fit
    best = _cut(report, name, 0, "max_report_bytes")
    while low <= high:
        middle = (low + high) // 2
        trial = _cut(report, name, middle, "max_report_bytes")
        if len(encode(trial)) <= budget:
            best, low = trial, middle + 1
        else:
            high = middle - 1
    return best


class OverBudget(ValueError):
    """Nothing left to cut and still over the budget: the caps no longer bound the report."""


def write(report: Report, policy: ReportPolicy = DEFAULT_REPORT) -> bytes:
    """report.json bytes within every cap and the byte budget (ADR-0029)."""
    report = apply_count_caps(report, policy)
    data = encode(report)
    budget = policy.max_report_bytes
    if len(data) <= budget:
        return data
    if report.graph.nodes or report.graph.edges:
        report = _drop_graph(report)
        data = encode(report)
    for name in BYTE_CUT_ORDER:
        if len(data) <= budget:
            return data
        if LISTS[name].get(report):
            report = _fit(report, name, budget)
            data = encode(report)
    if len(data) > budget:
        raise OverBudget(f"report.json is {len(data)} bytes after every cut")
    return data
