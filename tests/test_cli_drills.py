"""Reliability drills (C13.2), run as `python -I -m prscope` the way the action runs it.

Each drill is an environment or repository that goes wrong in a way a real run can meet. The
other drills are tests elsewhere, listed in docs/TEST_REPORT.md "C13.2 reliability drills".
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from support.goldens import TIMEOUT_SECONDS, cli
from support.repo_builder import Add, BuiltRepo, Fixture, build, git


def _no_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    """The CLI with a PATH that holds no git (SYSTEMROOT kept: Windows needs it to start)."""
    empty = cwd / "empty-path"
    empty.mkdir(exist_ok=True)
    env = {"PATH": str(empty)}
    if "SYSTEMROOT" in os.environ:
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return subprocess.run(
        [sys.executable, "-I", "-m", "prscope", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def test_git_missing_is_named_as_git_missing(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("pair")
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    changes = _no_git(tmp_path, "changes", *refs)
    assert changes.returncode == 1
    assert changes.stderr.decode().rstrip() == "prscope: error: git is not installed or not on PATH"
    analyze = _no_git(tmp_path, "analyze", *refs, "--json", "report.json")
    assert analyze.returncode == 1  # A21: an incomplete report, never a stale one
    assert b"(GitMissing)" in analyze.stderr
    assert b"not a commit" not in analyze.stderr + changes.stderr
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert report["status"] == "incomplete"


def test_a_repository_with_no_python_files(tmp_path: Path) -> None:
    built = build(
        Fixture("no-python-at-all", {b"README.md": b"# x\n"}, [Add(b"docs/a.txt", b"a\n")]),
        tmp_path / "r",
    )
    out = cli(
        tmp_path,
        "analyze",
        "--repo",
        str(built.path),
        "--base",
        built.base,
        "--head",
        built.head,
        "--json",
        "report.json",
    )
    assert out.returncode == 0
    assert out.stdout.decode().rstrip().endswith("(no Python source module changed)")
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert report["status"] == "complete" and report["stats"]["python_files"] == 0
    assert report["risk"]["score"] == 0


def test_an_empty_diff_base_equal_to_head(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    built = repo("pair")
    out = cli(
        tmp_path,
        "analyze",
        "--repo",
        str(built.path),
        "--base",
        built.head,
        "--head",
        built.head,
        "--json",
        "report.json",
    )
    assert out.returncode == 0
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert report["status"] == "complete" and report["changed"] == []
    assert report["risk"]["score"] == 0


def test_unrelated_histories_name_both_causes(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    """A base that is not an ancestor and shares no history: no merge-base. In a full clone the
    cause is not a shallow fetch, so the words name both causes (C13.2)."""
    built = repo("pair")
    tree = git(built.path, "rev-parse", built.base + "^{tree}").decode().strip()
    other = git(built.path, "commit-tree", tree, "-m", "an unrelated root").decode().strip()
    out = cli(
        tmp_path,
        "analyze",
        "--repo",
        str(built.path),
        "--base",
        other,
        "--head",
        built.head,
        "--json",
        "report.json",
        "--markdown",
        "comment.md",
    )
    assert out.returncode == 0
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert report["status"] == "incomplete"
    assert [d["code"] for d in report["diagnostics"]] == ["shallow-history"]
    comment = (tmp_path / "comment.md").read_text(encoding="utf-8")
    assert "the clone is shallow, or the two commits share no history" in comment
