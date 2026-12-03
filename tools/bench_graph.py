#!/usr/bin/env python3
"""Time the graph stage on a generated repository (gate G3, docs/BENCHMARKS.md).

Usage: uv run python tools/bench_graph.py [--modules N] [--seed S] [--repeat R]

Builds large_synthetic(N, S) once, parses its head snapshot once, then prints the best of R
runs of:
- index: build_layout over the head tree (roots and every root's module index);
- resolve and build: build_graph (every record resolved, edges merged, nodes);
then the Python heap peak (tracemalloc) of one index-plus-build run, and the best of R runs
of the whole analysis so far (pipeline.analyze: commits, changes, both snapshots, parse,
index, graph), which is what the ARCHITECTURE §9 budget covers.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from prscope.analysis.graph import build_graph  # noqa: E402
from prscope.analysis.parse_cache import ParseCache  # noqa: E402
from prscope.analysis.roots import build_layout  # noqa: E402
from prscope.git import runner  # noqa: E402
from prscope.git.snapshot import EntryKind, Snapshot  # noqa: E402
from prscope.model.ids import Sha  # noqa: E402
from prscope.pipeline import AnalyzeRequest, analyze, parse_snapshot  # noqa: E402
from support.repo_builder import build, large_synthetic  # noqa: E402


def _best(repeat: int, run: Callable[[], object]) -> float:
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        run()
        best = min(best, time.perf_counter() - start)
    return best


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="bench_graph")
    parser.add_argument("--modules", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args(argv)
    runner.set_host(runner.Host.from_environment(os.environ))
    with tempfile.TemporaryDirectory(prefix="prscope-bench-") as scratch:
        built = build(large_synthetic(args.modules, args.seed), Path(scratch) / "r")
        repo, head = built.path, Sha(built.head)
        with Snapshot.open(repo, head) as snapshot:
            files = [e.path for e in snapshot.entries if e.kind is EntryKind.FILE]
            parsed = parse_snapshot(snapshot, ParseCache())
        python = [p for p, _ in parsed.outcomes] + list(parsed.skipped_paths)
        outcomes = dict(parsed.outcomes)
        layout = build_layout(files)

        index = _best(args.repeat, lambda: build_layout(files))
        resolve = _best(args.repeat, lambda: build_graph(python, outcomes, layout))
        tracemalloc.start()
        result = build_graph(python, outcomes, build_layout(files))
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        request = AnalyzeRequest(repo=repo, base=built.base, head=built.head)
        total = _best(args.repeat, lambda: analyze(request))

        graph = result.graph
        edges = sum(len(edges) for _, edges in graph.forward)
        print(
            f"modules={args.modules} files={len(python)} nodes={len(graph.nodes)} "
            f"edges={edges} cycles={len(graph.components())} unresolved={len(result.unresolved)}"
        )
        print(f"index={index:.3f}s resolve_and_build={resolve:.3f}s (best of {args.repeat})")
        print(f"heap_peak={peak / 2**20:.1f} MiB (tracemalloc, one index and build)")
        print(f"analysis_total={total:.3f}s (pipeline.analyze, best of {args.repeat})")
        print(f"python={platform.python_version()} os={platform.platform()}")
        print(runner.git_version().text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
