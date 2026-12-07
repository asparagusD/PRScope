"""The installed distribution matches pyproject.toml and declares no runtime requirement."""

from __future__ import annotations

import importlib.metadata
import tomllib
from pathlib import Path

import pytest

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


def test_the_version_is_written_only_in_pyproject() -> None:
    """C13.6: one source. The actions' .pth install reads it through the fallback
    (tests/test_install.py); an installed wheel through its metadata."""
    version = _project_table()["version"]
    src = PYPROJECT.parent / "src" / "prscope"
    holders = [
        path.relative_to(src).as_posix()
        for path in sorted(src.rglob("*.py"))
        if f'"{version}"' in path.read_text(encoding="utf-8")
    ]
    assert holders == []


def _tree(root: Path, pyproject: str | None) -> Path:
    here = root / "src" / "prscope" / "__init__.py"
    here.parent.mkdir(parents=True)
    here.write_text("", encoding="utf-8")
    if pyproject is not None:
        (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    return here.resolve()


def test_a_source_tree_reads_its_own_pyproject(tmp_path: Path) -> None:
    here = _tree(tmp_path, '[project]\nname = "prscope"\nversion = "9.8.7"\n')
    assert prscope._from_source_tree(here) == "9.8.7"


@pytest.mark.parametrize(
    "pyproject",
    [
        None,
        "not toml [",
        '[tool.x]\nname = "prscope"\n',
        '[project]\nname = "other"\nversion = "1"\n',
    ],
)
def test_a_vendored_copy_never_takes_another_projects_version(
    tmp_path: Path, pyproject: str | None
) -> None:
    """Second opinion, C13.6: a copy under someone else's tree neither crashes nor borrows."""
    here = _tree(tmp_path, pyproject)
    assert prscope._from_source_tree(here) is None
    assert prscope._from_metadata(here) is None  # the installed dist does not own this file


def test_the_version_is_read_lazily_and_unknown_attributes_fail() -> None:
    assert prscope.__version__ == _project_table()["version"]
    with pytest.raises(AttributeError):
        _ = prscope.no_such_name
