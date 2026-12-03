"""tools/check_static_only.py on small source strings: each rule fires, and only where it should."""

from __future__ import annotations

from pathlib import Path

import pytest

import check_static_only as scan


def _messages(source: str, path: str = "analysis/mod.py") -> list[str]:
    return [o.message for o in scan.scan_source(path, source.encode())]


def test_clean_source_has_no_offender() -> None:
    assert _messages("import ast\nimport re\nre.compile('x')\nast.parse(b'')\n") == []


@pytest.mark.parametrize(
    ("source", "name"),
    [
        ("eval('1')", "eval"),
        ("exec('x = 1')", "exec"),
        ("compile('1', 'f', 'eval')", "compile"),
        ("__import__('os')", "__import__"),
        ("import builtins\nbuiltins.eval('1')", "builtins.eval"),
        ("import importlib\nimportlib.import_module('x')", "importlib.import_module"),
        ("from importlib import import_module as im\nim('x')", "importlib.import_module"),
        (
            "import importlib.util\nimportlib.util.module_from_spec(s)",
            "importlib.util.module_from_spec",
        ),
        ("import os\nos.system('ls')", "os.system"),
        ("from os import popen\npopen('ls')", "os.popen"),
        ("import os as o\no.execv('x', [])", "os.execv"),
        ("f = eval", "eval"),
    ],
)
def test_forbidden_names_are_reported_with_their_line(source: str, name: str) -> None:
    offenders = scan.scan_source("analysis/mod.py", source.encode())
    assert [o.message for o in offenders] == [f"uses {name}"]
    assert offenders[0].line == source.count("\n") + 1


def test_runpy_import_is_reported() -> None:
    assert _messages("import runpy") == ["imports runpy"]


def test_shell_true_is_reported_even_in_the_runner() -> None:
    source = "import subprocess\nsubprocess.run(['git'], shell=True)\n"
    assert _messages(source, "git/runner.py") == ["passes shell=True"]


def test_shell_false_is_allowed() -> None:
    assert (
        _messages("import subprocess\nsubprocess.run(['git'], shell=False)", "git/runner.py") == []
    )


@pytest.mark.parametrize(
    "source", ["import subprocess", "from subprocess import run", "import subprocess as sp"]
)
def test_subprocess_only_in_the_runner(source: str) -> None:
    assert _messages(source, "git/runner.py") == []
    assert _messages(source, "git/commits.py") == ["imports subprocess outside git/runner.py"]


@pytest.mark.parametrize(
    ("source", "module"),
    [
        ("import urllib.request", "urllib"),
        ("from http import client", "http"),
        ("import http.client", "http"),
        ("import socket", "socket"),
    ],
)
def test_network_modules_only_in_github(source: str, module: str) -> None:
    assert _messages(source, "github/client.py") == []
    assert _messages(source, "reporting/markdown.py") == [f"imports {module} outside github/"]


@pytest.mark.parametrize(
    "source",
    [
        "import os\nos.environ['X']",
        "import os\nos.environ.get('X')",
        "from os import environ\nenviron.get('X')",
        "import os\nos.getenv('X')",
    ],
)
def test_environment_reads_only_in_cli_and_github_context(source: str) -> None:
    assert _messages(source, "cli.py") == []
    assert _messages(source, "github/context.py") == []
    assert _messages(source, "pipeline.py")[-1].startswith("reads the environment")


def test_relative_import_is_not_mistaken_for_a_stdlib_module() -> None:
    assert _messages("from . import socket", "model/types.py") == []


def test_unparsable_source_is_an_offender() -> None:
    assert _messages("def (:\n") == ["cannot be parsed (SyntaxError)"]


def test_scan_tree_reports_relative_paths_sorted(tmp_path: Path) -> None:
    pkg = tmp_path / "src" / "prscope"
    (pkg / "analysis").mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "analysis" / "b.py").write_text("import socket\n", encoding="utf-8")
    (pkg / "analysis" / "a.py").write_text("\n\neval('1')\n", encoding="utf-8")
    offenders, scanned = scan.scan_tree(tmp_path)
    assert scanned == 3
    assert [str(o) for o in offenders] == [
        "src/prscope/analysis/a.py:3: uses eval",
        "src/prscope/analysis/b.py:1: imports socket outside github/",
    ]


def test_missing_package_directory_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert scan.main(["--root", str(tmp_path)]) == 1
    assert "no Python files" in capsys.readouterr().out


def test_this_repository_is_clean(capsys: pytest.CaptureFixture[str]) -> None:
    root = Path(__file__).resolve().parents[2]
    assert scan.main(["--root", str(root)]) == 0
    assert capsys.readouterr().out.startswith("static-only OK")


def _source_using(name: str) -> str:
    """A one-line module that uses the dotted ``name`` through an import, as code would."""
    module, _, attr = name.rpartition(".")
    if not module:
        return f"{name}('x')"
    return f"import {module}\n{name}('x')"


@pytest.mark.parametrize("name", sorted(scan.FORBIDDEN))
def test_every_forbidden_name_is_reported(name: str) -> None:
    source = _source_using(name)
    assert _messages(source) == [f"uses {name}"]


@pytest.mark.parametrize("prefix", scan.FORBIDDEN_PREFIXES)
def test_every_forbidden_prefix_is_reported(prefix: str) -> None:
    name = f"{prefix}v" if not prefix.endswith("_") else f"{prefix}spawn"
    assert _messages(_source_using(name)) == [f"uses {name}"]


@pytest.mark.parametrize(
    "source",
    ["import re\nre.compile('x')", "import ast\nast.parse(b'')", "pattern.compile()"],
)
def test_same_named_legitimate_calls_are_not_reported(source: str) -> None:
    assert _messages(source) == []


@pytest.mark.parametrize("name", sorted(scan.TREE_FORBIDDEN))
def test_recursive_ast_helpers_are_reported_where_trees_are_walked(name: str) -> None:
    source = _source_using(name)
    assert _messages(source, "analysis/imports.py") == [f"uses {name} (recursive)"]
    assert _messages(source, "model/imports.py") == [f"uses {name} (recursive)"]
    assert _messages(source, "reporting/text.py") == []


def test_a_visitor_subclass_is_reported() -> None:
    source = "import ast\nclass V(ast.NodeVisitor):\n    pass\n"
    assert _messages(source) == ["uses ast.NodeVisitor (recursive)"]


@pytest.mark.parametrize(
    "source",
    [
        "def walk(node):\n    return [walk(c) for c in node]\n",
        "class W:\n    def walk(self, node):\n        return self.walk(node)\n",
        "async def walk(node):\n    await walk(node)\n",
    ],
)
def test_self_recursive_functions_are_reported_in_analysis(source: str) -> None:
    assert _messages(source) == ["recursive function walk"]
    assert _messages(source, "git/snapshot.py") == []


def test_calling_another_function_is_not_recursion() -> None:
    assert _messages("def walk(node):\n    return visit(node)\n") == []
