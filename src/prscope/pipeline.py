"""Wire the stages together: git -> analysis -> report (ARCHITECTURE.md §3).

This is the only module besides cli that may use both git and analysis (ARCHITECTURE §5).
In the C2.4 walking skeleton every stage is a stub that returns an empty, typed value; each
later chunk replaces one stub. Nothing reads the repository yet, so the report is
``incomplete``.
"""

from __future__ import annotations

import platform
from dataclasses import dataclass
from pathlib import Path

from prscope import __version__
from prscope.model.report import (
    NOT_YET_COMPUTED,
    PERMANENT_LIMITATIONS,
    SKELETON_SCHEMA_VERSION,
    PullRequestRefs,
    Report,
    Risk,
    Tool,
)


@dataclass(frozen=True, slots=True)
class AnalyzeRequest:
    repo: Path  # never written to the report (no absolute paths, HC4)
    base: str  # a full lowercase hexadecimal object id, checked by the cli
    head: str


def _changes(request: AnalyzeRequest) -> tuple[str, ...]:  # C3.3
    return ()


def _snapshots(request: AnalyzeRequest) -> tuple[str, ...]:  # C3.4
    return ()


def _parse(snapshot: tuple[str, ...]) -> tuple[str, ...]:  # C4
    return ()


def _graph(parsed: tuple[str, ...]) -> tuple[tuple[str, str], ...]:  # C5
    return ()


def _blast_radius(graph: tuple[tuple[str, str], ...], changed: tuple[str, ...]) -> tuple[str, ...]:
    return ()  # C6


def _test_impact(graph: tuple[tuple[str, str], ...], affected: tuple[str, ...]) -> tuple[str, ...]:
    return ()  # C7


def _risk(changed: tuple[str, ...], affected: tuple[str, ...]) -> Risk:  # C7
    return NOT_YET_COMPUTED


def analyze(request: AnalyzeRequest) -> Report:
    changed = _changes(request)
    graph = _graph(_parse(_snapshots(request)))
    affected = _blast_radius(graph, changed)
    tests = _test_impact(graph, affected)
    return Report(
        schema_version=SKELETON_SCHEMA_VERSION,
        status="incomplete",
        tool=Tool(name="prscope", version=__version__, python=platform.python_version()),
        pull_request=PullRequestRefs(base=request.base, head=request.head),
        changed=changed,
        affected=affected,
        tests=tests,
        findings=(),
        diagnostics=(),
        risk=_risk(changed, affected),
        limitations=PERMANENT_LIMITATIONS,
    )
