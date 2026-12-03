"""dead_rules: a rule counts as dead only once its own top-level directory has files."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace

TOOL_DIR = Path(__file__).resolve().parents[2] / "tools" / "repo_graph"


def _load_check() -> ModuleType:
    sys.path.insert(0, str(TOOL_DIR))
    spec = importlib.util.spec_from_file_location("repo_graph_check", TOOL_DIR / "check.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load_check()

WEB_RULE = {"name": "plot", "from": ["web/src/plot/**"]}
SRC_RULE = {"name": "model", "from": ["src/prscope/model/**"]}
ANY_RULE = {"name": "react", "from": ["**"]}


def _dead(files: list[str], rules: Sequence[Mapping[str, object]]) -> list[str]:
    return list(check.dead_rules(SimpleNamespace(members=files), rules))


def test_web_rule_is_not_dead_before_web_exists() -> None:
    files = ["src/prscope/__init__.py", "src/prscope/model/__init__.py", "README.md"]
    assert _dead(files, [WEB_RULE, SRC_RULE, ANY_RULE]) == []


def test_web_rule_is_dead_once_web_exists_without_a_match() -> None:
    files = ["src/prscope/model/__init__.py", "web/package.json"]
    assert _dead(files, [WEB_RULE]) == ["rule matches no file: plot (from ['web/src/plot/**'])"]


def test_src_rule_is_dead_once_src_exists_without_a_match() -> None:
    files = ["src/prscope/__init__.py"]
    assert _dead(files, [SRC_RULE]) == [
        "rule matches no file: model (from ['src/prscope/model/**'])"
    ]


def test_nothing_is_dead_in_an_empty_repository() -> None:
    assert _dead(["README.md"], [WEB_RULE, SRC_RULE]) == []


def test_vendored_folder_keys_are_ignored() -> None:
    assert _dead(["web/**"], [WEB_RULE]) == []
