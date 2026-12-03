# ruff: noqa: E501  (the worked-example table keeps one record per line)
"""Gate G2 (TEST_STRATEGY §5, C4.G): the parser never throws and never executes.

Each test is one gate condition. The property tests are in tests/property/test_parse.py,
and the static-only scan's own tests are in tests/tools/test_check_static_only.py.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import textwrap
from collections.abc import Callable
from pathlib import Path

import pytest

from prscope.analysis.imports import extract_imports
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.parser import parse_module
from prscope.git.snapshot import Snapshot
from prscope.model.diagnostics import Code
from prscope.model.ids import Sha
from prscope.pipeline import AnalyzeRequest, analyze, parse_snapshot
from support.catalogue import CATALOGUE, TRIPWIRE_ENV, TRIPWIRE_SENTINEL
from support.goldens import TIMEOUT_SECONDS, cli
from support.repo_builder import BuiltRepo, build, large_synthetic

# --- the tripwire (THREAT_MODEL T1, T2) ---------------------------------------------------

CHILD = """
import json, os, sys
from prscope.cli import main
out, repo, base, head = sys.argv[1:5]
report = os.path.join(os.path.dirname(out), "report.json")
code = main(["analyze", "--repo", repo, "--base", base, "--head", head, "--json", report])
files = sorted({getattr(m, "__file__", None) or "" for m in list(sys.modules.values())})
with open(out, "w", encoding="utf-8") as handle:
    json.dump({"code": code, "files": files, "path": sys.path, "names": sorted(sys.modules)}, handle)
"""


def _checkout(built: BuiltRepo, where: Path) -> Path:
    """A working tree of the head, as actions/checkout leaves it (plain git: the builder's
    helper drives bare repositories only)."""
    for command in (
        ["git", "clone", "-q", "--no-checkout", str(built.path), str(where)],
        ["git", "-C", str(where), "-c", "core.autocrlf=false", "checkout", "-q", built.head],
    ):
        subprocess.run(command, capture_output=True, timeout=TIMEOUT_SECONDS, check=True)
    return where


def test_tripwire_code_is_never_imported_or_run(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("tripwire")
    checkout = _checkout(built, tmp_path / "checkout")
    assert (checkout / "prscope" / "__init__.py").is_file()  # the trap is really there
    sentinels = tmp_path / "sentinels"
    sentinels.mkdir()
    out = tmp_path / "result" / "modules.json"
    out.parent.mkdir()
    env = {**os.environ, TRIPWIRE_ENV: str(sentinels)}
    # Run from inside the checkout, with the checkout as --repo: the worst case for A19.
    proc = subprocess.run(
        [sys.executable, "-I", "-c", CHILD, str(out), str(checkout), built.base, built.head],
        cwd=checkout,
        env=env,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    assert (proc.returncode, proc.stderr) == (0, b"")
    seen = json.loads(out.read_text(encoding="utf-8"))
    assert seen["code"] == 0
    roots = [os.path.normcase(str(p)) for p in (checkout, built.path, sentinels)]
    loaded = [os.path.normcase(f) for f in seen["files"] if f]
    assert [f for f in loaded if any(f.startswith(root) for root in roots)] == []
    assert "" not in seen["path"] and os.path.normcase(str(checkout)) not in map(
        os.path.normcase, seen["path"]
    )
    for name in ("prscope_tripwire_payload", "app", "app.payload", "conftest", "setup"):
        assert name not in seen["names"]
    report = json.loads((out.parent / "report.json").read_text(encoding="utf-8"))
    assert report["stats"]["parsed"] == report["stats"]["python_files"] == 11
    for where in (sentinels, checkout, tmp_path):
        assert not (where / TRIPWIRE_SENTINEL).exists()
    # The CLI as the action runs it, from the checkout: same result.
    result = subprocess.run(
        [sys.executable, "-I", "-m", "prscope", "analyze", "--repo", str(checkout),
         "--base", built.base, "--head", built.head, "--json", str(tmp_path / "r2.json")],
        cwd=checkout, env=env, capture_output=True, timeout=TIMEOUT_SECONDS, check=False,
    )  # fmt: skip
    assert (result.returncode, result.stderr) == (0, b"")
    assert not (checkout / TRIPWIRE_SENTINEL).exists()
    assert not (sentinels / TRIPWIRE_SENTINEL).exists()


# --- no analysed content in any output (static-only 9) -------------------------------------

CANARIES = {
    "hostile-content": [b"((((((((", b"########", b"\xe9t\xe9", "été".encode(), b"name = "],
    "syntax-error": [b"A module with a typo", b"def broken(", b"return 1", b"y = 2",
                     b"ValueError, TypeError", b"def helper"],
    "tripwire": [b"TRIPWIRE_FIRED", b"analysed code was executed", b"write_text"],
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(CANARIES))
def test_no_analysed_content_reaches_any_output(
    name: str, repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo(name)
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    runs = [cli(tmp_path, "analyze", *refs, "--json", "r.json", "--markdown", "c.md")]
    files = [(tmp_path / "r.json").read_bytes(), (tmp_path / "c.md").read_bytes()]
    for args in (["analyze", *refs], ["changes", *refs], ["changes", *refs, "--json"]):
        runs.append(cli(tmp_path, *args))
    for path in sorted(CATALOGUE[name].base):
        if path.endswith(b".py"):
            for extra in ([], ["--json"]):
                runs.append(cli(tmp_path, "imports", path.decode(), "--repo", str(built.path),
                                "--at", built.head, *extra))  # fmt: skip
    assert [run.returncode for run in runs] == [0] * len(runs)
    assert [run.stderr for run in runs] == [b""] * len(runs)
    for output in files + [run.stdout for run in runs]:
        for canary in CANARIES[name]:
            assert canary not in output, (name, canary)


# --- ImportRecords for every IMPORT_RESOLUTION worked example ------------------------------

# (example, source) -> (form, module, names, level, line, context, package), one per record.
EXAMPLES: list[tuple[str, str, list[tuple[object, ...]]]] = [
    ("E1", "from auth import verify_token", [("from", "auth", ("verify_token",), 0, 1, "top-level", None)]),
    ("E2", "import a.b.c as abc", [("import", "a.b.c", (), 0, 1, "top-level", None)]),
    ("E3", "from app.services import (payment as pay, DEFAULT_TIMEOUT)",
     [("from", "app.services", ("payment", "DEFAULT_TIMEOUT"), 0, 1, "top-level", None)]),
    ("E4", "from app.models import *", [("star", "app.models", (), 0, 1, "top-level", None)]),
    ("E5", "from .database import get_connection",
     [("from", "database", ("get_connection",), 1, 1, "top-level", None)]),
    ("E6", "from ..services.payment import process_payment",
     [("from", "services.payment", ("process_payment",), 2, 1, "top-level", None)]),
    ("E7", "from . import users", [("from", None, ("users",), 1, 1, "top-level", None)]),
    ("E8", "from .. import config", [("from", None, ("config",), 2, 1, "top-level", None)]),
    ("E9a", "from ... import y", [("from", None, ("y",), 3, 1, "top-level", None)]),
    ("E9b", "from . import helpers", [("from", None, ("helpers",), 1, 1, "top-level", None)]),
    ("E10", "import ns.mod\nfrom ns import plugin",
     [("import", "ns.mod", (), 0, 1, "top-level", None), ("from", "ns", ("plugin",), 0, 2, "top-level", None)]),
    ("E11", "import os\nimport requests\nimport numpy as np\nfrom utils import requests as http",
     [("import", "os", (), 0, 1, "top-level", None), ("import", "requests", (), 0, 2, "top-level", None),
      ("import", "numpy", (), 0, 3, "top-level", None), ("from", "utils", ("requests",), 0, 4, "top-level", None)]),
    ("E12", "import logging", [("import", "logging", (), 0, 1, "top-level", None)]),
    ("E13", "from app.missing import x\nimport app.b.c",
     [("from", "app.missing", ("x",), 0, 1, "top-level", None), ("import", "app.b.c", (), 0, 2, "top-level", None)]),
    ("E14", "import utils", [("import", "utils", (), 0, 1, "top-level", None)]),
    ("E15", "from typing import TYPE_CHECKING\nimport fmt\nif TYPE_CHECKING:\n    from models import Order\n"
     "try:\n    import fastjson\nexcept ImportError:\n    fastjson = None\nclass Exporter:\n    import columns\n"
     "def render():\n    import charts\nif __name__ == \"__main__\":\n    import cli",
     [("from", "typing", ("TYPE_CHECKING",), 0, 1, "top-level", None), ("import", "fmt", (), 0, 2, "top-level", None),
      ("from", "models", ("Order",), 0, 4, "type-checking", None), ("import", "fastjson", (), 0, 6, "guarded", None),
      ("import", "columns", (), 0, 10, "top-level", None), ("import", "charts", (), 0, 12, "function-local", None),
      ("import", "cli", (), 0, 14, "guarded", None)]),
    ("E16", "import b\ndef f():\n    import b",
     [("import", "b", (), 0, 1, "top-level", None), ("import", "b", (), 0, 3, "function-local", None)]),
    ("E17", "import importlib\nfrom importlib import import_module\n"
     "a = importlib.import_module(\"plugins.csv_export\")\nb = import_module(\".csv_export\", package=\"plugins\")\n"
     "name = \"csv_export\"\nc = importlib.import_module(f\"plugins.{name}\")\nd = __import__(name)",
     [("import", "importlib", (), 0, 1, "top-level", None), ("from", "importlib", ("import_module",), 0, 2, "top-level", None),
      ("dynamic-literal", "plugins.csv_export", (), 0, 3, "top-level", None),
      ("dynamic-literal", "csv_export", (), 1, 4, "top-level", "plugins")]),
    ("E18a", "from .core import Engine", [("from", "core", ("Engine",), 1, 1, "top-level", None)]),
    ("E18b", "from pkg import Engine", [("from", "pkg", ("Engine",), 0, 1, "top-level", None)]),
    ("E19", "import a", [("import", "a", (), 0, 1, "top-level", None)]),
    ("E20a", "from auth import verify_token", [("from", "auth", ("verify_token",), 0, 1, "top-level", None)]),
    ("E20b", "import auth", [("import", "auth", (), 0, 1, "top-level", None)]),
    ("E20c", "from authentication import verify_token",
     [("from", "authentication", ("verify_token",), 0, 1, "top-level", None)]),
    ("E21", "from typing import TYPE_CHECKING\nimport a.b.c\nif TYPE_CHECKING:\n    from a import Thing",
     [("from", "typing", ("TYPE_CHECKING",), 0, 1, "top-level", None), ("import", "a.b.c", (), 0, 2, "top-level", None),
      ("from", "a", ("Thing",), 0, 4, "type-checking", None)]),
    ("E22", "from .. import config", [("from", None, ("config",), 2, 1, "top-level", None)]),
]  # fmt: skip


@pytest.mark.parametrize(("example", "source", "expected"), EXAMPLES)
def test_records_for_every_worked_example(
    example: str, source: str, expected: list[tuple[object, ...]]
) -> None:
    tree = parse_module(textwrap.dedent(source).encode() + b"\n", None)
    assert isinstance(tree, ast.Module)
    outcome = extract_imports(tree)
    found = [
        (r.form.value, r.module, r.names, r.level, r.line, r.context[0].value, r.package)
        for r in outcome.imports
    ]
    assert sorted(found, key=lambda r: (r[4], r[1] or "")) == sorted(
        expected,
        key=lambda r: (r[4], str(r[1] or "")),
    ), example
    if example == "E17":
        assert outcome.flags.dynamic_sites == (6, 7)


# --- the deepest analysed tree, through the whole pipeline (ADR-0022) -----------------------


def test_the_depth_limit_holds_through_the_pipeline(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("deep-limit")
    report = analyze(AnalyzeRequest(repo=built.path, base=built.base, head=built.head))
    too_deep = [d for d in report.diagnostics if d.code is Code.TOO_DEEP]
    assert [(d.path.value if d.path else None, d.detail) for d in too_deep] == [
        ("src/one_too_deep.py", "max_ast_depth")
    ]
    assert (report.stats.python_files, report.stats.parsed, report.stats.not_analysed) == (3, 2, 1)


# --- parse results are reused by blob id --------------------------------------------------


def test_a_second_snapshot_of_the_same_commit_parses_nothing(tmp_path: Path) -> None:
    built = build(large_synthetic(300, 1), tmp_path / "r")
    cache = ParseCache()
    with Snapshot.open(built.path, Sha(built.head)) as first:
        parsed = parse_snapshot(first, cache)
    before, hits = cache.parses, cache.hits
    # The empty package __init__.py files share one blob, so parses count distinct blobs.
    assert 300 < before + hits == parsed.listed
    with Snapshot.open(built.path, Sha(built.head)) as second:
        again = parse_snapshot(second, cache)
    assert cache.parses == before  # zero files parsed the second time
    assert cache.hits == hits + again.listed
    assert again.outcomes == parsed.outcomes
