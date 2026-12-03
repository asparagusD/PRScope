"""Wire the stages together: git -> analysis -> report (ARCHITECTURE.md §3).

This is the only module besides cli that may use both git and analysis (ARCHITECTURE §5).
The git stages are real (C3.5): both commits are resolved, the changed files come from the
merge-base, and the head snapshot is listed in ADR-0007's order. Parsing, the graph, the
blast radius, tests and the score are still stubs, so the report is ``incomplete``.
"""

from __future__ import annotations

import platform
from dataclasses import dataclass
from pathlib import Path

from prscope import __version__
from prscope.analysis.classify import role
from prscope.git.changes import ShallowHistory, behind_base, changed_files
from prscope.git.runner import git_version, resolve_commit
from prscope.git.snapshot import Snapshot
from prscope.model.changes import ChangedFile, ChangeKind, Changes
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.report import (
    NOT_YET_COMPUTED,
    PERMANENT_LIMITATIONS,
    SKELETON_SCHEMA_VERSION,
    PullRequestRefs,
    Report,
    Stats,
    Tool,
)


@dataclass(frozen=True, slots=True)
class AnalyzeRequest:
    repo: Path  # never written to the report (no absolute paths, HC4)
    base: str  # a full lowercase hexadecimal object id, checked by the cli
    head: str


@dataclass(frozen=True, slots=True)
class ChangesResult:
    base: Sha
    head: Sha
    changes: Changes | None  # None when base and head share no history here
    diagnostics: tuple[Diagnostic, ...]


def detect_changes(request: AnalyzeRequest) -> ChangesResult:
    """Stage 1: resolve both commits and list the changed files from the merge-base.

    ``CommitNotFound`` and ``InvalidRevision`` propagate (a usage error). No merge-base
    gives ``changes=None`` and a ``shallow-history`` diagnostic (ADR-0002: not a usage
    error, the report is incomplete with a reason).
    """
    base = resolve_commit(request.base, cwd=request.repo)
    head = resolve_commit(request.head, cwd=request.repo)
    try:
        changes = changed_files(base, head, cwd=request.repo, role_of=role)
    except ShallowHistory:
        return ChangesResult(base, head, None, (Diagnostic.of(Code.SHALLOW_HISTORY),))
    return ChangesResult(base, head, changes, changes.diagnostics)


def _head_python_files(
    repo: Path, changes: Changes, head: Sha
) -> tuple[int, tuple[Diagnostic, ...]]:
    """Stage 2: list both snapshots; count head Python files in ADR-0007's order
    (changed files, then files present at the merge-base, then added files)."""
    changed: set[RepoPath] = {
        c.path for c in changes.files if c.is_python and c.kind is not ChangeKind.DELETED
    }
    with Snapshot.open(repo, changes.merge_base) as base_snapshot:
        at_merge_base = {entry.path for entry in base_snapshot.python_files()}
    with Snapshot.open(repo, head) as head_snapshot:
        count = sum(1 for _ in head_snapshot.python_files(changed, at_merge_base))
        return count, head_snapshot.diagnostics


def _parse(snapshot: tuple[str, ...]) -> tuple[str, ...]:  # C4
    return ()


def _graph(parsed: tuple[str, ...]) -> tuple[tuple[str, str], ...]:  # C5
    return ()


def _blast_radius(
    graph: tuple[tuple[str, str], ...], changed: tuple[ChangedFile, ...]
) -> tuple[str, ...]:
    return ()  # C6


def _test_impact(graph: tuple[tuple[str, str], ...], affected: tuple[str, ...]) -> tuple[str, ...]:
    return ()  # C7


def analyze(request: AnalyzeRequest) -> Report:
    found = detect_changes(request)
    diagnostics = list(found.diagnostics)
    files: tuple[ChangedFile, ...] = ()
    merge_base: str | None = None
    behind: int | None = None
    python_files = 0
    if found.changes is not None:
        files = found.changes.files
        merge_base = found.changes.merge_base.hex
        behind = behind_base(found.base, found.head, cwd=request.repo)
        python_files, snapshot_notes = _head_python_files(request.repo, found.changes, found.head)
        diagnostics += snapshot_notes
    graph = _graph(_parse(()))
    affected = _blast_radius(graph, files)
    tests = _test_impact(graph, affected)
    changed_python = sum(1 for c in files if c.is_python)
    return Report(
        schema_version=SKELETON_SCHEMA_VERSION,
        status="incomplete",
        tool=Tool(
            name="prscope",
            version=__version__,
            python=platform.python_version(),
            git=git_version().text,
        ),
        pull_request=PullRequestRefs(
            base=found.base.hex, head=found.head.hex, merge_base=merge_base, behind_base=behind
        ),
        stats=Stats(
            python_files=python_files,
            changed_python=changed_python,
            changed_other=len(files) - changed_python,
            python_source_changed=found.changes is not None
            and found.changes.has_python_source_changes,
        ),
        changed=files,
        affected=affected,
        tests=tests,
        findings=(),
        diagnostics=tuple(sorted(diagnostics, key=Diagnostic.sort_key)),
        risk=NOT_YET_COMPUTED,
        limitations=PERMANENT_LIMITATIONS,
    )
