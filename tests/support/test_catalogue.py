"""Every catalogue entry builds, and its expected changes are exactly what git reports."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.catalogue import CATALOGUE, CHAIN, FAN_IN
from support.repo_builder import BuiltRepo, git

KIND = {"A": "added", "M": "modified", "D": "deleted", "T": "type-changed", "R": "renamed"}


def _changes(built: BuiltRepo) -> list[tuple[str, str]]:
    """Independent of prscope.git: name-status records read by NUL, two paths for R."""
    out = git(built.path, "diff", "-M", "--name-status", "-z", built.base, built.head)
    fields = [f.decode("utf-8", "surrogateescape") for f in out.split(b"\0")][:-1]
    found, index = [], 0
    while index < len(fields):
        status = fields[index][0]
        index += 3 if status == "R" else 2
        found.append((fields[index - 1], KIND[status]))
    return sorted(found)


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_expected_changes_match_git(name: str, repo: Callable[[str], BuiltRepo]) -> None:
    expected = CATALOGUE[name].expected["changed"]
    assert isinstance(expected, list)
    assert _changes(repo(name)) == sorted(expected)


def test_repo_fixture_builds_each_entry_once(repo: Callable[[str], BuiltRepo]) -> None:
    assert repo("pair") is repo("pair")


def test_chain_is_the_spec_f3_example() -> None:
    sources = {p: c for p, c in CHAIN.base.items() if p.startswith(b"src/")}
    assert sorted(sources) == [
        b"src/admin.py",
        b"src/auth.py",
        b"src/main.py",
        b"src/payments.py",
        b"src/users.py",
    ]
    first_lines = {p: c.splitlines()[0] for p, c in sources.items() if isinstance(c, bytes)}
    assert first_lines[b"src/main.py"] == b"from users import get_user"
    assert first_lines[b"src/users.py"] == b"from auth import verify_token"
    assert first_lines[b"src/payments.py"] == b"from auth import require_login"
    assert first_lines[b"src/admin.py"] == b"import auth"


def test_fan_in_adds_the_spec_section_2_tests_and_notifications() -> None:
    assert set(FAN_IN.base) - set(CHAIN.base) == {
        b"src/notifications.py",
        b"tests/test_auth.py",
        b"tests/test_payments.py",
        b"tests/test_users.py",
    }
