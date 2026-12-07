"""tools/bench.py measures what it says (C13.2): every stage, the outputs and peak memory.

It runs as a subprocess: its timers wrap the pipeline's stage functions in the process that
measures, which must never be this test process.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "tools" / "bench.py"
STAGES = (
    "changes",
    "snapshots and parse",
    "index and graph",
    "blast radius",
    "findings",
    "test impact",
    "score",
    "report graph",
)


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BENCH), *args], cwd=ROOT, capture_output=True, text=True, check=False
    )


def test_a_child_run_times_every_stage_and_its_outputs() -> None:
    out = _run("--child", "30", "--repeat", "1")
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["modules"] == 30
    assert result["affected"] == 29  # the hub reaches every other module
    median = result["median_seconds"]
    for name in (*STAGES, "analysis (pipeline.analyze)", "write and validate", "end to end"):
        assert median[name] >= 0, name
    staged = sum(median[name] for name in STAGES)
    # A stage counts once even when it calls another timed function, so the stages never add
    # up to more than the whole analysis (rounding aside).
    assert staged <= median["analysis (pipeline.analyze)"] + 0.005
    assert median["end to end"] >= median["analysis (pipeline.analyze)"]
    assert all(size > 0 for size in result["output_bytes"].values())
    if sys.platform == "win32" or sys.platform.startswith("linux"):
        assert result["peak_memory_bytes"]["self"] > 0


def test_the_budget_fails_the_run_when_it_is_exceeded() -> None:
    out = _run("--sizes", "20", "--repeat", "1", "--budget-seconds", "0.000001")
    assert out.returncode == 1
    assert "bench FAIL: 20 modules end to end" in out.stdout
