#!/usr/bin/env python3
"""Tiny development task runner (standard library only).

Usage: python tools/dev.py <task> [args...]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TASKS: dict[str, tuple[str, str]] = {
    "graph": ("tools/repo_graph/build.py", "regenerate docs/repo-graph/graph.json and REPO_MAP.md"),
    "graph-query": ("tools/repo_graph/query.py", "explain one file: graph-query <file>"),
    "graph-check": ("tools/repo_graph/check.py", "fail on a stale graph, a missing purpose or a forbidden edge"),
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help") or argv[0] not in TASKS:
        print(__doc__.strip())
        print("\nTasks:")
        for name, (_, about) in TASKS.items():
            print(f"  {name:<12} {about}")
        return 0 if argv and argv[0] in ("-h", "--help", "help") else 2
    script, _ = TASKS[argv[0]]
    return subprocess.call([sys.executable, str(ROOT / script), *argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
