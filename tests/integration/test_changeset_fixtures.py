"""Change-set semantics and structural findings on repositories built from git (C6.4)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.analysis.blast_radius import direct, transitive
from prscope.model.impact import FindingCode
from prscope.pipeline import blast_at
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


@pytest.mark.parametrize("name", ["init-packages-init-change", "syntax-error-hub"])
def test_dependents_match_the_catalogue(repo: Callable[[str], BuiltRepo], name: str) -> None:
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE[name].expected
    assert [a.path.value for a in direct(view.affected)] == expected["direct"]
    assert [a.path.value for a in transitive(view.affected)] == expected["transitive"]


def test_an_init_change_separates_import_and_package_init_dependents(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("init-packages-init-change")
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE["init-packages-init-change"].expected
    assert [a.path.value for a in view.affected if a.package_init_only] == expected[
        "package_init_only"
    ]
    (init,) = [f for f in view.findings if f.code is FindingCode.INIT_CHANGED]
    assert init.subject.value == "src/app/__init__.py"
    assert dict(init.evidence) == expected["init_changed"]


def test_a_syntax_error_in_a_hub_still_lists_its_dependents_labelled(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("syntax-error-hub")
    view = blast_at(built.path, built.base, built.head)
    (failed,) = [f for f in view.findings if f.code is FindingCode.PARSE_FAILED_IN_CHANGE]
    assert failed.subject.value == "src/hub.py"
    assert dict(failed.evidence) == CATALOGUE["syntax-error-hub"].expected["parse_failed"]
    assert all(a.origins == (failed.subject,) for a in view.affected)


def test_changed_tests_are_origins_but_never_affected_modules(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("fan-in")
    view = blast_at(built.path, built.base, built.head)
    assert all(not a.path.value.startswith("tests/") for a in view.affected)
    assert [a.path.value for a in view.test_dependents] == [
        "tests/test_auth.py",
        "tests/test_payments.py",
        "tests/test_users.py",
    ]
