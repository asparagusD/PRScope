"""`prscope changes` and the no-merge-base report, run as `python -I -m prscope` (A19)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from support.goldens import cli
from support.repo_builder import BuiltRepo


def _changes(cwd: Path, built: BuiltRepo, *extra: str) -> subprocess.CompletedProcess[bytes]:
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    return cli(cwd, "changes", *refs, *extra)


def test_docs_only_reports_no_python_source_changes(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("no-python-change")
    result = _changes(tmp_path, built)
    assert (result.returncode, result.stderr) == (0, b"")
    lines = result.stdout.decode("utf-8").splitlines()
    assert lines == [
        f"merge-base {built.base}",
        "modified\tother\tREADME.md",
        "1 changed file; no Python source changes",
    ]
    report = cli(
        tmp_path,
        "analyze",
        *["--repo", str(built.path), "--base", built.base, "--head", built.head],
        *["--markdown", "comment.md", "--json", "report.json"],
    )
    assert report.returncode == 0
    assert (
        json.loads((tmp_path / "report.json").read_bytes())["stats"]["python_source_changed"]
        is False
    )
    comment = (tmp_path / "comment.md").read_text(encoding="utf-8")
    assert "No Python source module changed; no impact was scored." in comment
    assert "1 other file changed." in comment


def test_json_output_and_rejected_names(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    built = repo("hostile-paths")
    result = _changes(tmp_path, built, "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert len(payload["changed"]) == 8
    assert [d["code"] for d in payload["diagnostics"]] == ["path-rejected", "path-rejected"]
    text = _changes(tmp_path, built).stdout.decode("utf-8")
    assert len(text.splitlines()) == 1 + 8 + 2 + 1  # merge-base, files, diagnostics, summary


def test_no_merge_base_gives_an_incomplete_report_with_a_reason(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("pair")
    shallow = tmp_path / "shallow.git"
    subprocess.run(
        ["git", "clone", "--quiet", "--bare", "--depth", "1", "--no-single-branch"]
        + [built.path.resolve().as_uri(), str(shallow)],
        check=True,
        capture_output=True,
        timeout=60,
    )
    refs = ["--repo", str(shallow), "--base", built.base, "--head", built.head]
    analyze = cli(tmp_path, "analyze", *refs, "--json", "report.json")
    assert analyze.returncode == 0
    assert analyze.stdout.rstrip().endswith(b"analysis incomplete")
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert report["status"] == "incomplete"
    assert report["pull_request"]["merge_base"] is None
    assert [d["code"] for d in report["diagnostics"]] == ["shallow-history"]
    listing = cli(tmp_path, "changes", *refs)
    assert listing.returncode == 0
    assert listing.stdout.decode().startswith("no merge-base: ")
