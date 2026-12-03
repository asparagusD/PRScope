"""The Hypothesis profiles are registered as TEST_STRATEGY §1 says, and one is always loaded."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import profile_name


def test_profile_choice() -> None:
    assert profile_name({}) == "prscope-dev"
    assert profile_name({"CI": "true"}) == "prscope-ci"
    assert profile_name({"CI": "true", "HYPOTHESIS_PROFILE": "prscope-dev"}) == "prscope-dev"


def test_dev_profile_is_fast_and_repeatable() -> None:
    dev = settings.get_profile("prscope-dev")
    assert dev.max_examples == 100
    assert dev.derandomize is True
    assert dev.database is None


def test_ci_profile_extends_the_builtin_ci_profile() -> None:
    ci = settings.get_profile("prscope-ci")
    assert ci.max_examples == 500
    assert ci.derandomize is True
    assert ci.deadline is None
    assert ci.database is None


def test_the_loaded_profile_is_derandomized_without_a_database() -> None:
    assert settings().derandomize is True
    assert settings().database is None


@given(st.integers())
def test_a_property_runs_under_the_loaded_profile(value: int) -> None:
    assert value == value
