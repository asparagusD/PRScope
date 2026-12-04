"""SPEC §11 case 16 (TEST_STRATEGY §4): a 2,000-module repository analyses in under 20 s,
and two runs give byte-identical report.json.

G4 measured this with a scratch script (1.905 s and 1.874 s, BENCHMARKS "Blast radius");
this is the automated test. No `slow` marker: two runs take a few seconds here.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from prscope.pipeline import AnalyzeRequest, analyze
from prscope.reporting import report_json
from support.repo_builder import build, large_synthetic

BUDGET_SECONDS = 20.0  # SPEC §11.16


def test_two_thousand_modules_in_budget_and_byte_identical(tmp_path: Path) -> None:
    built = build(large_synthetic(2000, 1), tmp_path / "large")
    outputs: list[bytes] = []
    timings: list[float] = []
    for _ in range(2):
        start = time.perf_counter()
        outputs.append(
            report_json.write(analyze(AnalyzeRequest(built.path, built.base, built.head)))
        )
        timings.append(time.perf_counter() - start)
    assert outputs[0] == outputs[1]
    assert max(timings) < BUDGET_SECONDS, timings
    report = json.loads(outputs[0])
    assert report["status"] == "complete"
    assert report["stats"]["modules"] >= 2000
    assert report["affected"], "the changed low-layer module has dependents"
