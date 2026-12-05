"""`dev.py verify` runs the web workspace's checks unless CI's web job runs them (C9.1)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_dev() -> ModuleType:
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location("dev_tasks", TOOLS / "dev.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dev = _load_dev()


def test_web_step_runs_the_workspace_verify(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PRSCOPE_SKIP_WEB", raising=False)
    assert dev._web_step("npm") == (
        "web",
        ["npm", "--prefix", str(dev.ROOT / "web"), "run", "verify"],
    )


def test_web_step_is_skipped_only_by_the_exact_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRSCOPE_SKIP_WEB", "1")
    assert dev._web_step("npm") is None
    monkeypatch.setenv("PRSCOPE_SKIP_WEB", "true")
    assert dev._web_step("npm") is not None


def test_explorer_browser_needs_node(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dev.shutil, "which", lambda name: None)
    assert dev.explorer_browser() == 2


def test_verify_runs_the_browser_check_after_the_web_step() -> None:
    source = (TOOLS / "dev.py").read_text(encoding="utf-8")
    web = source.index("steps.append(web)")
    assert source.index('"explorer-browser",', web) > web
