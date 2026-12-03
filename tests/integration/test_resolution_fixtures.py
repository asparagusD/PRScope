"""Absolute records of each resolution fixture, read and parsed from git, resolve to exactly the
catalogue's rows (TEST_STRATEGY §3; IMPORT_RESOLUTION §5 and §7)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import build_layout
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.ids import Sha
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


def _head_outcomes(built: BuiltRepo) -> tuple[list[RepoPath], dict[RepoPath, ParseOutcome]]:
    cache = ParseCache()
    outcomes: dict[RepoPath, ParseOutcome] = {}
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        files = [e.path for e in snapshot.entries if e.kind is EntryKind.FILE]
        for entry in snapshot.python_files():
            content = snapshot.read(entry)
            assert isinstance(content, bytes)
            outcome = cache.outcome(entry.blob, content)
            assert isinstance(outcome, ParseOutcome)
            outcomes[entry.path] = outcome
    return files, outcomes


@pytest.mark.parametrize("name", ["absolute", "external-lookalike", "missing-module"])
def test_ir5_ir7_fixture_resolutions_equal_the_catalogue(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    expected = CATALOGUE[name].expected
    files, outcomes = _head_outcomes(repo(name))
    layout = build_layout(files)
    bindings = {path: outcome.flags.bindings for path, outcome in outcomes.items()}
    dependencies = frozenset(expected["dependencies"])  # type: ignore[call-overload]
    for importer, rows in expected["resolutions"].items():  # type: ignore[attr-defined]
        found = []
        for record in outcomes[RepoPath(importer)].imports:
            if record.level:
                continue  # relative records are C5.3
            r = resolve(
                record, RepoPath(importer), layout, bindings=bindings, dependencies=dependencies
            )
            targets = sorted(
                (t.path.value, t.via.value, t.basis.label, tuple(x.value for x in t.reasons))
                for t in r.targets
            )
            codes = sorted(d.code.value for d in r.diagnostics)
            found.append((record.line, r.module, r.status.value, targets, codes, list(r.missing)))
        assert found == rows, importer
