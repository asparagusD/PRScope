#!/usr/bin/env python3
"""The end-to-end benchmark (C13.2, docs/BENCHMARKS.md, ARCHITECTURE §9).

Usage: python tools/dev.py bench [--sizes 100,1000,5000] [--repeat 5] [--json FILE]
                                 [--budget-seconds 10]

For each size it builds large_synthetic(size, 1), whose head change is to pkg0/mod0.py, a hub
every later module may import, and runs in a fresh child process (so each size's peak memory is
its own) what `prscope analyze --json --markdown --html` runs: pipeline.analyze, the report
writer and validator, and both renderers. One warm-up run, then the median of --repeat runs for
each stage and for the whole.

Stages are timed from outside: the pipeline's stage functions are wrapped with a timer in this
process only, and a stage called inside another timed stage counts once, for the outer one. No
product code reads a clock (HC4); timing lives in this tool alone.

Peak memory is the child's peak resident set (Linux: getrusage, KiB; Windows: the peak working
set from psapi) and, on Linux, the peak of its git children. Other platforms print "not
measured". --budget-seconds fails (exit 1) when the largest size's median end-to-end time is
over the budget: ARCHITECTURE §9 says 5,000 modules in under 10 s on ubuntu-latest.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

# The stages, in pipeline order, and the functions each one times (module, attribute).
STAGES: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("changes", (("pipeline", "detect_changes"), ("pipeline", "behind_base"))),
    ("snapshots and parse", (("pipeline", "_parse_head"),)),
    ("index and graph", (("pipeline", "build_layout"), ("pipeline", "_head_graph"))),
    ("blast radius", (("pipeline", "blast_radius"),)),
    (
        "findings",
        (
            ("pipeline", "no_longer_resolves"),
            ("pipeline", "dropped_in_change"),
            ("pipeline", "structural_findings"),
        ),
    ),
    ("test impact", (("pipeline", "related_tests"),)),
    ("score", (("pipeline", "measure"), ("pipeline", "score"))),
    ("report graph", (("pipeline", "report_graph"),)),
)
OUTPUTS = ("write and validate", "markdown", "html")


def _peak_memory() -> dict[str, int | None]:
    """Peak resident memory of this process (and of its git children on Linux), in bytes."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        psapi = ctypes.WinDLL("psapi")
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        ok = psapi.GetProcessMemoryInfo(
            kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        )
        return {"self": int(counters.PeakWorkingSetSize) if ok else None, "git": None}
    if sys.platform.startswith("linux"):
        import resource

        kib = 1024  # Linux reports ru_maxrss in KiB (checked: CPython resource.c, getrusage(2))
        own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * kib
        git = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * kib
        return {"self": own, "git": git}
    return {"self": None, "git": None}


def _child(size: int, repeat: int) -> dict[str, Any]:
    """Build the fixture, then time each stage over one warm-up and `repeat` measured runs."""
    from prscope import pipeline
    from prscope.git import runner
    from prscope.reporting import html, markdown, report_json, validate
    from prscope.reporting.view import from_json
    from support.repo_builder import build, large_synthetic

    runner.set_host(runner.Host.from_environment(os.environ))
    modules = {"pipeline": pipeline}
    spent: dict[str, float] = defaultdict(float)
    depth = 0

    def timed(stage: str, function: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(function)
        def run(*args: Any, **kwargs: Any) -> Any:
            nonlocal depth
            depth += 1
            start = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                depth -= 1
                if depth == 0:
                    spent[stage] += time.perf_counter() - start

        return run

    for stage, targets in STAGES:
        for module, name in targets:
            setattr(modules[module], name, timed(stage, getattr(modules[module], name)))

    with tempfile.TemporaryDirectory(prefix="prscope-bench-") as scratch:
        start = time.perf_counter()
        built = build(large_synthetic(size, 1), Path(scratch) / "r")
        build_seconds = time.perf_counter() - start
        request = pipeline.AnalyzeRequest(repo=built.path, base=built.base, head=built.head)
        runs: list[dict[str, float]] = []
        sizes: dict[str, int] = {}
        for attempt in range(repeat + 1):
            spent.clear()
            start = time.perf_counter()
            report = pipeline.analyze(request)
            analyzed = time.perf_counter()
            payload = report_json.write(report)
            checked = validate.check(payload)
            if checked.report is None:
                raise SystemExit("bench: the report failed its own validation")
            written = time.perf_counter()
            comment = markdown.render(from_json(checked.report))
            rendered = time.perf_counter()
            page = html.render(payload)
            done = time.perf_counter()
            if attempt == 0:  # the warm-up: kept for its sizes, not its times
                sizes = {
                    "report_json": len(payload),
                    "comment_utf8": len(comment.encode("utf-8")),
                    "explorer_html": len(page),
                }
                stats = report.stats
                affected = len(report.affected)
                continue
            row = dict(spent)
            row["analysis (pipeline.analyze)"] = analyzed - start
            row["write and validate"] = written - analyzed
            row["markdown"] = rendered - written
            row["html"] = done - rendered
            row["end to end"] = done - start
            runs.append(row)
    names = [stage for stage, _ in STAGES] + [
        "analysis (pipeline.analyze)",
        *OUTPUTS,
        "end to end",
    ]
    return {
        "modules": size,
        "python_files": stats.python_files,
        "affected": affected,
        "build_seconds": round(build_seconds, 3),
        "repeat": repeat,
        "median_seconds": {
            n: round(statistics.median(r.get(n, 0.0) for r in runs), 3) for n in names
        },
        "max_seconds": {n: round(max(r.get(n, 0.0) for r in runs), 3) for n in names},
        "peak_memory_bytes": _peak_memory(),
        "output_bytes": sizes,
    }


def _machine() -> dict[str, str]:
    from prscope import __version__
    from prscope.git import runner

    runner.set_host(runner.Host.from_environment(os.environ))
    commit = subprocess.run(
        ["git", "rev-parse", "--short=12", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    return {
        "prscope": __version__,
        "commit": commit or "unknown",
        "python": platform.python_version(),
        "git": runner.git_version().text,
        "os": platform.platform(),
        "cpus": str(os.cpu_count()),
        "runner": os.environ.get("ImageOS", "") + " " + os.environ.get("ImageVersion", ""),
    }


def _mib(value: int | None) -> str:
    return "not measured" if value is None else f"{value / 2**20:.1f} MiB"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="bench")
    parser.add_argument("--sizes", default="100,1000,5000")
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--budget-seconds", type=float, default=None)
    parser.add_argument("--child", type=int, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child is not None:
        print(json.dumps(_child(args.child, args.repeat)))
        return 0
    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    results = []
    for size in sizes:
        out = subprocess.run(
            [sys.executable, __file__, "--child", str(size), "--repeat", str(args.repeat)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if out.returncode != 0:
            sys.stderr.write(out.stderr)
            print(f"bench FAIL: the {size}-module run exited {out.returncode}")
            return 1
        results.append(json.loads(out.stdout.strip().splitlines()[-1]))
    machine = _machine()
    print("machine: " + ", ".join(f"{k} {v}" for k, v in machine.items() if v.strip()))
    for result in results:
        memory = result["peak_memory_bytes"]
        print(
            f"\n{result['modules']} modules ({result['python_files']} Python files, "
            f"{result['affected']} affected; fixture built in {result['build_seconds']} s); "
            f"median of {result['repeat']} after one warm-up:"
        )
        for name, seconds in result["median_seconds"].items():
            print(f"  {name:<28} {seconds:8.3f} s   (max {result['max_seconds'][name]:.3f})")
        print(f"  peak memory: PRScope {_mib(memory['self'])}, git {_mib(memory['git'])}")
        print("  outputs: " + ", ".join(f"{k} {v:,} B" for k, v in result["output_bytes"].items()))
    if args.json is not None:
        args.json.write_text(
            json.dumps({"machine": machine, "results": results}, indent=2) + "\n", "utf-8"
        )
    if args.budget_seconds is not None:
        largest = max(results, key=lambda r: r["modules"])
        total = largest["median_seconds"]["end to end"]
        verdict = "OK" if total < args.budget_seconds else "FAIL"
        print(
            f"\nbench {verdict}: {largest['modules']} modules end to end {total:.3f} s "
            f"(budget {args.budget_seconds:g} s)"
        )
        return 0 if verdict == "OK" else 1
    print("\nbench OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
