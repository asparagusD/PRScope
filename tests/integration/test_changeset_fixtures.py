"""Change-set semantics and structural findings on repositories built from git (C6.4)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from prscope.analysis.blast_radius import direct, transitive
from prscope.model.impact import FindingCode
from prscope.model.risk import FactorId
from prscope.pipeline import BlastView, blast_at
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


def _impact_rows(view: BlastView) -> list[tuple[object, ...]]:
    return [
        (
            t.path.value,
            t.relation.value,
            t.subject.value,
            t.via.value if t.via else None,
            t.basis.label,
            t.hops,
        )
        for t in view.tests.relations
    ]


@pytest.mark.parametrize("name", ["tests-importing"])
def test_import_confirmed_test_impact_from_git(repo: Callable[[str], BuiltRepo], name: str) -> None:
    # SPEC §11 case 15, ADR-0008: direct, public-API, in-function, type-checking-only and
    # helper-module imports; the changed test file and the import-less test are not listed.
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    assert _impact_rows(view) == CATALOGUE[name].expected["test_impact"]


def test_spec_section_2_tests_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("fan-in")
    view = blast_at(built.path, built.base, built.head)
    assert _impact_rows(view) == [
        ("tests/test_auth.py", "imports-changed", "src/auth.py", None, "confirmed", 1),
        ("tests/test_payments.py", "imports-affected", "src/auth.py", "src/payments.py",
         "confirmed", 2),
        ("tests/test_users.py", "imports-affected", "src/auth.py", "src/users.py",
         "confirmed", 2),
    ]  # fmt: skip


def test_spec_section_2_untested_list_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    # SPEC §5 F4: the modules with no related test are exactly admin.py and main.py.
    built = repo("fan-in")
    view = blast_at(built.path, built.base, built.head)
    assert [p.value for p in view.tests.no_related_test] == ["src/admin.py", "src/main.py"]
    assert view.tests.no_importing_test == ()


def test_tests_importing_has_no_unmapped_module(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("tests-importing")
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE["tests-importing"].expected["no_importing_test"]
    assert [u.path.value for u in view.tests.no_importing_test] == expected


def test_a_changed_conftest_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("conftest-scope")
    view = blast_at(built.path, built.base, built.head)
    rows = [
        (s.conftest.value, s.directory, s.count, [t.value for t in s.tests])
        for s in view.tests.conftest
    ]
    assert rows == CATALOGUE["conftest-scope"].expected["conftest"]
    assert view.affected == () and view.tests.relations == ()


@pytest.mark.parametrize("name", ["init-packages-init-change", "init-packages-version-bump"])
def test_raw_factors_of_an_init_change_from_git(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    # ADR-0016 end to end: the merge-base and head bytes of the changed __init__ decide.
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE[name].expected
    wanted = expected["raw"]
    assert isinstance(wanted, dict)
    raw = {f.id.value: f.raw for f in view.factors.factors if f.id.value in wanted}
    assert raw == wanted
    assert list(view.factors.get(FactorId.STRUCTURAL_FLAGS).subjects) == expected["flags"]


def test_spec_section_2_raw_factors_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    # RISK_MODEL R0 and the DATA_MODEL §11 cross-check (auth modified, notifications
    # deleted while admin still imports it).
    r0 = blast_at(*_built(repo("fan-in"))).factors
    assert [f.raw for f in r0.factors] == [3, 4, 5, 1, 0, 0]
    cross = blast_at(*_built(repo("worked-example"))).factors
    assert [f.raw for f in cross.factors] == [3, 4, 5, 2, 0, 8]
    assert dict(cross.get(FactorId.TRANSITIVE_REACH).inputs)["population"] == 6


def _built(built: BuiltRepo) -> tuple[Path, str, str]:
    return built.path, built.base, built.head


@pytest.mark.parametrize(
    ("name", "total", "level", "applied"),
    [
        ("fan-in", 33, "medium", []),  # RISK_MODEL R0
        ("worked-example", 43, "medium", ["import-no-longer-resolves"]),  # DATA_MODEL §11
        # 8 + 4 + 15 + 2 + 0 + 8: the floor applies and does not lift it.
        ("deleted-module", 37, "medium", ["import-no-longer-resolves"]),
        # Inert: the 2 package-init-only dependents are not counted; 4 + 2 + 9 + 2 + 5 + 5.
        ("init-packages-version-bump", 27, "low", []),
    ],
)
def test_the_score_from_git(
    repo: Callable[[str], BuiltRepo], name: str, total: int, level: str, applied: list[str]
) -> None:
    risk = blast_at(*_built(repo(name))).risk
    assert (risk.score, risk.level) == (total, level)
    assert [f.id.value for f in risk.floors if f.applied] == applied
    assert risk.pre_floor == sum(f.points for f in risk.factors)


def test_no_python_source_change_from_git(repo: Callable[[str], BuiltRepo]) -> None:
    risk = blast_at(*_built(repo("no-python-change"))).risk
    assert (risk.score, risk.level, risk.note) == (0, "low", "no-python-source-change")
