"""`prscope imports <path> --at <sha>`: one file's records, flags and diagnostics (A17)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from support.goldens import cli
from support.repo_builder import BuiltRepo


def _run(built: BuiltRepo, cwd: Path, *args: str) -> tuple[int, str, str]:
    result = cli(cwd, "imports", "--repo", str(built.path), *args)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def test_json_holds_records_with_their_basis(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("dynamic-imports")
    code, out, err = _run(built, tmp_path, "src/loader.py", "--at", built.head, "--json")
    assert (code, err) == (0, "")
    payload = json.loads(out)
    assert payload["path"] == "src/loader.py"
    assert payload["analysed"] is True
    dynamic = [r for r in payload["imports"] if r["form"] == "dynamic-literal"]
    assert [(r["module"], r["level"], r["package"], r["line"]) for r in dynamic] == [
        ("plugins.csv_export", 0, None, 3),
        ("csv_export", 1, "plugins", 4),
    ]
    assert {r["basis"] for r in dynamic} == {"conditional"}
    assert payload["flags"] == {"dynamic_sites": [6, 7], "is_effectively_empty": False}
    assert [(d["code"], d["line"]) for d in payload["diagnostics"]] == [
        ("dynamic-import", 6),
        ("dynamic-import", 7),
    ]


def test_a_failed_parse_prints_its_diagnostic(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("syntax-error")
    code, out, _ = _run(built, tmp_path, "src/broken.py", "--at", built.head)
    assert code == 0
    assert "analysed\tno" in out
    assert "diagnostic\tsyntax-error\t4\tSyntaxError" in out
    assert "return 1" not in out  # never the file's text


def test_a_skipped_file_says_why(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    built = repo("hostile-content")
    code, out, _ = _run(built, tmp_path, "src/huge.py", "--at", built.head)
    assert code == 0
    assert "analysed\tno" in out
    assert "diagnostic\ttoo-large\t-\t1000001" in out


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("src/missing.py", "not a Python file"),
        ("src", "not a Python file"),
        ("../outside.py", "not a repository path"),
    ],
)
def test_usage_errors_exit_2(
    repo: Callable[[str], BuiltRepo], tmp_path: Path, path: str, message: str
) -> None:
    built = repo("syntax-error")
    code, out, err = _run(built, tmp_path, path, "--at", built.head)
    assert (code, out) == (2, "")
    assert message in err


def test_a_commit_that_is_not_in_the_repository_exits_2(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("syntax-error")
    code, _, err = _run(built, tmp_path, "src/broken.py", "--at", "0" * 40)
    assert code == 2
    assert "not a commit" in err
