#!/usr/bin/env python3
"""Time the parse stage on a generated repository (gate G2, docs/BENCHMARKS.md).

Usage: uv run python tools/bench_parse.py [--modules N] [--seed S] [--repeat R]

Builds large_synthetic(N, S) once. Then:
- parses the head snapshot R times, each with a fresh ParseCache, and prints the best time;
- parses it once more under tracemalloc, and prints the Python heap peak;
- parses a second snapshot of the same commit with that run's cache, and prints how many
  files it parsed (zero when the blob-keyed cache works).
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from prscope.analysis.parse_cache import ParseCache  # noqa: E402
from prscope.git import runner  # noqa: E402
from prscope.git.snapshot import Snapshot  # noqa: E402
from prscope.model.ids import Sha  # noqa: E402
from prscope.pipeline import parse_snapshot  # noqa: E402
from support.repo_builder import build, large_synthetic  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="bench_parse")
    parser.add_argument("--modules", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args(argv)
    runner.set_host(runner.Host.from_environment(os.environ))
    with tempfile.TemporaryDirectory(prefix="prscope-bench-") as scratch:
        built = build(large_synthetic(args.modules, args.seed), Path(scratch) / "r")
        repo, head = built.path, Sha(built.head)
        best = float("inf")
        for _ in range(args.repeat):
            start = time.perf_counter()
            with Snapshot.open(repo, head) as snapshot:
                stage = parse_snapshot(snapshot, ParseCache())
            best = min(best, time.perf_counter() - start)
        cache = ParseCache()
        tracemalloc.start()
        with Snapshot.open(repo, head) as snapshot:
            parse_snapshot(snapshot, cache)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        first_parses = cache.parses
        start = time.perf_counter()
        with Snapshot.open(repo, head) as snapshot:
            again = parse_snapshot(snapshot, cache)
        second = time.perf_counter() - start
        records = sum(len(outcome.imports) for _, outcome in stage.outcomes)
        print(
            f"modules={args.modules} files={stage.listed} parsed={stage.parsed} "
            f"records={records} distinct_blobs={first_parses}"
        )
        print(f"parse_head={best:.3f}s (best of {args.repeat}, snapshot open + read + parse)")
        print(f"heap_peak={peak / 2**20:.1f} MiB (tracemalloc, one run)")
        print(
            f"second_snapshot_parses={cache.parses - first_parses} "
            f"files={again.listed} time={second:.3f}s"
        )
        print(f"python={platform.python_version()} os={platform.platform()}")
        print(runner.git_version().text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
