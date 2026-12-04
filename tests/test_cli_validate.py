"""`prscope validate FILE` (A17): exit 0 when valid, 3 with one line per problem."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

GOLDEN = Path(__file__).resolve().parent / "golden" / "worked-example" / "report.json"


def _validate(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-m", "prscope", "validate", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def test_a_valid_report_exits_0(tmp_path: Path) -> None:
    done = _validate(tmp_path, str(GOLDEN))
    assert (done.returncode, done.stdout, done.stderr) == (0, "valid: report.json schema 1.1\n", "")


def test_an_invalid_report_lists_each_problem_and_exits_3(tmp_path: Path) -> None:
    report = json.loads(GOLDEN.read_bytes())
    report["affected"][0]["path\x1b[31m"] = 1  # a hostile key must not reach the terminal raw
    report["stats"]["direct"] = "3"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(report), encoding="utf-8")
    done = _validate(tmp_path, str(bad))
    assert done.returncode == 3  # an invalid report (ADR-0030, A17)
    lines = done.stdout.splitlines()
    assert "/affected/0/path\\x1b[31m: unknown-key: not a field of this object" in lines
    assert "/stats/direct: wrong-type: expected an integer" in lines
    assert lines[-1] == "invalid: 2 problem(s)" and "\x1b" not in done.stdout


def test_a_missing_file_is_a_usage_error(tmp_path: Path) -> None:
    done = _validate(tmp_path, str(tmp_path / "absent.json"))
    assert done.returncode == 2 and "cannot be read" in done.stderr
