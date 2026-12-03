"""Wire the stages together: git -> analysis -> report (ARCHITECTURE.md §3).

This is the only module besides cli that may use both git and analysis (ARCHITECTURE §5).
The git stages are real (C3.5): both commits are resolved and the changed files come from
the merge-base. The parse stage is real (C4.5): the head snapshot is parsed in ADR-0007's
order through a blob-keyed cache. The graph, the blast radius, tests and the score are
still stubs, so the report is ``incomplete``.
"""

from __future__ import annotations

import platform
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, replace
from pathlib import Path

from prscope import __version__
from prscope.analysis.classify import role
from prscope.analysis.parse_cache import ParseCache
from prscope.git.changes import ShallowHistory, behind_base, changed_files
from prscope.git.runner import git_version, resolve_commit
from prscope.git.snapshot import Snapshot
from prscope.model.changes import ChangedFile, ChangeKind, Changes
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INGEST, IngestPolicy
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


@dataclass(frozen=True, slots=True)
class ParsedSnapshot:
    """Stage 2's result for one snapshot (ADR-0007)."""

    outcomes: tuple[tuple[RepoPath, ParseOutcome], ...]  # sorted by path
    skipped_paths: tuple[RepoPath, ...]  # listed but never parsed: refused or over budget
    diagnostics: tuple[Diagnostic, ...]  # sorted; parse diagnostics bound to their file

    @property
    def listed(self) -> int:
        return len(self.outcomes) + len(self.skipped_paths)

    @property
    def parsed(self) -> int:
        return sum(1 for _, outcome in self.outcomes if outcome.analysed)

    @property
    def skipped(self) -> int:
        """Files whose imports are unknown: never read, or read but not parsed."""
        return self.listed - self.parsed


EMPTY_PARSE = ParsedSnapshot((), (), ())


def parse_snapshot(
    snapshot: Snapshot,
    cache: ParseCache,
    *priority: Collection[RepoPath],
    only: Collection[RepoPath] | None = None,
    ingest: IngestPolicy = DEFAULT_INGEST,
) -> ParsedSnapshot:
    """Stage 2: read and parse the snapshot's Python files in ADR-0007 order (the
    ``priority`` groups first, then the rest by path), or only those in ``only``.

    Each file costs its size against ``max_total_parse_bytes``, cached or not, so the result
    never depends on which snapshot was parsed first. Past the budget nothing more is read,
    and one ``limit-hit`` says so. A file the snapshot refuses (too large, or missing from a
    partial clone) is skipped with the snapshot's diagnostic. One file's failure never
    touches another's outcome.
    """
    outcomes: list[tuple[RepoPath, ParseOutcome]] = []
    skipped: list[RepoPath] = []
    notes: list[Diagnostic] = []
    spent, over = 0, False
    for entry in snapshot.python_files(*priority):
        if only is not None and entry.path not in only:
            continue
        spent += entry.size or 0
        over = over or spent > ingest.max_total_parse_bytes
        if over:
            skipped.append(entry.path)
            continue
        content = snapshot.read(entry)
        result = content if isinstance(content, Diagnostic) else cache.outcome(entry.blob, content)
        if isinstance(result, Diagnostic):
            skipped.append(entry.path)
            notes.append(replace(result, path=entry.path))
            continue
        outcomes.append((entry.path, result))
        notes.extend(replace(d, path=entry.path) for d in result.diagnostics)
    if over:
        notes.append(Diagnostic.of(Code.LIMIT_HIT, detail="max_total_parse_bytes"))
    return ParsedSnapshot(
        outcomes=tuple(sorted(outcomes, key=lambda pair: pair[0])),
        skipped_paths=tuple(sorted(skipped)),
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
    )


def _parse_head(
    repo: Path, changes: Changes, head: Sha, cache: ParseCache
) -> tuple[ParsedSnapshot, tuple[Diagnostic, ...]]:
    """List both snapshots; parse the head in ADR-0007's order (changed files, then files
    present at the merge-base, then added files)."""
    changed: set[RepoPath] = {
        c.path for c in changes.files if c.is_python and c.kind is not ChangeKind.DELETED
    }
    with Snapshot.open(repo, changes.merge_base) as base_snapshot:
        at_merge_base = {entry.path for entry in base_snapshot.python_files()}
    with Snapshot.open(repo, head) as head_snapshot:
        parsed = parse_snapshot(head_snapshot, cache, changed, at_merge_base)
        return parsed, head_snapshot.diagnostics


@dataclass(frozen=True, slots=True)
class FileImports:
    path: RepoPath
    commit: Sha
    result: ParseOutcome | Diagnostic  # a diagnostic when the snapshot refused the file


class NotAPythonFile(ValueError):
    """The path names no regular, non-excluded Python file at that commit."""


def inspect_file(repo: Path, at: str, path: RepoPath) -> FileImports:
    """One file's parse outcome, for ``prscope imports`` (the C4 debug ladder)."""
    commit = resolve_commit(at, cwd=repo)
    with Snapshot.open(repo, commit) as snapshot:
        entry = next((e for e in snapshot.python_files() if e.path == path), None)
        if entry is None:
            raise NotAPythonFile(path.value)
        content = snapshot.read(entry)
    if isinstance(content, Diagnostic):
        return FileImports(path, commit, content)
    result = ParseCache().outcome(entry.blob, content)
    if isinstance(result, Diagnostic):
        result = replace(result, path=path)
    return FileImports(path, commit, result)


def _graph(parsed: ParsedSnapshot) -> tuple[tuple[str, str], ...]:  # C5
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
    parsed = EMPTY_PARSE
    if found.changes is not None:
        files = found.changes.files
        merge_base = found.changes.merge_base.hex
        behind = behind_base(found.base, found.head, cwd=request.repo)
        parsed, snapshot_notes = _parse_head(request.repo, found.changes, found.head, ParseCache())
        diagnostics += snapshot_notes
        diagnostics += parsed.diagnostics
    graph = _graph(parsed)
    affected = _blast_radius(graph, files)
    tests = _test_impact(graph, affected)
    changed_python = sum(1 for c in files if c.is_python)
    by_code = Counter(d.code.value for d in diagnostics)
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
            python_files=parsed.listed,
            parsed=parsed.parsed,
            not_analysed=parsed.skipped,
            diagnostics_by_code=tuple(sorted(by_code.items())),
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
