"""`prscope analyze` end to end: run as `python -I -m prscope` from an empty directory (A19)."""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

import prscope
from prscope.reporting.risk import SCORE_STATEMENT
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
    assert report["status"] == "complete"
    assert report["pull_request"] == {
        "base": pair.base,
        "head": pair.head,
        "merge_base": pair.base,
        "behind_base": 0,
        "repository": None,
        "number": None,
    }
    assert report["tool"]["name"] == "prscope"
    assert report["tool"]["version"] == prscope.__version__
    assert report["tool"]["git"].startswith("git version ")
    # RISK_MODEL §3 on `pair` (N 2, b.py imports a.py, no test): 4 + 2 + 15 + 2 + 5 + 0.
    risk = report["risk"]
    assert (risk["score"], risk["level"], risk["pre_floor"]) == (28, "low", 28)
    assert (risk["lower_bound"], risk["note"]) == (False, None)
    assert [(f["id"], f["raw"], f["points"]) for f in risk["factors"]] == [
        ("direct_reach", 1, 4),
        ("transitive_reach", 1, 2),
        ("hub_position", 1, 15),
        ("change_breadth", 1, 2),
        ("test_gap", 1, 5),
        ("structural_flags", 0, 0),
    ]
    assert risk["factors"][2]["subjects"] == ["a.py"]
    assert risk["factors"][0]["detail"] == {
        "conditional": "0",
        "direct": "1",
        "package_init_only": "0",
        "type_checking_only": "0",
    }
    assert [(f["id"], f["applied"], f["minimum"]) for f in risk["floors"]] == [
        ("analysis-truncated", False, 30),
        ("import-no-longer-resolves", False, 30),
    ]
    unmapped = [{"path": "a.py", "name_matches": [], "name_match_count": 0}]
    assert report["no_importing_test"] == unmapped
    assert report["no_related_test"] == ["a.py", "b.py"]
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
        "related_tests": 0,
        "no_importing_test": 1,
        "no_related_test": 2,
    }
    assert [(a["path"], a["hops"], a["why"]) for a in report["affected"]] == [
        ("b.py", 1, ["b.py", "a.py"])
    ]
    for key in (
        "tests",
        "findings",
        "diagnostics",
        "changed_dependencies",
        "ambiguous_name_matches",
        "conftest_scopes",
    ):
        assert report[key] == []
    assert {"code": "static-only", "count": 1} in report["limitations"]

    text = raw.decode()
    for absolute in (str(pair.path), str(cwd), str(Path.home())):
        assert absolute not in text and absolute.replace("\\", "\\\\") not in text


def test_markdown_comment(cwd: Path, pair: BuiltRepo) -> None:
    assert _analyze(cwd, pair, "--markdown", "comment.md").returncode == 0
    markdown = (cwd / "comment.md").read_text(encoding="utf-8")
    assert markdown.startswith("<!-- PRSCOPE_REPORT -->\n")
    lines = markdown.splitlines()
    assert (
        lines[1] == f"**Potential change impact: 28/100 · Low** · head <code>{pair.head[:7]}</code>"
    )
    assert f"base {pair.base} · head {pair.head} ·" in lines[-1]  # full ids, linked by GitHub
    assert SCORE_STATEMENT in markdown  # RISK_MODEL §1, verbatim, in every report
    assert "| Direct reach | 1 (full at 32) | 25 | 4 |" in markdown
    assert "| Structural flags | 0 (full at 15) | 15 | 0 |\n" in markdown
    assert "- Structural flags: No structural flags." in markdown
    assert "#### Changed modules no test imports (1)\n\n- <code>a&#46;py</code>\n" in markdown
    assert "- <code>a&#46;py</code> · modified · +1 −1" in markdown
    direct = "### Directly affected (1)\n\n- <code>b&#46;py</code> imports <code>a&#46;py</code>"
    assert direct in markdown
    assert "### Limitations" in markdown
    assert list(cwd.iterdir()) == [cwd / "comment.md"]


def test_stdout_is_one_human_line(cwd: Path, pair: BuiltRepo) -> None:
    result = _analyze(cwd, pair)
    assert result.returncode == 0
    assert result.stdout == "analysed 2 modules, 1 potentially affected, impact 28/100 LOW\n"
    assert list(cwd.iterdir()) == []  # no report unless --json asks for one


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


def test_a_local_config_file_is_recorded_as_the_cli_source(cwd: Path, pair: BuiltRepo) -> None:
    (cwd / "local.toml").write_bytes(b'[tool.prscope]\nexclude = ["b.py"]\n')
    result = _analyze(cwd, pair, "--config", "local.toml", "--json", "out.json")
    assert result.returncode == 0
    report = json.loads((cwd / "out.json").read_bytes())
    assert report["config"]["source"] == "cli"
    assert report["affected"] == []  # b.py excluded by the local file


def test_a_missing_config_file_is_a_usage_error(cwd: Path, pair: BuiltRepo) -> None:
    result = _analyze(cwd, pair, "--config", "absent.toml")
    assert result.returncode == 2
    assert result.stderr == "prscope: error: the --config file cannot be read\n"


def test_analyze_carries_the_repository_and_number(cwd: Path, pair: BuiltRepo) -> None:
    done = _analyze(cwd, pair, "--json", "r.json", "--repository", "octo/demo", "--pr-number", "42")
    assert (done.returncode, done.stderr) == (0, "")
    refs = json.loads((cwd / "r.json").read_bytes())["pull_request"]
    assert (refs["repository"], refs["number"]) == ("octo/demo", 42)


@pytest.mark.parametrize(
    "flags",
    [
        ("--repository", "no-slash"),
        ("--repository", "a/b/c"),
        ("--repository", "$(x)/y"),
        ("--pr-number", "0"),
        ("--pr-number", "-3"),
        ("--pr-number", "1e3"),
        ("--pr-number", "١٢"),  # non-ASCII digits
        ("--pr-number", "9" * 16),
    ],
)
def test_analyze_refuses_a_bad_repository_or_number(
    cwd: Path, pair: BuiltRepo, flags: tuple[str, str]
) -> None:
    assert _analyze(cwd, pair, "--json", "r.json", *flags).returncode == 2
