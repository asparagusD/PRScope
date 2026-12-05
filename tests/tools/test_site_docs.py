"""web/site/src/generated/ holds what tools/site_docs.py makes from the code (C11.2).

The site's configuration page and command-line reference are built from these files, so
they must match the loader and the CLI today. config.json is compared byte for byte. For
cli.json the commands and each command's options are compared: argparse's layout differs
between Python minors, and CI runs more than one.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
GENERATED = ROOT / "web" / "site" / "src" / "generated"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("site_docs_tool", ROOT / "tools" / "site_docs.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


site_docs = _load()
OPTION = re.compile(r"(?<![\w-])--?[a-z][a-z-]*")


def _options(text: str) -> set[str]:
    return set(OPTION.findall(text))


def test_config_json_is_what_the_loader_and_policy_give() -> None:
    committed = json.loads((GENERATED / "config.json").read_text(encoding="utf-8"))
    assert committed == site_docs.config_reference()


def test_every_configurable_key_is_documented_once() -> None:
    from prscope.config import CONFIG_KEYS, RISK_KEYS

    rows = site_docs.config_reference()["keys"]
    assert sorted(r["key"] for r in rows) == sorted({*CONFIG_KEYS, *RISK_KEYS})


def test_cli_json_has_every_command_and_its_options() -> None:
    committed = json.loads((GENERATED / "cli.json").read_text(encoding="utf-8"))
    today = site_docs.cli_reference()
    assert [c["name"] for c in committed["commands"]] == [c["name"] for c in today["commands"]]
    for old, new in zip(committed["commands"], today["commands"], strict=True):
        assert _options(old["help"]) == _options(new["help"]), old["name"]
    assert len(committed["commands"]) >= 10
