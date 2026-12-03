#!/usr/bin/env python3
"""Static-only scan of PRScope's own source (CLAUDE.md HC1, static-only skill points 1 and 5).

Parses every file under src/prscope/ with ast and never imports it. Fails on:
- eval, exec, compile, __import__, importlib loaders, runpy, os.system, os.popen,
  os.exec*, os.spawn* and os.posix_spawn*, used anywhere (called or referenced);
- any call that passes shell= with a value other than False;
- subprocess imported outside git/runner.py;
- urllib, http or socket imported outside github/;
- os.environ or os.getenv read outside cli.py and github/context.py;
- in analysis/ and model/: recursive AST helpers (NodeVisitor, NodeTransformer, unparse,
  dump, fix_missing_locations, literal_eval) and functions that call themselves (ADR-0022).

Names are resolved through import aliases (``import os as o``, ``from os import popen``).
This is a backstop for code review, not a proof: getattr tricks are out of its reach.

Usage: python tools/check_static_only.py [--root DIR]
"""

from __future__ import annotations

import argparse
import ast
import sys
from dataclasses import dataclass
from pathlib import Path

PACKAGE = Path("src") / "prscope"

FORBIDDEN = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "builtins.eval",
        "builtins.exec",
        "builtins.compile",
        "builtins.__import__",
        "importlib.import_module",
        "importlib.__import__",
        "importlib.util.spec_from_file_location",
        "importlib.util.module_from_spec",
        "os.system",
        "os.popen",
    }
)
FORBIDDEN_PREFIXES = ("os.exec", "os.spawn", "os.posix_spawn")
# Recursive helpers and evaluators, banned where analysed syntax trees are walked (ADR-0022):
# a tree up to max_ast_depth deep would hit Python's recursion limit in any of them.
TREE_LAYERS = ("analysis/", "model/")
TREE_FORBIDDEN = frozenset(
    {
        "ast.NodeVisitor",
        "ast.NodeTransformer",
        "ast.unparse",
        "ast.dump",
        "ast.fix_missing_locations",
        "ast.literal_eval",
    }
)
ENVIRONMENT = frozenset({"os.environ", "os.environb", "os.getenv", "os.getenvb"})
ENVIRONMENT_ALLOWED = frozenset({"cli.py", "github/context.py"})


@dataclass(frozen=True, order=True)
class Offender:
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.message}"


def _import_rule(module: str, rel: str) -> str | None:
    top = module.split(".")[0]
    if top == "runpy":
        return "imports runpy"
    if top == "subprocess" and rel != "git/runner.py":
        return "imports subprocess outside git/runner.py"
    if top in ("urllib", "http", "socket") and not rel.startswith("github/"):
        return f"imports {top} outside github/"
    return None


def _dotted(node: ast.expr, aliases: dict[str, str]) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(aliases.get(node.id, node.id))
    return ".".join(reversed(parts))


def scan_source(rel: str, source: bytes) -> list[Offender]:
    """Offenders in one file; ``rel`` is the path relative to src/prscope, POSIX style."""
    try:
        tree = ast.parse(source, filename=rel)
    except (SyntaxError, ValueError) as error:
        return [
            Offender(
                rel,
                getattr(error, "lineno", None) or 1,
                f"cannot be parsed ({type(error).__name__})",
            )
        ]

    found: list[Offender] = []
    aliases: dict[str, str] = {}
    nodes = list(ast.walk(tree))
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:  # import a.b as c binds c to a.b
                    aliases[alias.asname] = alias.name
                else:  # import a.b binds a
                    top = alias.name.split(".")[0]
                    aliases[top] = top
                message = _import_rule(alias.name, rel)
                if message:
                    found.append(Offender(rel, node.lineno, message))
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                # A relative import is ours; the leading dot keeps it from matching a stdlib name.
                target = f"{node.module}.{alias.name}" if node.level == 0 else f".{alias.name}"
                aliases[alias.asname or alias.name] = target
            if node.level == 0 and node.module:
                message = _import_rule(node.module, rel)
                if message:
                    found.append(Offender(rel, node.lineno, message))

    for node in nodes:
        if isinstance(node, ast.Call):
            for keyword in node.keywords:
                value = keyword.value
                if keyword.arg == "shell" and not (
                    isinstance(value, ast.Constant) and value.value is False
                ):
                    found.append(Offender(rel, node.lineno, "passes shell=True"))
        if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(node.ctx, ast.Load):
            name = _dotted(node, aliases)
            if name is None:
                continue
            if name in FORBIDDEN or name.startswith(FORBIDDEN_PREFIXES):
                found.append(Offender(rel, node.lineno, f"uses {name}"))
            elif name in TREE_FORBIDDEN and rel.startswith(TREE_LAYERS):
                found.append(Offender(rel, node.lineno, f"uses {name} (recursive)"))
            elif name in ENVIRONMENT and rel not in ENVIRONMENT_ALLOWED:
                message = f"reads the environment ({name}) outside cli.py and github/context.py"
                found.append(Offender(rel, node.lineno, message))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and rel.startswith(
            TREE_LAYERS
        ):
            if _calls_itself(node):
                found.append(Offender(rel, node.lineno, f"recursive function {node.name}"))
    return sorted(set(found))


def _calls_itself(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A direct call to its own name, plain or as ``self.``/``cls.`` method (ADR-0022)."""
    for node in ast.walk(function):
        if not isinstance(node, ast.Call):
            continue
        callee = node.func
        if isinstance(callee, ast.Name) and callee.id == function.name:
            return True
        if (
            isinstance(callee, ast.Attribute)
            and callee.attr == function.name
            and isinstance(callee.value, ast.Name)
            and callee.value.id in ("self", "cls")
        ):
            return True
    return False


def scan_tree(root: Path) -> tuple[list[Offender], int]:
    """Scan root/src/prscope; offender paths are repository-relative. Returns (offenders, files)."""
    package = root / PACKAGE
    files = sorted(package.rglob("*.py")) if package.is_dir() else []
    offenders: list[Offender] = []
    for file in files:
        rel = file.relative_to(package).as_posix()
        for found in scan_source(rel, file.read_bytes()):
            offenders.append(
                Offender(f"{PACKAGE.as_posix()}/{found.path}", found.line, found.message)
            )
    return sorted(offenders), len(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    offenders, scanned = scan_tree(Path(args.root))
    if scanned == 0:
        print(f"static-only FAIL: no Python files under {PACKAGE.as_posix()}/ (wrong --root?)")
        return 1
    for offender in offenders:
        print(offender)
    if offenders:
        print(f"static-only FAIL: {len(offenders)} offenders in {scanned} files")
        return 1
    print(f"static-only OK: {scanned} files, 0 offenders")
    return 0


if __name__ == "__main__":
    sys.exit(main())
