"""Golden outputs (TEST_STRATEGY §1): produced here, compared by tests, written only by
``python tools/dev.py goldens --update <case>``. Tests never write goldens.

Each case builds a catalogue fixture and runs the real CLI, ``python -I -m prscope``, from
an empty directory (A19). Version fields (``tool.version``, ``tool.python``, ``tool.git``)
are normalised so the goldens hold across machines (ADR-0001, A16).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from support.catalogue import CATALOGUE
from support.repo_builder import build

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden"
CASES = ("multi-change", "renamed-module", "conditional-imports", "chain")
# Cases that hold `prscope imports` output for one file instead of a full analysis.
IMPORTS_CASES = {"conditional-imports": "src/report.py"}
# Cases that hold `prscope graph --format mermaid` output for the head commit.
GRAPH_CASES = frozenset({"chain"})
VERSION_FIELDS = ("version", "python", "git")
NORMALISED = "<normalised>"
TIMEOUT_SECONDS = 120


def cli(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-m", "prscope", *args],
        cwd=cwd,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def normalise_report(raw: bytes) -> bytes:
    report = json.loads(raw)
    for field in VERSION_FIELDS:
        report["tool"][field] = NORMALISED
    text = json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode("utf-8")


def produce(case: str, workdir: Path) -> dict[str, bytes]:
    """The golden files for ``case``, made in the empty directory ``workdir``."""
    built = build(CATALOGUE[case], workdir / "repo")
    cwd = workdir / "cwd"
    cwd.mkdir()
    if case in GRAPH_CASES:
        graph = cli(
            cwd, "graph", "--repo", str(built.path), "--at", built.head, "--format", "mermaid"
        )
        if graph.returncode != 0:
            raise RuntimeError(f"prscope failed: {graph.stderr.decode(errors='replace')}")
        return {"graph.mmd": graph.stdout.replace(b"\r\n", b"\n")}
    if case in IMPORTS_CASES:
        one = ["imports", IMPORTS_CASES[case], "--repo", str(built.path), "--at", built.head]
        text, data = cli(cwd, *one), cli(cwd, *one, "--json")
        for result in (text, data):
            if result.returncode != 0:
                raise RuntimeError(f"prscope failed: {result.stderr.decode(errors='replace')}")
        return {
            "imports.txt": text.stdout.replace(b"\r\n", b"\n"),
            "imports.json": data.stdout.replace(b"\r\n", b"\n"),
        }
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    analyze = cli(cwd, "analyze", *refs, "--json", "report.json", "--markdown", "comment.md")
    changes = cli(cwd, "changes", *refs)
    for result in (analyze, changes):
        if result.returncode != 0:
            raise RuntimeError(f"prscope failed: {result.stderr.decode(errors='replace')}")
    return {
        "report.json": normalise_report((cwd / "report.json").read_bytes()),
        "comment.md": (cwd / "comment.md").read_bytes(),
        "changes.txt": changes.stdout.replace(b"\r\n", b"\n"),
    }
