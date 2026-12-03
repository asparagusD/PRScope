"""`prscope why <file> --base --head` (A17, the C6 debug ladder): the import chain from a file
to the change, one import per line, or a plain statement of why the file is not listed."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from support.goldens import cli
from support.repo_builder import BuiltRepo


def _why(built: BuiltRepo, cwd: Path, path: str) -> tuple[int, str, str]:
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    result = cli(cwd, "why", path, *refs)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def test_a_transitive_dependent_prints_its_chain(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, err = _why(repo("chain"), tmp_path, "src/main.py")
    assert (code, err) == (0, "")
    assert out == (
        "src/main.py is potentially affected: 2 imports from a changed file, basis confirmed.\n"
        "  src/main.py:1 imports src/users.py (import, confirmed)\n"
        "  src/users.py:1 imports src/auth.py (import, confirmed)\n"
        "src/auth.py is changed (modified).\n"
    )


def test_an_unaffected_file_says_why_not(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    code, out, err = _why(repo("fan-in"), tmp_path, "src/notifications.py")
    assert (code, err) == (0, "")
    assert out == (
        "src/notifications.py is not in the blast radius: "
        "no import path leads from it to a changed file.\n"
    )


def test_a_changed_file_is_never_listed_as_affected(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, _ = _why(repo("multi-change"), tmp_path, "src/billing.py")
    assert code == 0
    assert out == (
        "src/billing.py is changed (modified); changed files are never listed as affected.\n"
        "It also depends on other changed files: src/auth.py\n"
    )


def test_a_stale_importer_leads_to_the_deleted_path(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, _ = _why(repo("deleted-module"), tmp_path, "src/admin.py")
    assert code == 0
    assert out.endswith(
        "  src/admin.py:1 imports src/auth.py (import, confirmed)\n"
        "src/auth.py is changed (deleted).\n"
    )


def test_a_test_dependent_is_named_as_such(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, _ = _why(repo("fan-in"), tmp_path, "tests/test_users.py")
    assert code == 0
    assert out.startswith(
        "tests/test_users.py is a test file that depends on the change "
        "(test impact, not an affected module): 2 imports from a changed file, basis confirmed.\n"
    )


def test_a_file_that_is_not_python_at_head_is_a_usage_error(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, err = _why(repo("chain"), tmp_path, "README.md")
    assert (code, out) == (2, "")
    message = "prscope: error: the path is not a Python file in the head graph"
    assert err.splitlines() == [message]  # stderr is text: CRLF on Windows
