"""Every catalogue entry builds, and its expected changes are exactly what git reports."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.catalogue import CATALOGUE, CHAIN, FAN_IN
from support.repo_builder import BuiltRepo, git

KIND = {"A": "added", "M": "modified", "D": "deleted", "T": "type-changed"}


def _changes(built: BuiltRepo) -> list[tuple[str, str]]:
    out = git(built.path, "diff", "-M", "--name-status", "-z", built.base, built.head)
    fields = [f.decode() for f in out.split(b"\0") if f]
    return [(fields[i + 1], KIND[fields[i]]) for i in range(0, len(fields), 2)]


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_expected_changes_match_git(name: str, repo: Callable[[str], BuiltRepo]) -> None:
    assert _changes(repo(name)) == CATALOGUE[name].expected["changed"]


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
