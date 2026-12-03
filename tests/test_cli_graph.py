"""`prscope graph --at <sha>`: the head graph as text, JSON or Mermaid, and `--explain <file>`
(A17, the C5 debug ladder). Every path and name from the repository is escaped."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from support.goldens import cli
from support.repo_builder import BuiltRepo


def _run(built: BuiltRepo, cwd: Path, *args: str) -> tuple[int, str, str]:
    result = cli(cwd, "graph", "--repo", str(built.path), "--at", built.head, *args)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def test_text_lists_nodes_edges_and_roots(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    code, out, err = _run(repo("chain"), tmp_path)
    assert (code, err) == (0, "")
    assert "roots\tsrc\t." in out
    assert "edge\tsrc/users.py\tsrc/auth.py\timport\tconfirmed\t-\t1" in out
    assert "edge\tsrc/main.py\tsrc/users.py\timport\tconfirmed\t-\t1" in out
    assert "node\tsrc/auth.py\tparsed\tsource\tauth,src.auth" in out


def test_json_holds_the_same_facts(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    code, out, _ = _run(repo("cycle"), tmp_path, "--format", "json")
    assert code == 0
    payload = json.loads(out)
    assert payload["roots"] == ["src", "."]
    assert {"src": "src/a.py", "dst": "src/b.py", "kind": "import", "basis": "confirmed",
            "reasons": [], "lines": [1]} in payload["edges"]  # fmt: skip
    assert payload["cycles"] == [
        ["src/a.py", "src/b.py"],
        ["src/p1.py", "src/p2.py", "src/p3.py", "src/p4.py", "src/p5.py"],
    ]


def test_unresolved_imports_are_listed(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> None:
    code, out, _ = _run(repo("missing-module"), tmp_path)
    assert code == 0
    assert "unresolved\tsrc/app/main.py\t1\tapp.missing\tunresolved-internal" in out
    assert "unresolved\tsrc/app/main.py\t2\tapp.b.c\tunresolved-internal" in out


def test_explain_shows_why_requests_is_external_e11(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, err = _run(repo("external-lookalike"), tmp_path, "--explain", "src/app.py")
    assert (code, err) == (0, "")
    lines = out.splitlines()
    assert "module\tapp" in lines
    assert "search\tsrc\t." in lines
    start = lines.index("import\t2\timport\trequests")
    block = lines[start + 1 : start + 4]
    assert block == [
        "  lookup\tsrc\trequests\tmissing",
        "  lookup\t.\trequests\tmissing",
        "  result\texternal\trequests\tnot in any root, and not a standard-library name",
    ]
    assert "  result\tstdlib\tos\tnot in any root; a standard-library name" in lines
    utils = lines.index("import\t4\tfrom\tutils\trequests")
    assert lines[utils + 1 : utils + 2] == ["  lookup\tsrc\tutils\tpackage"]
    assert "  target\tsrc/utils/requests.py\tsubmodule\timport\tconfirmed\t-" in lines


def test_explain_relative_and_unresolved_imports(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, _ = _run(repo("relative"), tmp_path, "--explain", "src/app/x.py")
    assert code == 0
    assert "import\t1\tfrom\t...\ty" in out.splitlines()
    assert "  result\tunresolved\t...\tthe relative import has nowhere to go" in out
    assert "  diagnostic\tunresolved-relative\tbeyond-top" in out


def test_explain_refuses_a_file_that_is_not_python(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, _, err = _run(repo("chain"), tmp_path, "--explain", "pyproject.toml")
    assert code == 2
    assert (
        err.replace("\r\n", "\n")
        == "prscope: error: the path is not a Python file at that commit\n"
    )


def test_hostile_paths_stay_one_escaped_line_each(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    code, out, _ = _run(repo("hostile-paths"), tmp_path)
    assert code == 0
    assert all(ch == "\t" or ch.isprintable() for ch in out.replace("\n", ""))
    for fmt in ("mermaid",):
        _, mermaid, _ = _run(repo("hostile-paths"), tmp_path, "--format", fmt)
        assert "<" not in mermaid and '"<' not in mermaid
        assert "`" not in mermaid and "|<b>" not in mermaid
