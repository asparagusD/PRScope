"""`dev.py shots` runs the web screenshot harness with node, and says what is missing (C9.5)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_dev() -> ModuleType:
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location("dev_tasks_shots", TOOLS / "dev.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dev = _load_dev()


def test_shots_runs_the_harness_from_the_web_workspace() -> None:
    command, cwd = dev._shots_command("node", ["--only", "states"])
    assert command == ["node", str(dev.ROOT / "web" / "scripts" / "shots.mjs"), "--only", "states"]
    assert cwd == dev.ROOT / "web"


def test_shots_is_a_listed_task(capsys: pytest.CaptureFixture[str]) -> None:
    assert dev.main(["--help"]) == 0
    assert "shots" in capsys.readouterr().out


def test_shots_without_node_fails_with_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dev.shutil, "which", lambda _name: None)
    assert dev.shots([]) == 2
