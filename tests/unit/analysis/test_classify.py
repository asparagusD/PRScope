"""Role from the path alone (DATA_MODEL §2, SPEC §5 F4)."""

from __future__ import annotations

import pytest

from prscope.analysis.classify import role
from prscope.model.changes import Role
from prscope.model.paths import RepoPath
from prscope.model.policy import RolePolicy


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("src/auth.py", Role.SOURCE),
        ("auth.py", Role.SOURCE),
        ("src/test_utils_helpers.txt", Role.OTHER),
        ("README.md", Role.OTHER),
        ("test_auth.py", Role.TEST),
        ("src/auth_test.py", Role.TEST),
        ("tests/helpers.py", Role.TEST),
        ("pkg/test/data.py", Role.TEST),
        ("pkg/tests/sub/deep.py", Role.TEST),
        ("conftest.py", Role.TEST),
        ("src/api/conftest.py", Role.TEST),
        ("src/testing.py", Role.SOURCE),
        ("src/latest.py", Role.SOURCE),
        ("tests.py", Role.TEST),  # Django's startapp layout (ADR-0025)
        ("app/tests.py", Role.TEST),
        ("app/mytests.py", Role.SOURCE),
        ("app/tests_helpers.py", Role.SOURCE),
        ("app/Tests.py", Role.SOURCE),
        ("app/views_tests.py", Role.SOURCE),  # `*_tests.py` is not a default
        ("src/Test_auth.py", Role.SOURCE),  # patterns are case-sensitive
    ],
)
def test_default_patterns(path: str, expected: Role) -> None:
    assert role(RepoPath(path)) is expected


def test_configured_patterns() -> None:
    policy = RolePolicy(test_patterns=("spec/**", "check_*.py"))
    assert role(RepoPath("spec/a.py"), policy) is Role.TEST
    assert role(RepoPath("src/check_a.py"), policy) is Role.TEST
    assert role(RepoPath("tests/a.py"), policy) is Role.SOURCE


@pytest.mark.parametrize("bad", ["", "a/b/**", "**", "/**", "src/test_*.py"])
def test_patterns_are_globs_or_one_directory(bad: str) -> None:
    with pytest.raises(ValueError):
        RolePolicy(test_patterns=(bad,))
