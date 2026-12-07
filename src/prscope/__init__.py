"""PRScope: static blast-radius analysis of a pull request's Python import graph.

The version has one source, ``[project].version`` in pyproject.toml (C13.6, ADR-0066); uv_build
needs it there as a literal. ``prscope.__version__`` is read on first use, never at import, so
the pure layers import with no I/O. It is taken from the code that is running:

1. the pyproject.toml beside ``src/`` when it names this project: a source checkout, and the
   actions, which run PRScope from their own pinned directory through a .pth file (ADR-0012);
2. else the installed distribution's metadata, only when that distribution owns this file
   (a wheel install), so another install of the name cannot lend its version;
3. else ``0+unknown`` (a vendored copy, a zipapp): never an import failure.
"""

from __future__ import annotations

import tomllib
from functools import cache
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

_NAME = "prscope"
UNKNOWN = "0+unknown"


def _from_source_tree(here: Path) -> str | None:
    pyproject = here.parents[2] / "pyproject.toml"
    try:
        with pyproject.open("rb") as handle:
            project = tomllib.load(handle).get("project")
    except (OSError, tomllib.TOMLDecodeError):
        return None
    if not isinstance(project, dict) or project.get("name") != _NAME:
        return None
    found = project.get("version")
    return found if isinstance(found, str) else None


def _from_metadata(here: Path) -> str | None:
    try:
        dist = distribution(_NAME)
    except PackageNotFoundError:
        return None
    try:
        owned = Path(str(dist.locate_file(f"{_NAME}/__init__.py"))).resolve() == here
    except OSError:
        return None
    return dist.version if owned else None


@cache
def _version() -> str:
    here = Path(__file__).resolve()
    return _from_source_tree(here) or _from_metadata(here) or UNKNOWN


def __getattr__(name: str) -> str:
    if name == "__version__":
        return _version()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
