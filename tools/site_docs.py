#!/usr/bin/env python3
"""Write web/site/src/generated/*.json: the site's configuration and command-line reference.

Usage: python tools/dev.py docs-data  (through `uv run`, so it reads the locked install)

- config.json: every `[tool.prscope]` and `[tool.prscope.risk]` key, from the key lists the
  loader itself builds (prscope.config CONFIG_KEYS, RISK_KEYS), with its default and range
  read from the policy objects. The words describing each key are written here; a key
  without words, or words for a key the loader does not read, fails.
- cli.json: every subcommand of `prscope` with its own `--help` text, run as a user runs it
  (`python -I -m prscope <command> --help`), at a fixed width and without colour.

tests/tools/test_site_docs.py regenerates both and compares them with the committed files,
so the docs cannot drift from the code.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from prscope.analysis.roots import DEFAULT_ROOTS
from prscope.config import CONFIG_KEYS, MAX_PROJECT_NAME, MAX_ROOTS, MAX_SATURATION, RISK_KEYS
from prscope.model.policy import (
    DEFAULT_INDEX,
    DEFAULT_INGEST,
    DEFAULT_RELATED,
    DEFAULT_RISK,
    DEFAULT_ROLES,
    FACTOR_NAMES,
    FLAG_NAMES,
    MAX_CONFTEST_TESTS,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "site" / "src" / "generated"
HELP_WIDTH = "88"

# What each key does, in the docs' words. Checked against the loader's key lists below.
ABOUT: dict[str, str] = {
    "source_roots": (
        "Directories that import names resolve against, in order. Unset: src is a root when "
        "it holds .py files and has no src/__init__.py, and the repository root is always last."
    ),
    "projects": (
        "Named groups of roots for a monorepo. A file's imports search its own project's "
        "roots first, then the shared roots, then the repository root; never another project's."
    ),
    "test_patterns": (
        "File-name patterns that make a file a test. A test is drawn as a square and listed "
        "under related tests, not counted as reach."
    ),
    "exclude": "Path patterns PRScope does not read at all.",
    "max_file_bytes": "A Python file larger than this is not parsed and is named as not analysed.",
    "max_conftest_tests": "The most tests listed under one changed conftest.py.",
    "risk": "The impact score's table: weights, saturation points and flag points.",
    "weights": (
        "The six factors' maximum points. All six, whole numbers, summing to exactly 100, or "
        "the whole table is refused and the defaults are kept."
    ),
    "direct_saturation": "Modules importing a changed file directly at which direct reach is full.",
    "reach_min_denominator": "The smallest population transitive reach is a share of.",
    "reach_saturation_percent": "The share of that population at which transitive reach is full.",
    "breadth_saturation": "Changed source modules at which change breadth is full.",
    "test_gap_saturation": (
        "Changed source modules with no importing test at which test gap is full."
    ),
    "flag_points": (
        "Points for each structural flag present, by name; the flags together give at most "
        f"{DEFAULT_RISK.flag_saturation}."
    ),
}


def _list(values: tuple[str, ...]) -> str:
    return ", ".join(values) if values else "none"


def _pairs(values: tuple[tuple[str, int], ...]) -> str:
    return ", ".join(f"{name} = {points}" for name, points in values)


def config_reference() -> dict[str, object]:
    """Every configurable key, with its table, default, range and words."""
    keys = {*CONFIG_KEYS, *RISK_KEYS}
    if set(ABOUT) != keys:
        missing, extra = sorted(keys - set(ABOUT)), sorted(set(ABOUT) - keys)
        raise SystemExit(f"site_docs: words missing for {missing}, words for unknown {extra}")
    saturation = f"whole number, 1 to {MAX_SATURATION:,}"
    top: dict[str, tuple[str, str, str]] = {
        "source_roots": (
            "list of directories",
            "unset" if DEFAULT_ROOTS.source_roots is None else _list(DEFAULT_ROOTS.source_roots),
            f"at most {MAX_ROOTS}; relative paths without .. or a backslash",
        ),
        "projects": (
            "list of { name, roots }",
            "none",
            f"at most {MAX_ROOTS}; a name of at most {MAX_PROJECT_NAME} characters",
        ),
        "test_patterns": (
            "list of patterns",
            _list(DEFAULT_ROLES.test_patterns),
            "non-empty strings",
        ),
        "exclude": ("list of patterns", _list(DEFAULT_INDEX.exclude), "non-empty strings"),
        "max_file_bytes": (
            "whole number",
            f"{DEFAULT_INGEST.max_file_bytes:,}",
            f"1 to {DEFAULT_INGEST.max_total_parse_bytes:,}",
        ),
        "max_conftest_tests": (
            "whole number",
            f"{DEFAULT_RELATED.max_conftest_tests:,}",
            f"1 to {MAX_CONFTEST_TESTS:,}",
        ),
        "risk": ("table", "the defaults below", "the keys below"),
    }
    risk: dict[str, tuple[str, str, str]] = {
        "weights": (
            "table of six factors",
            _pairs(DEFAULT_RISK.weights),
            f"{', '.join(FACTOR_NAMES)}; each 0 to 100, summing to 100",
        ),
        "direct_saturation": ("whole number", str(DEFAULT_RISK.direct_saturation), saturation),
        "reach_min_denominator": (
            "whole number",
            str(DEFAULT_RISK.reach_min_denominator),
            saturation,
        ),
        "reach_saturation_percent": (
            "whole number",
            str(DEFAULT_RISK.reach_saturation_percent),
            "1 to 100",
        ),
        "breadth_saturation": ("whole number", str(DEFAULT_RISK.breadth_saturation), saturation),
        "test_gap_saturation": ("whole number", str(DEFAULT_RISK.test_gap_saturation), saturation),
        "flag_points": (
            "table of flags",
            _pairs(DEFAULT_RISK.flag_points),
            f"{', '.join(FLAG_NAMES)}; each 0 to 100",
        ),
    }
    rows = [
        {
            "table": "tool.prscope",
            "key": key,
            "type": kind,
            "default": default,
            "allowed": allowed,
            "about": ABOUT[key],
        }
        for key, (kind, default, allowed) in sorted(top.items())
    ] + [
        {
            "table": "tool.prscope.risk",
            "key": key,
            "type": kind,
            "default": default,
            "allowed": allowed,
            "about": ABOUT[key],
        }
        for key, (kind, default, allowed) in sorted(risk.items())
    ]
    fixed = [
        {
            "name": "level thresholds",
            "value": f"Medium from {DEFAULT_RISK.medium_at}, High from {DEFAULT_RISK.high_at}",
        },
        {"name": "floor minimum", "value": str(DEFAULT_RISK.floor_minimum)},
        {"name": "structural flags cap", "value": str(DEFAULT_RISK.flag_saturation)},
        {"name": "factors", "value": ", ".join(FACTOR_NAMES)},
        {"name": "followed bases", "value": "confirmed, conditional"},
    ]
    return {"keys": rows, "fixed": fixed}


_COMMAND_LINE = re.compile(r"^ {4}([a-z][a-z-]*)(?:\s|$)")


def _help(*args: str) -> str:
    env = {**os.environ, "COLUMNS": HELP_WIDTH, "NO_COLOR": "1", "PYTHON_COLORS": "0"}
    env.pop("FORCE_COLOR", None)
    result = subprocess.run(
        [sys.executable, "-I", "-m", "prscope", *args, "--help"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
        cwd=ROOT,
    )
    return result.stdout.replace("\r\n", "\n")


def commands(top: str) -> list[str]:
    """The subcommand names, in the order `prscope --help` lists them."""
    lines = top.split("positional arguments:", 1)[1].split("\n\n", 1)[0].splitlines()
    return [m.group(1) for line in lines if (m := _COMMAND_LINE.match(line))]


def cli_reference() -> dict[str, object]:
    top = _help()
    names = commands(top)
    return {
        "usage": top,
        "commands": [{"name": name, "help": _help(name)} for name in names],
    }


def write() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for name, data in (("config", config_reference()), ("cli", cli_reference())):
        path = OUT / f"{name}.json"
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        written.append(path)
    return written


if __name__ == "__main__":
    for path in write():
        print(f"docs-data {path.relative_to(ROOT).as_posix()}: {path.stat().st_size} B")
