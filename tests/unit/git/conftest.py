"""Every git-layer test runs with the host environment set, as cli.py does (ADR-0018)."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from prscope.git import runner


@pytest.fixture(autouse=True)
def git_host() -> Iterator[None]:
    runner.set_host(runner.Host.from_environment(os.environ))
    yield
    runner.set_host(runner.Host.from_environment(os.environ))
