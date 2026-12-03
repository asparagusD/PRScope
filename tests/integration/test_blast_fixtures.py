"""Dependents found on head graphs built from git equal the catalogue (SPEC §11 cases 1-3)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.analysis.blast_radius import dependents, direct, transitive
from prscope.analysis.graph import build_graph
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.roots import build_layout
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.ids import Sha
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


@pytest.mark.parametrize("name", ["pair", "chain", "no-python-change"])
def test_direct_and_transitive_match_the_catalogue(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    built = repo(name)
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
    expected = CATALOGUE[name].expected
    changed = [RepoPath(p) for p, _ in expected["changed"] if p.endswith(".py")]  # type: ignore[attr-defined]
    found = dependents(graph, changed)
    assert [a.path.value for a in direct(found)] == expected["direct"]
    assert [a.path.value for a in transitive(found)] == expected["transitive"]
