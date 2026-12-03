"""Head graphs built from git snapshots equal the catalogue (TEST_STRATEGY §3, SPEC §9)."""

from __future__ import annotations

from collections.abc import Callable

from prscope.analysis.graph import build_graph
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.roots import build_layout
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.ids import Sha
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


def test_cycle_fixture_graph_and_components(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("cycle")
    cache = ParseCache()
    outcomes: dict[RepoPath, ParseOutcome] = {}
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        files = [e.path for e in snapshot.entries if e.kind is EntryKind.FILE]
        python = [e.path for e in snapshot.python_files()]
        for entry in snapshot.python_files():
            content = snapshot.read(entry)
            assert isinstance(content, bytes)
            outcome = cache.outcome(entry.blob, content)
            assert isinstance(outcome, ParseOutcome)
            outcomes[entry.path] = outcome
    graph = build_graph(python, outcomes, build_layout(files)).graph
    expected = CATALOGUE["cycle"].expected
    edges = sorted(
        (
            e.src.value,
            e.dst.value,
            e.kind.value,
            e.basis.label,
            tuple(r.value for r in e.reasons),
            e.lines,
        )
        for _, out in graph.forward
        for e in out
    )
    assert edges == sorted(expected["edges"])  # type: ignore[call-overload]
    assert [[p.value for p in c] for c in graph.components()] == expected["components"]
