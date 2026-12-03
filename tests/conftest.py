"""Shared test configuration (docs/architecture/TEST_STRATEGY.md §1 and §2).

The `repo` fixture builds a catalogue entry once per session: `repo("pair")`.

Hypothesis profiles:

- prscope-dev: fast and derandomized, so `python tools/dev.py verify` is repeatable.
- prscope-ci: the built-in "ci" profile (derandomized, no deadline, no database) with more
  examples. It is chosen when the CI environment variable is set, as Hypothesis itself does.

HYPOTHESIS_PROFILE overrides the choice. No example database is ever written.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator, Mapping

import pytest
from hypothesis import settings

from prscope.git import runner
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo, build

settings.register_profile(
    "prscope-dev",
    settings.get_profile("default"),
    max_examples=100,
    derandomize=True,
    database=None,
)
settings.register_profile("prscope-ci", settings.get_profile("ci"), max_examples=500)


def profile_name(environ: Mapping[str, str]) -> str:
    explicit = environ.get("HYPOTHESIS_PROFILE")
    if explicit:
        return explicit
    return "prscope-ci" if environ.get("CI") else "prscope-dev"


settings.load_profile(profile_name(os.environ))


@pytest.fixture(scope="session")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], BuiltRepo]:
    built: dict[str, BuiltRepo] = {}

    def get(name: str) -> BuiltRepo:
        if name not in built:
            built[name] = build(CATALOGUE[name], tmp_path_factory.mktemp(name) / "build")
        return built[name]

    return get


@pytest.fixture(autouse=True)
def git_host() -> Iterator[None]:
    """Every test runs with the git runner's host environment set, as cli.py does
    (ADR-0018), and leaves it set the same way."""
    runner.set_host(runner.Host.from_environment(os.environ))
    yield
    runner.set_host(runner.Host.from_environment(os.environ))
