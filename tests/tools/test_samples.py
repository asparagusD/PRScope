"""web/samples/ holds exactly the reports tools/samples.py makes with the real CLI (C10.1).

The explorer is developed against these files, so they must be engine output, not hand edits.
One small sample is regenerated here and compared byte for byte; `dev.py samples` rewrites all.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "web" / "samples"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("samples_tool", ROOT / "tools" / "samples.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


samples = _load()


def test_the_committed_samples_are_exactly_the_tool_s_samples() -> None:
    committed = sorted(path.name for path in SAMPLES.iterdir())
    assert committed == sorted(f"{name}.json" for name in samples.NAMES)


def test_the_samples_cover_the_c10_brief() -> None:
    wanted = {
        "chain",
        "fan-in",
        "cycle",
        "deleted-module",
        "hostile-paths",
        "no-python-change",
        "syntax-error-hub",
        "large-synthetic-2000",
        # C10.7 content states: a test-only change, a cut graph, fifty findings.
        "prscope-tests-only",
        "large-synthetic-2600",
        "fifty-findings",
    }
    assert wanted <= set(samples.NAMES)
    assert any(name.startswith("prscope-") for name in samples.NAMES)


def test_history_samples_name_full_commit_ids() -> None:
    for base, head in samples.HISTORY.values():
        assert len(base) == len(head) == 40


def test_a_sample_is_what_the_cli_makes_today(tmp_path: Path) -> None:
    assert samples.produce("chain", tmp_path) == (SAMPLES / "chain.json").read_bytes()


def test_fifty_findings_is_fifty_dropped_imports() -> None:
    fixture = samples.FIXTURES["fifty-findings"]
    assert len(fixture.head) == 50
    assert all(b"import core" not in change.content for change in fixture.head)
