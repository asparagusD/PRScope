"""The head index of each resolution fixture, read from git, equals its table (TEST_STRATEGY §3).

The tables come from IMPORT_RESOLUTION §2-§3 and the worked examples named in the catalogue.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.analysis.roots import Layout, Project, RootsConfig, build_layout
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo

CASES = [
    (name, variant)
    for name in (
        "src-layout",
        "src-layout-package",
        "init-packages",
        "namespace-packages",
        "monorepo-two-projects",
    )
    for variant in CATALOGUE[name].expected["layouts"]  # type: ignore[attr-defined]
]


def _config(spec: dict[str, object]) -> RootsConfig:
    roots = spec["source_roots"]
    projects = [Project(name, tuple(r)) for name, r in spec["projects"]]  # type: ignore[attr-defined]
    return RootsConfig(
        source_roots=None if roots is None else tuple(roots),  # type: ignore[arg-type]
        projects=tuple(projects),
    )


def _head_layout(built: BuiltRepo, config: RootsConfig) -> Layout:
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        files = [e.path for e in snapshot.entries if e.kind is EntryKind.FILE]
    return build_layout(files, config)


@pytest.mark.parametrize(("name", "variant"), CASES)
def test_ir3_head_index_equals_the_fixture_table(
    repo: Callable[[str], BuiltRepo], name: str, variant: str
) -> None:
    spec: dict[str, object] = CATALOGUE[name].expected["layouts"][variant]  # type: ignore[index]
    layout = _head_layout(repo(name), _config(spec["config"]))  # type: ignore[arg-type]

    assert list(layout.shared_roots) == spec["roots"]
    assert {i.root: {n: p.value for n, p in i.modules} for i in layout.indexes} == spec["index"]
    for field in ("namespaces", "shadowed", "unimportable"):
        found = {
            i.root: [getattr(v, "value", v) for v in getattr(i, field)]
            for i in layout.indexes
            if getattr(i, field)
        }
        assert found == spec[field], field
    ambiguous = [(a.project, a.name, [c.value for c in a.candidates]) for a in layout.ambiguous]
    assert ambiguous == spec["ambiguous"]
    for path, order in spec.get("search", {}).items():  # type: ignore[attr-defined]
        assert list(layout.search_order(RepoPath(path))) == order
