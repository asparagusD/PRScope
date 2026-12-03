"""The pipeline's parse stage over whole snapshots (ADR-0007, A6, SPEC §11.12)."""

from __future__ import annotations

from collections.abc import Callable

from prscope.analysis.parse_cache import ParseCache
from prscope.git.snapshot import Snapshot
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import IngestPolicy
from prscope.pipeline import parse_snapshot
from support.repo_builder import BuiltRepo


def test_base_then_head_parses_each_distinct_blob_once(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("multi-change")  # four files; the head changes two of them
    cache = ParseCache()
    with Snapshot.open(built.path, Sha(built.base)) as base:
        before = parse_snapshot(base, cache)
    assert cache.parses == 4
    with Snapshot.open(built.path, Sha(built.head)) as head:
        after = parse_snapshot(head, cache)
    assert (cache.parses, cache.hits) == (6, 2)
    assert [p.value for p, _ in after.outcomes] == [
        "src/api.py",
        "src/auth.py",
        "src/billing.py",
        "src/users.py",
    ]
    unchanged = RepoPath("src/api.py")
    assert dict(before.outcomes)[unchanged] is dict(after.outcomes)[unchanged]
    assert (after.listed, after.parsed, after.skipped) == (4, 4, 0)


def test_one_syntax_error_leaves_every_other_outcome_intact(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("syntax-error")
    with Snapshot.open(built.path, Sha(built.head)) as head:
        stage = parse_snapshot(head, ParseCache())
        alone: dict[str, bool] = {}
        for entry in head.python_files():
            content = head.read(entry)
            assert isinstance(content, bytes)
            single = ParseCache().outcome(entry.blob, content)
            assert not isinstance(single, Diagnostic)
            alone[entry.path.value] = single.analysed
    outcomes = {path.value: outcome for path, outcome in stage.outcomes}
    assert {path: o.analysed for path, o in outcomes.items()} == alone
    assert outcomes["src/sibling.py"].analysed
    assert not outcomes["src/broken.py"].analysed
    # Outcome diagnostics stay pathless; the stage binds each to its file.
    path = RepoPath("src/broken.py")
    broken = [d for d in stage.diagnostics if d.path == path]
    assert [(d.code, d.line) for d in broken] == [(Code.SYNTAX_ERROR, 4)]
    assert all(d.path is not None for d in stage.diagnostics)


def test_files_refused_by_the_snapshot_are_skipped_and_named(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("hostile-content")
    with Snapshot.open(built.path, Sha(built.head)) as head:
        stage = parse_snapshot(head, ParseCache())
    huge = RepoPath("src/huge.py")
    assert huge not in dict(stage.outcomes)
    assert stage.skipped_paths == (huge,)
    assert Diagnostic.of(Code.TOO_LARGE, path=huge, detail="1000001") in stage.diagnostics
    assert (stage.listed, stage.skipped) == (7, 4)  # huge, nul, parens, many_imports
    codes = {d.code for d in stage.diagnostics}
    assert {Code.NULL_BYTES, Code.SYNTAX_ERROR, Code.TOO_MANY_IMPORTS} <= codes


def test_the_byte_budget_stops_parsing_in_adr_0007_order(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("multi-change")
    policy = IngestPolicy(max_total_parse_bytes=60)
    first = {RepoPath("src/users.py")}
    with Snapshot.open(built.path, Sha(built.head), policy) as head:
        stage = parse_snapshot(head, ParseCache(policy), first, ingest=policy)
    # users.py first (12 bytes), then the rest by path: api.py (15) fits; auth.py (48)
    # would pass 60, so it and everything after it are cut.
    assert [p.value for p, _ in stage.outcomes] == ["src/api.py", "src/users.py"]
    assert [p.value for p in stage.skipped_paths] == ["src/auth.py", "src/billing.py"]
    assert Diagnostic.of(Code.LIMIT_HIT, detail="max_total_parse_bytes") in stage.diagnostics
    assert stage.listed == len(stage.outcomes) + len(stage.skipped_paths)


def test_only_restricts_the_stage_to_named_files(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("multi-change")
    wanted = {RepoPath("src/auth.py")}
    with Snapshot.open(built.path, Sha(built.base)) as base:
        stage = parse_snapshot(base, ParseCache(), only=wanted)
    assert [p for p, _ in stage.outcomes] == [RepoPath("src/auth.py")]
    assert stage.listed == 1
