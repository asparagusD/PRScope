#!/usr/bin/env python3
"""Time the git layer on a generated repository (gate G1, docs/BENCHMARKS.md).

Usage: uv run python tools/bench_snapshot.py [--modules N] [--seed S] [--repeat R]

Builds large_synthetic(N, S) once, then times, R times each, the changed-file listing,
the head tree listing, and reading every Python file through the snapshot's one batch
reader. Prints the best of R runs.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from prscope.analysis.classify import role  # noqa: E402
from prscope.git import runner  # noqa: E402
from prscope.git.changes import changed_files  # noqa: E402
from prscope.git.snapshot import Snapshot  # noqa: E402
from prscope.model.ids import Sha  # noqa: E402
from prscope.model.policy import IngestPolicy  # noqa: E402
from support.repo_builder import build, large_synthetic  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="bench_snapshot")
    parser.add_argument("--modules", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args(argv)
    runner.set_host(runner.Host.from_environment(os.environ))
    with tempfile.TemporaryDirectory(prefix="prscope-bench-") as scratch:
        built = build(large_synthetic(args.modules, args.seed), Path(scratch) / "r")
        repo, base, head = built.path, Sha(built.base), Sha(built.head)
        best = {"changes": float("inf"), "listing": float("inf"), "read_all": float("inf")}
        files = total = 0
        for _ in range(args.repeat):
            start = time.perf_counter()
            changed_files(base, head, cwd=repo, role_of=role)
            best["changes"] = min(best["changes"], time.perf_counter() - start)
            start = time.perf_counter()
            snapshot = Snapshot.open(repo, head, IngestPolicy())
            entries = list(snapshot.python_files())
            best["listing"] = min(best["listing"], time.perf_counter() - start)
            start = time.perf_counter()
            with snapshot:
                contents = [snapshot.read(entry) for entry in entries]
                reads = snapshot.reads
            best["read_all"] = min(best["read_all"], time.perf_counter() - start)
            files, total = len(entries), sum(len(c) for c in contents if isinstance(c, bytes))
        print(f"modules={args.modules} python_files={files} bytes={total} reads={reads}")
        for name, seconds in best.items():
            print(f"{name}={seconds:.3f}s (best of {args.repeat})")
        print(f"python={platform.python_version()} os={platform.platform()}")
        print(runner.git_version().text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
