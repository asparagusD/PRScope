"""Golden outputs (TEST_STRATEGY §1): produced here, compared by tests, written only by
``python tools/dev.py goldens --update <case>``. Tests never write goldens.

Each case builds a catalogue fixture and runs the real CLI, ``python -I -m prscope``, from
an empty directory (A19). Version fields (``tool.version``, ``tool.python``, ``tool.git``)
are normalised so the goldens hold across machines (ADR-0001, A16).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from support.catalogue import CATALOGUE
from support.repo_builder import Fixture, build, large_synthetic

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden"
# The C8.2 brief's comment cases first, then the earlier ones.
CASES = (
    "pair",
    "no-python-change",
    "hostile-paths",
    "large-synthetic",
    "multi-change",
    "renamed-module",
    "conditional-imports",
    "chain",
    "cycle",
    "deleted-module",
    "fan-in",
    "worked-example",
    # The site's demo (C11.3): its 2,000-module sample and PRScope's own pull request 11.
    "large-synthetic-2000",
    "prscope-pr11",
)
# Cases that hold `prscope imports` output for one file instead of a full analysis.
IMPORTS_CASES = {"conditional-imports": "src/report.py"}
# Cases that hold `prscope graph --format mermaid` output for the head commit.
GRAPH_CASES = frozenset({"chain"})
# Cases that also hold `prscope why <file>` output, for one file (C6.5).
WHY_CASES = {"chain": "src/main.py", "deleted-module": "src/admin.py"}
# Cases that also hold `prscope explain-risk` output (C7.5): RISK_MODEL R0 (fan-in), the
# DATA_MODEL §11 cross-check (worked-example), a chain, and an applied floor.
EXPLAIN_CASES = frozenset({"chain", "deleted-module", "fan-in", "worked-example"})
# Cases whose report.json is too large to review: only comment.md is kept.
COMMENT_ONLY = frozenset({"large-synthetic", "large-synthetic-2000", "prscope-pr11"})
# 600 modules: enough for collapsed lists, "… and N more" and the byte budget.
FIXTURES: dict[str, Fixture] = {
    **CATALOGUE,
    "large-synthetic": large_synthetic(600, 7),
    "large-synthetic-2000": large_synthetic(2000, 7),  # web/samples/large-synthetic-2000.json
}
ROOT = Path(__file__).resolve().parents[2]
# Cases analysed on this repository's own history, not a fixture: (base, head, extra CLI
# arguments). The base and head are the two parents of the pull request's merge commit.
HISTORY_CASES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "prscope-pr11": (  # C10: Explorer, merged as bbc39fa
        "98586aea169212f8b6e321d2f65fd744d00f7008",
        "f58c5f6e6d46660c2e32ea9f444354dce6682ef9",
        ("--repository", "asparagusD/PRScope", "--pr-number", "11"),
    ),
}
VERSION_FIELDS = ("version", "python", "git")
_FOOTER_VERSION = re.compile(rb"PRScope <code>[^<]*</code>")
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


def normalise_comment(raw: bytes) -> bytes:
    """The comment with the footer's PRScope version normalised, as in every golden."""
    return _FOOTER_VERSION.sub(b"PRScope <code>normalised</code>", raw)


def has_commits(*shas: str) -> bool:
    """Whether this checkout holds every commit (a shallow clone may not)."""
    for sha in shas:
        probe = subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "-e", f"{sha}^{{commit}}"],
            capture_output=True,
            check=False,
        )
        if probe.returncode != 0:
            return False
    return True


def produce(case: str, workdir: Path) -> dict[str, bytes]:
    """The golden files for ``case``, made in the empty directory ``workdir``."""
    cwd = workdir / "cwd"
    cwd.mkdir()
    if case in HISTORY_CASES:
        base_sha, head_sha, extra_args = HISTORY_CASES[case]
        own = ["--repo", str(ROOT), "--base", base_sha, "--head", head_sha, *extra_args]
        run = cli(cwd, "analyze", *own, "--json", "report.json", "--markdown", "comment.md")
        if run.returncode != 0:
            raise RuntimeError(f"prscope failed: {run.stderr.decode(errors='replace')}")
        return {"comment.md": normalise_comment((cwd / "comment.md").read_bytes())}
    built = build(FIXTURES[case], workdir / "repo")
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
    comment = normalise_comment((cwd / "comment.md").read_bytes())
    if case in COMMENT_ONLY:
        return {"comment.md": comment}
    files = {
        "report.json": normalise_report((cwd / "report.json").read_bytes()),
        "comment.md": comment,
        "changes.txt": changes.stdout.replace(b"\r\n", b"\n"),
    }
    extra: dict[str, list[str]] = {}
    if case in GRAPH_CASES:
        head = ["--repo", str(built.path), "--at", built.head]
        extra["graph.mmd"] = ["graph", *head, "--format", "mermaid"]
    if case in WHY_CASES:
        extra["why.txt"] = ["why", WHY_CASES[case], *refs]
    if case in EXPLAIN_CASES:
        extra["explain-risk.txt"] = ["explain-risk", *refs]
    for name, args in extra.items():
        result = cli(cwd, *args)
        if result.returncode != 0:
            raise RuntimeError(f"prscope failed: {result.stderr.decode(errors='replace')}")
        files[name] = result.stdout.replace(b"\r\n", b"\n")
    return files
