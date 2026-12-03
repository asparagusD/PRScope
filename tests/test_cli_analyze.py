"""`prscope analyze` end to end: run as `python -I -m prscope` from an empty directory (A19)."""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

import prscope
from support.repo_builder import BuiltRepo

TIMEOUT_SECONDS = 60


def _run(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-m", "prscope", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


@pytest.fixture
def pair(repo: Callable[[str], BuiltRepo]) -> BuiltRepo:
    return repo("pair")


@pytest.fixture
def cwd(tmp_path: Path) -> Path:
    path = tmp_path / "cwd"
    path.mkdir()
    return path


def _analyze(cwd: Path, built: BuiltRepo, *extra: str) -> subprocess.CompletedProcess[str]:
    return _run(
        cwd,
        "analyze",
        "--repo",
        str(built.path),
        "--base",
        built.base,
        "--head",
        built.head,
        *extra,
    )


def test_analyze_writes_a_deterministic_report(cwd: Path, pair: BuiltRepo) -> None:
    first = _analyze(cwd, pair, "--json", "one.json", "--markdown", "one.md")
    second = _analyze(cwd, pair, "--json", "two.json")
    assert (first.returncode, first.stderr) == (0, "")
    assert second.returncode == 0
    raw = (cwd / "one.json").read_bytes()
    assert raw == (cwd / "two.json").read_bytes()
    assert raw.endswith(b"}\n") and not raw.endswith(b"\n\n")

    report = json.loads(raw)
    assert raw.decode() == json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    assert report["status"] == "incomplete"
    assert report["pull_request"] == {
        "base": pair.base,
        "head": pair.head,
        "merge_base": pair.base,
        "behind_base": 0,
    }
    assert report["tool"]["name"] == "prscope"
    assert report["tool"]["version"] == prscope.__version__
    assert report["tool"]["git"].startswith("git version ")
    assert report["risk"] == {"score": 0, "level": None, "reason": "not-yet-computed"}
    assert [(c["path"], c["kind"], c["role"]) for c in report["changed"]] == [
        ("a.py", "modified", "source")
    ]
    assert report["stats"] == {
        "python_files": 2,
        "parsed": 2,
        "not_analysed": 0,
        "diagnostics_by_code": {},
        "changed_python": 1,
        "changed_other": 0,
        "python_source_changed": True,
        "modules": 2,
        "edges_by_basis": {"conditional": 0, "confirmed": 1},
        "unresolved_imports": 0,
        "cycles": 0,
        "edges": 1,
        "direct": 1,
        "transitive": 0,
        "package_init_only": 0,
    }
    assert [(a["path"], a["hops"], a["why"]) for a in report["affected"]] == [
        ("b.py", 1, ["b.py", "a.py"])
    ]
    for key in ("tests", "findings", "diagnostics", "changed_dependencies"):
        assert report[key] == []
    assert "static-only" in report["limitations"]

    text = raw.decode()
    for absolute in (str(pair.path), str(cwd), str(Path.home())):
        assert absolute not in text and absolute.replace("\\", "\\\\") not in text


def test_markdown_placeholder(cwd: Path, pair: BuiltRepo) -> None:
    assert _analyze(cwd, pair, "--markdown", "comment.md").returncode == 0
    markdown = (cwd / "comment.md").read_text(encoding="utf-8")
    assert markdown.startswith("<!-- PRSCOPE_REPORT -->\n")
    assert pair.base in markdown and pair.head in markdown
    assert "Related tests and the potential change impact score are not computed yet" in markdown
    assert "- <code>a.py</code> modified" in markdown
    assert "### Directly affected (1)\n\n- <code>b.py</code> · confirmed\n" in markdown
    assert "## Limitations" in markdown
    assert list(cwd.iterdir()) == [cwd / "comment.md"]


def test_without_output_files_the_report_goes_to_stdout(cwd: Path, pair: BuiltRepo) -> None:
    result = _analyze(cwd, pair)
    assert result.returncode == 0
    assert json.loads(result.stdout)["pull_request"]["head"] == pair.head


def test_missing_head_is_a_usage_error(cwd: Path, pair: BuiltRepo) -> None:
    result = _run(cwd, "analyze", "--repo", str(pair.path), "--base", pair.base)
    assert result.returncode == 2
    assert result.stdout == ""
    assert len(result.stderr.strip().splitlines()) == 1
    assert "--head" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("bad", ["HEAD", "-x", "abc123", "A" * 40, "g" * 40, "1" * 41])
def test_a_value_that_is_not_a_full_commit_id_is_a_usage_error(
    cwd: Path, pair: BuiltRepo, bad: str
) -> None:
    result = _run(cwd, "analyze", "--repo", str(pair.path), "--base", pair.base, f"--head={bad}")
    assert result.returncode == 2
    assert len(result.stderr.strip().splitlines()) == 1


def test_missing_repository_directory_is_a_usage_error(cwd: Path, pair: BuiltRepo) -> None:
    result = _run(cwd, "analyze", "--repo", "nope", "--base", pair.base, "--head", pair.head)
    assert result.returncode == 2
    assert len(result.stderr.strip().splitlines()) == 1


def test_an_analysis_failure_exits_1_with_one_line(cwd: Path, pair: BuiltRepo) -> None:
    result = _analyze(cwd, pair, "--json", "missing-dir/report.json")
    assert result.returncode == 1
    assert len(result.stderr.strip().splitlines()) == 1
    assert "Traceback" not in result.stderr
    debug = _analyze(cwd, pair, "--json", "missing-dir/report.json", "--debug")
    assert debug.returncode == 1
    assert "Traceback" in debug.stderr


def test_version(cwd: Path) -> None:
    result = _run(cwd, "--version")
    assert result.returncode == 0
    assert result.stdout.strip() == f"prscope {prscope.__version__}"


def test_an_unknown_commit_is_a_usage_error(cwd: Path, pair: BuiltRepo) -> None:
    result = _run(cwd, "analyze", "--repo", str(pair.path), "--base", "0" * 40, "--head", pair.head)
    assert result.returncode == 2
    assert result.stderr.strip() == "prscope: error: a commit id given is not a commit in --repo"
