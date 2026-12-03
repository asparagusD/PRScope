"""Deleted, renamed and type-changed modules against the merge-base (ADR-0007, SPEC §9, A6).

Each fixture is built as a real repository and run through ``pipeline.blast_at``: the
dependents, and the ``import-no-longer-resolves`` findings, equal the catalogue's.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.analysis.blast_radius import direct, transitive
from prscope.model.impact import Finding, FindingCode
from prscope.pipeline import blast_at
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo

FIXTURES = (
    "deleted-module",
    "deleted-module-symlink",
    "deleted-module-unused",
    "renamed-module",
    "renamed-module-updated",
    "renamed-module-same-name",
    "roots-moved",
    "dropped-import",
)


def _row(finding: Finding) -> tuple[object, ...]:
    evidence = dict(finding.evidence)
    row: tuple[object, ...] = (
        finding.subject.value,
        int(evidence["line"]),
        evidence["module"],
        evidence["target"],
    )
    return (*row, "roots_changed") if evidence.get("roots_changed") == "true" else row


@pytest.mark.parametrize("name", FIXTURES)
def test_dependents_and_findings_match_the_catalogue(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE[name].expected
    assert [a.path.value for a in direct(view.affected)] == expected["direct"]
    assert [a.path.value for a in transitive(view.affected)] == expected["transitive"]
    gone = [f for f in view.findings if f.code is FindingCode.IMPORT_NO_LONGER_RESOLVES]
    assert [_row(f) for f in gone] == expected["no_longer_resolves"]
    assert all(f.severity == "notice" for f in gone)
    dropped = [f for f in view.findings if f.code is FindingCode.IMPORT_DROPPED_IN_CHANGE]
    rows = [
        (f.subject.value, dict(f.evidence)["module"], dict(f.evidence)["target"]) for f in dropped
    ]
    assert rows == expected.get("dropped", [])
    assert all(f.severity == "info" for f in dropped)


def test_a_stale_importer_of_a_deleted_module_leads_back_to_its_ghost(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("renamed-module")
    view = blast_at(built.path, built.base, built.head)
    (admin,) = view.affected
    assert [p.value for p in admin.why] == ["src/admin.py", "src/auth.py"]
    assert [p.value for p in view.origins] == [
        "src/auth.py",  # the ghost of the old path
        "src/authentication.py",
        "src/users.py",
    ]


def test_an_unchanged_importer_of_a_moved_module_is_an_ordinary_dependent(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("renamed-module-same-name")
    (users,) = blast_at(built.path, built.base, built.head).affected
    assert [p.value for p in users.why] == ["src/users.py", "auth.py"]


def test_two_runs_give_equal_results(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("renamed-module")
    assert blast_at(built.path, built.base, built.head) == blast_at(
        built.path, built.base, built.head
    )
