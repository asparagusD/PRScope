"""ADR-0007: a PR cannot push real importers out of the parse budget with added files.

The `bulk-added-files` fixture adds twenty files that sort before the real importers by
path. Under a tight limit the importers present at the merge-base are still parsed, because
the head is read changed files first, then files present at the merge-base, then added ones.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace

from prscope.analysis.blast_radius import direct, transitive
from prscope.analysis.parse_cache import ParseCache
from prscope.git.snapshot import Snapshot
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.impact import Affected
from prscope.model.paths import RepoPath
from prscope.model.policy import IngestPolicy
from prscope.model.risk import FloorId
from prscope.pipeline import AnalyzeRequest, BlastView, _blast, detect_changes, parse_snapshot
from support.catalogue import BULK_ADDED, CATALOGUE
from support.repo_builder import Add, BuiltRepo, Modify

FIXTURE = CATALOGUE["bulk-added-files"]
CORE, USER, FAR = (RepoPath(p) for p in ("src/core.py", "src/zz_user.py", "src/zz_far.py"))
BULK = [RepoPath(p.decode()) for p in BULK_ADDED]


def _size(path: RepoPath) -> int:
    """The file's size at head, from the fixture's own bytes."""
    head = {name.decode(): content for name, content in FIXTURE.base.items()}
    for op in FIXTURE.head:
        if isinstance(op, (Add, Modify)) and isinstance(op.content, bytes):
            head[op.path.decode()] = op.content
    content = head[path.value]
    assert isinstance(content, bytes)
    return len(content)


def _blast_with(built: BuiltRepo, ingest: IngestPolicy) -> BlastView:
    found = detect_changes(AnalyzeRequest(built.path, built.base, built.head))
    return _blast(built.path, replace(found, config=replace(found.config, ingest=ingest)))[0]


def _names(rows: Iterable[Affected]) -> list[str]:
    return sorted(a.path.value for a in rows)


def test_without_a_limit_every_added_file_and_importer_is_found(
    repo: Callable[[str], BuiltRepo],
) -> None:
    view = _blast_with(repo("bulk-added-files"), IngestPolicy())
    assert _names(direct(view.affected)) == FIXTURE.expected["direct"]
    assert _names(transitive(view.affected)) == FIXTURE.expected["transitive"]


def test_the_parse_budget_cuts_added_files_and_keeps_the_importers(
    repo: Callable[[str], BuiltRepo],
) -> None:
    budget = _size(CORE) + _size(USER) + _size(FAR) + _size(BULK[0])
    view = _blast_with(repo("bulk-added-files"), IngestPolicy(max_total_parse_bytes=budget))
    assert _names(direct(view.affected)) == [USER.value]
    assert _names(transitive(view.affected)) == [FAR.value]
    cut = Diagnostic.of(Code.LIMIT_HIT, detail="max_total_parse_bytes")
    assert cut in view.diagnostics
    floor = next(f for f in view.risk.floors if f.id is FloorId.ANALYSIS_TRUNCATED)
    assert floor.applied and view.risk.lower_bound


def test_the_file_cap_drops_added_files_first(repo: Callable[[str], BuiltRepo]) -> None:
    view = _blast_with(repo("bulk-added-files"), IngestPolicy(max_files=4))
    assert _names(direct(view.affected)) == [USER.value]
    assert _names(transitive(view.affected)) == [FAR.value]
    assert Diagnostic.of(Code.TOO_MANY_FILES, detail="23") in view.diagnostics


def test_plain_path_order_would_lose_the_importers(repo: Callable[[str], BuiltRepo]) -> None:
    """The fixture is a real test of the order: by path alone the budget is spent on the
    added files and the importers are never read."""
    built = repo("bulk-added-files")
    budget = _size(CORE) + _size(USER) + _size(FAR) + _size(BULK[0])
    policy = IngestPolicy(max_total_parse_bytes=budget)
    with Snapshot.open(built.path, Sha(built.head), policy) as head:
        stage = parse_snapshot(head, ParseCache(policy), ingest=policy)
    assert USER in stage.skipped_paths and FAR in stage.skipped_paths
