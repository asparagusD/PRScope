"""The installed distribution matches pyproject.toml and declares no runtime requirement."""

from __future__ import annotations

import importlib.metadata
import tomllib
from pathlib import Path

import prscope

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def _project_table() -> dict[str, object]:
    with PYPROJECT.open("rb") as handle:
        table = tomllib.load(handle)["project"]
    assert isinstance(table, dict)
    return table


def test_package_imports_with_a_version() -> None:
    assert isinstance(prscope.__version__, str)


def test_version_matches_pyproject_and_metadata() -> None:
    expected = _project_table()["version"]
    assert prscope.__version__ == expected
    assert importlib.metadata.version("prscope") == expected


def test_distribution_declares_no_runtime_requirement() -> None:
    assert importlib.metadata.requires("prscope") in (None, [])
    assert _project_table()["dependencies"] == []


def test_console_script_points_at_cli_main() -> None:
    scripts = importlib.metadata.entry_points(group="console_scripts")
    (entry,) = [ep for ep in scripts if ep.name == "prscope"]
    assert entry.value == "prscope.cli:main"
    assert callable(entry.load())
