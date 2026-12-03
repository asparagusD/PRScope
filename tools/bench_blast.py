#!/usr/bin/env python3
"""Time the analysis by stage up to the blast radius (gate G4, docs/BENCHMARKS.md).

Usage: uv run python tools/bench_blast.py [--modules N] [--seed S] [--repeat R]

Builds large_synthetic(N, S), whose head change is to pkg0/mod0.py, the module every later
module may import (a hub: its fan-in is printed). Prints the best of R runs of each stage:
- changes: both commits resolved, merge-base, changed files;
- snapshots and parse: both trees listed, the head parsed, the merge-base's changed files;
- index and graph: roots, module indexes with ghosts, every record resolved;
- blast radius: origins, traversal, split, changed dependencies;
- findings: no-longer-resolves, dropped-in-change, structural;
- report graph: the capped subgraph;
then the best of R runs of the whole of pipeline.analyze. It also times the traversal on a
5,000-node single cycle and blast_at on the cycle fixture. Timing is bench-only: the product
never reads a clock.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from prscope import pipeline  # noqa: E402
from prscope.analysis.blast_radius import dependents  # noqa: E402
from prscope.analysis.changeset import blast_radius, ghost_paths, structural_findings  # noqa: E402
from prscope.analysis.findings import dropped_in_change, no_longer_resolves  # noqa: E402
from prscope.analysis.parse_cache import ParseCache  # noqa: E402
from prscope.analysis.report_graph import report_graph  # noqa: E402
from prscope.analysis.roots import build_layout  # noqa: E402
from prscope.git import runner  # noqa: E402
from prscope.model.basis import Basis  # noqa: E402
from prscope.model.changes import Role  # noqa: E402
from prscope.model.graph import DepGraph, Edge, NodeInfo  # noqa: E402
from prscope.model.paths import RepoPath  # noqa: E402
from prscope.model.resolution import EdgeKind  # noqa: E402
from support.catalogue import CATALOGUE  # noqa: E402
from support.repo_builder import build, large_synthetic  # noqa: E402


def _best(repeat: int, run: Callable[[], object]) -> float:
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        run()
        best = min(best, time.perf_counter() - start)
    return best


def _cycle(n: int) -> DepGraph:
    names = [RepoPath(f"m{i:05}.py") for i in range(n)]
    nodes = [NodeInfo(p, (), Role.SOURCE, False, "parsed") for p in names]
    edges = [
        Edge(names[i], names[(i + 1) % n], EdgeKind.IMPORT, Basis.CONFIRMED, (), (1,))
        for i in range(n)
    ]
    return DepGraph.of(nodes, edges)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="bench_blast")
    parser.add_argument("--modules", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args(argv)
    runner.set_host(runner.Host.from_environment(os.environ))
    with tempfile.TemporaryDirectory(prefix="prscope-bench-") as scratch:
        built = build(large_synthetic(args.modules, args.seed), Path(scratch) / "r")
        request = pipeline.AnalyzeRequest(repo=built.path, base=built.base, head=built.head)
        found = pipeline.detect_changes(request)
        changes = found.changes
        assert changes is not None
        stage = pipeline._parse_head(built.path, changes, found.head, ParseCache())
        head_layout = build_layout(stage.head_files, ghosts=ghost_paths(changes.files))
        base_layout = build_layout(stage.base_files)
        result = pipeline._head_graph(stage.parsed, head_layout, stage.at_merge_base)
        radius = blast_radius(result.graph, changes.files)
        outcomes = dict(stage.parsed.outcomes)
        pairs = pipeline._merge_base_paths(changes, stage.at_merge_base)

        def findings() -> object:
            no_longer_resolves(result, outcomes, head_layout, base_layout, pairs)
            dropped_in_change(
                result,
                outcomes,
                dict(stage.base_parsed.outcomes),
                head_layout,
                base_layout,
                {p: pairs[p] for p in pipeline._changed_paths(changes) if p in pairs},
                {},
            )
            return structural_findings(changes.files, result.graph, radius, {})

        times = {
            "changes": _best(args.repeat, lambda: pipeline.detect_changes(request)),
            "snapshots_and_parse": _best(
                args.repeat,
                lambda: pipeline._parse_head(built.path, changes, found.head, ParseCache()),
            ),
            "index_and_graph": _best(
                args.repeat,
                lambda: pipeline._head_graph(
                    stage.parsed,
                    build_layout(stage.head_files, ghosts=ghost_paths(changes.files)),
                    stage.at_merge_base,
                ),
            ),
            "blast_radius": _best(args.repeat, lambda: blast_radius(result.graph, changes.files)),
            "findings": _best(args.repeat, findings),
            "report_graph": _best(
                args.repeat, lambda: report_graph(result.graph, radius.origins, radius.affected)
            ),
            "analysis_total": _best(args.repeat, lambda: pipeline.analyze(request)),
        }
        hub = radius.origins[0]
        print(
            f"modules={args.modules} changed={hub.value} fan_in={result.graph.fan_in(hub)} "
            f"affected={len(radius.affected)} "
            f"direct={sum(1 for a in radius.affected if a.hops == 1)} "
            f"max_hops={max((a.hops for a in radius.affected), default=0)} "
            f"edges={sum(len(e) for _, e in result.graph.forward)}"
        )
        for name, seconds in times.items():
            print(f"{name}={seconds:.3f}s (best of {args.repeat})")

        cycle = _cycle(5000)
        seconds = _best(args.repeat, lambda: dependents(cycle, [RepoPath("m00000.py")]))
        print(f"single_cycle_5000_dependents={seconds:.3f}s (best of {args.repeat})")
        small = build(CATALOGUE["cycle"], Path(scratch) / "cycle")
        seconds = _best(args.repeat, lambda: pipeline.blast_at(small.path, small.base, small.head))
        print(f"cycle_fixture_blast_at={seconds:.3f}s (best of {args.repeat})")
        print(f"python={platform.python_version()} os={platform.platform()}")
        print(runner.git_version().text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
