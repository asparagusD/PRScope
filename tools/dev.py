#!/usr/bin/env python3
"""Tiny development task runner (standard library only).

Usage: python tools/dev.py <task> [args...]
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TASKS: dict[str, tuple[str, str]] = {
    "graph": ("tools/repo_graph/build.py", "regenerate docs/repo-graph/graph.json and REPO_MAP.md"),
    "graph-query": ("tools/repo_graph/query.py", "explain one file: graph-query <file>"),
    "graph-check": (
        "tools/repo_graph/check.py",
        "fail on a stale graph, a missing purpose or a forbidden edge",
    ),
    "static-only": (
        "tools/check_static_only.py",
        "fail on exec/eval/import tricks, shells, or misplaced subprocess, network or env",
    ),
}
VERIFY_ABOUT = "run every standard check in order, stopping at the first failure"
GOLDENS_ABOUT = "rewrite golden files deliberately: goldens --update <case>... (via uv run)"


def _verify_steps(uv: str) -> list[tuple[str, list[str]]]:
    """Each third-party tool runs from the locked dev environment through `uv run --locked`."""
    tool = [uv, "run", "--locked"]
    return [
        ("ruff check", [*tool, "ruff", "check"]),
        ("ruff format", [*tool, "ruff", "format", "--check"]),
        ("mypy", [*tool, "mypy"]),
        ("pytest", [*tool, "pytest", "-q"]),
        ("static-only", [sys.executable, str(ROOT / TASKS["static-only"][0])]),
        ("graph-check", [sys.executable, str(ROOT / TASKS["graph-check"][0])]),
    ]


def verify() -> int:
    uv = shutil.which("uv")
    if uv is None:
        print("verify FAIL: `uv` is not on PATH (https://docs.astral.sh/uv/)")
        return 2
    steps = _verify_steps(uv)
    for number, (name, command) in enumerate(steps, start=1):
        print(f"--- verify {number}/{len(steps)}: {name}", flush=True)
        code = subprocess.call(command, cwd=ROOT)
        print(f"verify {number}/{len(steps)}: {name} {'OK' if code == 0 else 'FAIL'}", flush=True)
        if code != 0:
            print(f"verify FAIL at step {number} ({name}), exit code {code}")
            return 1
    print(f"verify OK: {len(steps)} steps")
    return 0


def main(argv: list[str]) -> int:
    known = (*TASKS, "verify", "goldens")
    if not argv or argv[0] in ("-h", "--help", "help") or argv[0] not in known:
        print((__doc__ or "").strip())
        print("\nTasks:")
        for name, (_, about) in TASKS.items():
            print(f"  {name:<12} {about}")
        print(f"  {'verify':<12} {VERIFY_ABOUT}")
        print(f"  {'goldens':<12} {GOLDENS_ABOUT}")
        return 0 if argv and argv[0] in ("-h", "--help", "help") else 2
    if argv[0] == "verify":
        return verify()
    if argv[0] == "goldens":
        uv = shutil.which("uv")
        if uv is None:
            print("goldens FAIL: `uv` is not on PATH")
            return 2
        script = str(ROOT / "tools" / "goldens.py")
        return subprocess.call([uv, "run", "--locked", "python", script, *argv[1:]], cwd=ROOT)
    script, _ = TASKS[argv[0]]
    return subprocess.call([sys.executable, str(ROOT / script), *argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
