"""What the renderers read: a typed view of a validated report.json (A8, ADR-0011).

``from_json`` takes the document ``validate.check`` accepted and nothing else, so the
Markdown comment and the job summary are built from exactly the bytes the publisher would
receive: ``prscope analyze`` and ``prscope render`` cannot disagree. ``of_report`` is the
same path for an in-memory Report (write, validate, read), for tests and the CLI.

Fields mirror report.json; long path lists are already bounded there (ADR-0028), so the
view keeps only what a renderer needs: a record's next and last path, its counts.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from prscope.model.basis import Basis
from prscope.model.changes import ChangeKind
from prscope.model.diagnostics import Code
from prscope.model.impact import FindingCode, Relation
from prscope.model.policy import DEFAULT_REPORT, ReportPolicy
from prscope.model.report import Report
from prscope.model.risk import FactorId, FloorId
from prscope.reporting import report_json


def basis_of(label: str) -> Basis:
    return Basis[label.upper().replace("-", "_")]


@dataclass(frozen=True, slots=True)
class FactorView:
    id: FactorId
    raw: int
    saturation: int
    weight: int
    points: int
    detail: tuple[tuple[str, str], ...]
    subjects: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FloorView:
    id: FloorId
    applied: bool
    minimum: int
    minimum_level: str


@dataclass(frozen=True, slots=True)
class RiskView:
    score: int
    level: str
    pre_floor: int
    lower_bound: bool
    note: str | None
    factors: tuple[FactorView, ...]
    floors: tuple[FloorView, ...]


@dataclass(frozen=True, slots=True)
class ChangedView:
    path: str
    old_path: str | None
    kind: ChangeKind
    is_python: bool
    lines_added: int | None
    lines_removed: int | None


@dataclass(frozen=True, slots=True)
class AffectedView:
    path: str
    hops: int
    next: str  # why[1]: what this module imports on its way to the change
    origin: str  # why[-1]: the changed file the path reaches
    basis: Basis
    why_basis: Basis
    why_notes: tuple[str, ...]
    package_init_only: bool
    type_checking_only: bool


@dataclass(frozen=True, slots=True)
class TestView:
    __test__ = False  # not a pytest test class

    path: str
    relation: Relation
    basis: Basis
    subject: str
    via: str | None
    hops: int | None


@dataclass(frozen=True, slots=True)
class NamedPaths:
    """A path with a capped list of related paths and their true count."""

    path: str
    paths: tuple[str, ...]
    count: int


@dataclass(frozen=True, slots=True)
class ConftestView:
    conftest: str
    directory: str
    count: int


@dataclass(frozen=True, slots=True)
class FindingView:
    code: FindingCode
    subject: str
    evidence: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class EdgeView:
    src: int
    dst: int
    basis: Basis
    lines: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ReportView:
    status: str
    base: str
    head: str
    merge_base: str | None
    repository: str | None
    number: int | None
    tool_version: str
    config_source: str
    config_roots: tuple[str, ...]
    stats: Mapping[str, Any]
    risk: RiskView | None
    changed: tuple[ChangedView, ...]
    affected: tuple[AffectedView, ...]
    tests: tuple[TestView, ...]
    ambiguous: tuple[NamedPaths, ...]
    conftest: tuple[ConftestView, ...]
    untested: tuple[NamedPaths, ...]
    findings: tuple[FindingView, ...]
    nodes: tuple[str, ...]
    edges: tuple[EdgeView, ...]
    limitations: tuple[tuple[str, int], ...]
    truncation: tuple[tuple[str, int], ...]
    diagnostic_codes: tuple[Code, ...]
    # Python files found when the file cap was hit (too-many-files' detail), else None.
    files_found: int | None = None


def _risk(data: Mapping[str, Any] | None) -> RiskView | None:
    if data is None:
        return None
    return RiskView(
        score=data["score"],
        level=data["level"],
        pre_floor=data["pre_floor"],
        lower_bound=data["lower_bound"],
        note=data["note"],
        factors=tuple(
            FactorView(
                FactorId(f["id"]),
                f["raw"],
                f["saturation"],
                f["weight"],
                f["points"],
                tuple(sorted(f["detail"].items())),
                tuple(f["subjects"]),
            )
            for f in data["factors"]
        ),
        floors=tuple(
            FloorView(FloorId(f["id"]), f["applied"], f["minimum"], f["minimum_level"])
            for f in data["floors"]
        ),
    )


def from_json(data: Mapping[str, Any]) -> ReportView:
    """The view of a report ``validate.check`` accepted. Not a validator: it trusts the
    structure, so it must only ever see validated documents."""
    refs, config = data["pull_request"], data["config"]
    return ReportView(
        status=data["status"],
        base=refs["base"],
        head=refs["head"],
        merge_base=refs["merge_base"],
        repository=refs["repository"],
        number=refs["number"],
        tool_version=data["tool"]["version"],
        config_source=config["source"],
        config_roots=tuple(config["roots"]),
        stats=data["stats"],
        risk=_risk(data["risk"]),
        changed=tuple(
            ChangedView(
                c["path"],
                c["old_path"],
                ChangeKind(c["kind"]),
                c["is_python"],
                c["lines_added"],
                c["lines_removed"],
            )
            for c in data["changed"]
        ),
        affected=tuple(
            AffectedView(
                a["path"],
                a["hops"],
                a["why"][1],
                a["why"][-1],
                basis_of(a["basis"]),
                basis_of(a["why_basis"]),
                tuple(a["why_notes"]),
                a["package_init_only"],
                a["type_checking_only"],
            )
            for a in data["affected"]
        ),
        tests=tuple(
            TestView(
                t["path"],
                Relation(t["relation"]),
                basis_of(t["basis"]),
                t["subject"],
                t["via"],
                t["hops"],
            )
            for t in data["tests"]
        ),
        ambiguous=tuple(
            NamedPaths(a["subject"], tuple(a["candidates"]), a["candidate_count"])
            for a in data["ambiguous_name_matches"]
        ),
        conftest=tuple(
            ConftestView(s["conftest"], s["directory"], s["count"]) for s in data["conftest_scopes"]
        ),
        untested=tuple(
            NamedPaths(u["path"], tuple(u["name_matches"]), u["name_match_count"])
            for u in data["no_importing_test"]
        ),
        findings=tuple(
            FindingView(
                FindingCode(f["code"]), f["subject"], tuple((k, v) for k, v in f["evidence"])
            )
            for f in data["findings"]
        ),
        nodes=tuple(n["path"] for n in data["graph"]["nodes"]),
        edges=tuple(
            EdgeView(e[0], e[1], basis_of(e[3]), tuple(e[5])) for e in data["graph"]["edges"]
        ),
        limitations=tuple((e["code"], e["count"]) for e in data["limitations"]),
        truncation=tuple(sorted(data["truncation"].items())),
        diagnostic_codes=tuple(Code(code) for code in sorted(data["stats"]["diagnostics_by_code"])),
        files_found=max(
            (
                int(d["detail"])
                for d in data["diagnostics"]
                if d["code"] == Code.TOO_MANY_FILES.value
                and d["detail"].isascii()
                and d["detail"].isdigit()
            ),
            default=None,
        ),
    )


def of_report(report: Report, policy: ReportPolicy = DEFAULT_REPORT) -> ReportView:
    """The view a reader of this report's written bytes would build (write, then read)."""
    return from_json(json.loads(report_json.write(report, policy)))
