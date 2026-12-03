"""`prscope explain-risk`: the C7 debug ladder, configuration -> raw values -> normalised
fractions -> points -> floors -> band, from the real CLI (RISK_MODEL §2-§4, P5)."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from support.repo_builder import BuiltRepo


def _explain(built: BuiltRepo, *extra: str) -> subprocess.CompletedProcess[str]:
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    return subprocess.run(
        [sys.executable, "-I", "-m", "prscope", "explain-risk", *refs, *extra],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )


def _lines(text: str) -> list[str]:
    """Each line with its runs of spaces collapsed: the test checks content, not padding."""
    return [" ".join(line.split()) for line in text.splitlines()]


def test_r0_ladder(repo: Callable[[str], BuiltRepo]) -> None:
    result = _explain(repo("fan-in"))
    assert (result.returncode, result.stderr) == (0, "")
    out = result.stdout
    assert out.startswith("Potential change impact: MEDIUM (33/100)\n")
    assert "Configuration: merge-base:pyproject.toml; roots: src, ." in out
    assert "direct_reach 2/6 333/1000 25 x 2 // 6 = 8" in _lines(out)
    assert "hub_position 5/5 1000/1000 15 x 5 // 5 = 15" in _lines(out)
    assert "transitive_reach 400/1000 400/1000 20 x 400 // 1000 = 8" in _lines(out)
    assert "structural_flags 0 (none)" in _lines(out)
    assert all(line == line.rstrip() for line in out.splitlines())
    assert "Pre-floor total: 8 + 8 + 15 + 2 + 0 + 0 = 33" in out
    assert "  import-no-longer-resolves: not applied (minimum 30, medium)" in out
    assert "33 -> medium (low below 30, medium from 30, high from 60)" in out
    assert "hub module: src/auth.py" in out


def test_a_floor_is_shown_applied(repo: Callable[[str], BuiltRepo]) -> None:
    out = _explain(repo("deleted-module")).stdout
    assert "  import-no-longer-resolves: applied (minimum 30, medium)" in out
    assert "37 -> medium" in out


def test_a_local_config_is_used_and_named(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    local = tmp_path / "local.toml"
    local.write_bytes(
        b"[tool.prscope.risk.weights]\ndirect_reach = 40\ntransitive_reach = 10\n"
        b"hub_position = 10\nchange_breadth = 10\ntest_gap = 15\nstructural_flags = 15\n"
    )
    out = _explain(repo("fan-in"), "--config", str(local)).stdout
    assert "Configuration: cli; roots: src, ." in out
    assert "direct_reach 2/6 333/1000 40 x 2 // 6 = 13" in _lines(out)


def test_no_python_source_change(repo: Callable[[str], BuiltRepo]) -> None:
    out = _explain(repo("no-python-change")).stdout
    assert out.startswith("Potential change impact: LOW (0/100)\n")
    assert "No Python source module changed; no impact was scored." in out
