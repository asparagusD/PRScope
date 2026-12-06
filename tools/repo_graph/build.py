#!/usr/bin/env python3
"""Build the repository graph: docs/repo-graph/graph.json and REPO_MAP.md.

Development tooling only, deliberately small and naive; it is NOT the
product. Standard library only (Python 3.11+). Python files are parsed with
`ast` and never executed or imported.

Usage: python tools/repo_graph/build.py [--root DIR]
"""
from __future__ import annotations

import argparse
import ast
import json
import posixpath
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

GRAPH_PATH = "docs/repo-graph/graph.json"
MAP_PATH = "docs/repo-graph/REPO_MAP.md"
PURPOSES_PATH = "docs/repo-graph/purposes.json"

LAYERS = [
    "cli", "pipeline", "analysis", "model", "git", "github", "reporting",
    "package", "web", "actions", "tools", "tests", "docs", "claude", "meta",
]
SPINE = ["cli", "pipeline", "analysis", "model"]
PRODUCT_SUBPACKAGES = {"pipeline", "analysis", "model", "git", "github", "reporting"}
JS_EXTS = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx")
JS_RESOLVE_EXTS = (".ts", ".js", ".mjs", ".cjs", ".tsx", ".jsx", ".svelte", ".astro", ".json", ".css")
# Only vendored folders may share one "/**" purpose: the skills, and the copies of the Stageshow
# kit and its filming scripts that the home page's demo is built and filmed with (ADR-0050).
GROUP_ALLOWED = (".claude/skills/", "web/site/src/demos/kit/", "web/site/src/demos/scripts/")
COMMAND_FILES = {".mcp.json", ".claude/settings.json", "pyproject.toml"}
COMMAND_BASENAMES = {"package.json", "Makefile"}
COMMAND_EXTS = (".sh", ".ps1")
DATA_EXTS = (".html", ".js", ".css", ".json", ".svg", ".txt", ".toml", ".woff2")


# ---------------------------------------------------------------- utilities

def glob_regex(pattern: str) -> re.Pattern[str]:
    """Translate a path glob (`*`, `?`, `**`) into an anchored regex."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("/**", i) and i + 3 == len(pattern):
            out.append("(?:/.*)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def glob_match(path: str, patterns: list[str]) -> bool:
    return any(glob_regex(p).match(path) for p in patterns)


def read_text(root: Path, path: str) -> str:
    data = (root / path).read_bytes()
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def git_files(root: Path) -> list[str]:
    """Tracked files plus untracked, non-ignored files, as POSIX paths."""

    def run(*args: str) -> list[str]:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, check=True).stdout
        return [p.decode("utf-8") for p in out.split(b"\0") if p]

    names = set(run("ls-files", "-z", "--cached"))
    names |= set(run("ls-files", "-z", "--others", "--exclude-standard"))
    files = {n.replace("\\", "/") for n in names}
    return sorted(f for f in files if (root / f).is_file())


def layer_of(path: str) -> str:
    if path.startswith("src/prscope/"):
        head = path[len("src/prscope/"):].split("/", 1)[0]
        if head in ("cli", "cli.py", "__main__.py"):
            return "cli"
        name = head[:-3] if head.endswith(".py") else head
        return name if name in PRODUCT_SUBPACKAGES else "package"
    if path.startswith("src/"):
        return "package"
    if path.startswith(".claude/"):
        return "claude"
    if path.startswith("web/"):
        return "web"
    if path.startswith((".github/", "actions/")) or posixpath.basename(path) in ("action.yml", "action.yaml"):
        return "actions"
    if path.startswith("tools/"):
        return "tools"
    if path.startswith("tests/"):
        return "tests"
    if path.startswith("docs/"):
        return "docs"
    return "meta"


def is_workflow(path: str) -> bool:
    in_workflow_dir = path.startswith((".github/workflows/", "examples/workflows/"))
    return (in_workflow_dir and path.endswith((".yml", ".yaml"))) or \
        posixpath.basename(path) in ("action.yml", "action.yaml")


def runs_commands(path: str) -> bool:
    """Files whose text is executed as commands (scanned for tools/ scripts and CLIs)."""
    return (is_workflow(path) or path in COMMAND_FILES or path.endswith(COMMAND_EXTS)
            or posixpath.basename(path) in COMMAND_BASENAMES)


def is_test_file(path: str) -> bool:
    """pytest test modules: test_*.py / *_test.py inside a tests/ or test/ directory."""
    base = posixpath.basename(path)
    in_tests = any(part in ("tests", "test") for part in path.split("/")[:-1])
    return in_tests and path.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py"))


# ------------------------------------------------------------------ model

@dataclass
class Graph:
    root: Path
    files: list[str]
    purposes: dict[str, str]
    node_of: dict[str, str] = field(default_factory=dict)        # file -> node id
    members: dict[str, list[str]] = field(default_factory=dict)  # node id -> files
    edges: set[tuple[str, str, str]] = field(default_factory=set)  # (from, to, kind)
    modules: dict[str, set[str]] = field(default_factory=dict)   # node id -> imported names
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)               # configuration errors (fail check)
    unparsed: list[str] = field(default_factory=list)             # first-party .py files ast cannot parse
    missing: list[str] = field(default_factory=list)              # files without purpose
    stale_keys: list[str] = field(default_factory=list)

    def add_edge(self, src_file: str, dst_file: str, kind: str) -> None:
        a, b = self.node_of[src_file], self.node_of[dst_file]
        if a != b:
            self.edges.add((a, b, kind))

    def add_module(self, src_file: str, name: str) -> None:
        self.modules.setdefault(self.node_of[src_file], set()).add(name)

    def purpose(self, node: str) -> str:
        return self.purposes.get(node, "")


def load_purposes(root: Path) -> dict[str, str]:
    p = root / PURPOSES_PATH
    if not p.is_file():
        return {}
    return json.loads(read_text(root, PURPOSES_PATH))


def assign_nodes(g: Graph) -> None:
    groups = []
    for key in g.purposes:
        if key.endswith("/**"):
            if key.startswith(GROUP_ALLOWED) or f"{key[:-3]}/" in GROUP_ALLOWED:
                groups.append(key[:-3])
            else:
                g.errors.append(f"folder purpose key outside {GROUP_ALLOWED}: {key}")
    groups.sort(key=len, reverse=True)
    used: set[str] = set()
    for f in g.files:
        node = f
        if f not in g.purposes:
            for prefix in groups:
                if f.startswith(prefix + "/"):
                    node = prefix + "/**"
                    break
        if not g.purposes.get(node, "").strip():
            g.missing.append(f)
        used.add(node)
        g.node_of[f] = node
        g.members.setdefault(node, []).append(f)
    g.stale_keys = sorted(k for k in g.purposes if k not in used)


def first_party(g: Graph) -> list[str]:
    """Files whose content is analysed (vendored folder members are not)."""
    return [f for f in g.files if not g.node_of[f].endswith("/**")]


# ------------------------------------------------------------------ Python

class PyIndex:
    """Dotted module name -> file, per root: "src/" and the repository root "".

    Resolution follows SPEC section 9: the importer's own root wins, parent
    packages' __init__.py files get edges of kind "python-init", and a name that
    matches no file is unresolved (no fallback to the longest existing prefix).
    """

    ROOTS = ("src/", "")

    def __init__(self, files: list[str]):
        self.by_root: dict[str, dict[str, str]] = {r: {} for r in self.ROOTS}
        for f in files:
            if not f.endswith((".py", ".pyi")):
                continue
            for root in self.ROOTS:
                if root and not f.startswith(root):
                    continue
                name = self.name_for(f[len(root):])
                if not name:
                    continue
                if f.endswith(".pyi"):  # a .py file wins over a stub with the same name
                    self.by_root[root].setdefault(name, f)
                else:
                    self.by_root[root][name] = f
        self.files = set(files)
        self.tops = {n.split(".")[0] for r in self.by_root.values() for n in r}

    @staticmethod
    def name_for(rel: str) -> str:
        stem = rel[:-4] if rel.endswith(".pyi") else rel[:-3]
        parts = stem.split("/")
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if not parts or not all(p.isidentifier() for p in parts):
            return ""
        return ".".join(parts)

    @staticmethod
    def root_of(path: str) -> str:
        return "src/" if path.startswith("src/") else ""

    def own(self, path: str) -> tuple[str, bool]:
        rel = path[len(self.root_of(path)):]
        return self.name_for(rel), posixpath.basename(path) in ("__init__.py", "__init__.pyi")

    def find(self, name: str, importer: str) -> str | None:
        own = self.root_of(importer)
        for root in (own, *[r for r in self.ROOTS if r != own]):
            if name in self.by_root[root]:
                return self.by_root[root][name]
        return None

    def sibling(self, name: str, importer: str) -> str | None:
        """A script's own directory is on sys.path (tools/, tests/), never for src/."""
        if importer.startswith("src/"):
            return None
        stem = posixpath.join(posixpath.dirname(importer), *name.split("."))
        for cand in (stem + ".py", stem + "/__init__.py"):
            if cand in self.files:
                return cand
        return None


def python_edges(g: Graph, idx: PyIndex, path: str, data: bytes, fixtures: dict[str, dict[str, str]]) -> None:
    try:
        tree = ast.parse(data, filename=path)  # bytes: honours a BOM and PEP 263 coding lines
    except (SyntaxError, ValueError) as exc:
        g.unparsed.append(f"{path}: {type(exc).__name__}")
        return
    mod, is_pkg = idx.own(path)
    package = mod if is_pkg else mod.rpartition(".")[0]

    def edge(target: str | None, kind: str) -> None:
        if target and target != path:
            g.add_edge(path, target, kind)

    def parents(name: str) -> None:
        parts = name.split(".")
        for i in range(1, len(parts)):
            edge(idx.find(".".join(parts[:i]), path), "python-init")

    def resolve_import(name: str, lineno: int) -> None:
        """`import a.b.c`: the module itself plus its parent packages' __init__."""
        g.add_module(path, name)
        target = idx.find(name, path)
        if target:
            edge(target, "python")
            parents(name)
        elif (sib := idx.sibling(name, path)):
            edge(sib, "python-sibling")
        elif name.split(".")[0] in idx.tops:
            g.warnings.append(f"{path}:{lineno}: unresolved internal import {name}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                resolve_import(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".") if package else []
                if node.level > len(parts):
                    g.warnings.append(f"{path}:{node.lineno}: relative import beyond top-level package")
                    continue
                parts = parts[: len(parts) - (node.level - 1)]
                base = ".".join(parts + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            g.add_module(path, base)
            base_file = idx.find(base, path)
            linked_base = False
            for alias in node.names:
                full = f"{base}.{alias.name}"
                sub = idx.find(full, path) if alias.name != "*" else None
                if sub:  # `from a.b import c` where a/b/c.py exists
                    g.add_module(path, full)
                    edge(sub, "python")
                    parents(full)  # a/__init__.py and a/b/__init__.py both run first
                else:
                    if alias.name != "*" and alias.name[:1].islower():
                        g.add_module(path, full)  # maybe a submodule we cannot see (http.client)
                    linked_base = True
            if linked_base:
                if base_file:
                    edge(base_file, "python")
                    parents(base)
                elif not node.level and (sib := idx.sibling(base, path)):
                    edge(sib, "python-sibling")
                elif base.split(".")[0] in idx.tops:
                    g.warnings.append(f"{path}:{node.lineno}: unresolved internal import {base}")
        elif isinstance(node, ast.Call):
            dynamic_import(g, path, node)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            string_ref(g, path, node.value)

    if is_test_file(path):
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test"):
                for arg in fn.args.args + fn.args.kwonlyargs:
                    owner = fixture_owner(fixtures, path, arg.arg)
                    if owner:
                        g.add_edge(path, owner, "fixture")


def dynamic_import(g: Graph, path: str, call: ast.Call) -> None:
    """Record `importlib.import_module("x")` and `__import__("x")` with a literal name."""
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
    if name not in ("import_module", "__import__") or not call.args:
        return
    arg = call.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and not arg.value.startswith("."):
        g.add_module(path, arg.value)
    else:
        g.warnings.append(f"{path}:{call.lineno}: dynamic import with a computed name")


def string_ref(g: Graph, path: str, value: str) -> None:
    value = value.strip()
    if not value or len(value) > 200 or "\n" in value:
        return
    norm = posixpath.normpath(value.replace("\\", "/")).removeprefix("./")
    if norm in g.node_of and norm != path:
        g.add_edge(path, norm, "path-ref")
        return
    if path.startswith("src/") and norm.endswith(DATA_EXTS) and not norm.startswith(".."):
        for f in g.files:
            if f.startswith("src/") and not f.endswith(".py") and (f.endswith("/" + norm)):
                g.add_edge(path, f, "package-data")


def collect_fixtures(g: Graph, files: list[str]) -> dict[str, dict[str, str]]:
    """conftest directory -> {fixture name: conftest path}."""
    out: dict[str, dict[str, str]] = {}
    for f in files:
        if posixpath.basename(f) != "conftest.py":
            continue
        try:
            tree = ast.parse((g.root / f).read_bytes(), filename=f)
        except (SyntaxError, ValueError):
            continue
        names = out.setdefault(posixpath.dirname(f), {})
        for fn in tree.body:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                _decorator_name(d) == "fixture" for d in fn.decorator_list
            ):
                names[fn.name] = f
    return out


def _decorator_name(node: ast.expr) -> str:
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def fixture_owner(fixtures: dict[str, dict[str, str]], path: str, name: str) -> str | None:
    d = posixpath.dirname(path)
    while True:
        if name in fixtures.get(d, {}):
            return fixtures[d][name]
        if not d:
            return None
        d = posixpath.dirname(d)


# --------------------------------------------------------------- JS and TS

JS_IMPORT = re.compile(
    r"""(?:\b(?:import|export)\s[^'"`;]*?\bfrom\s*['"]([^'"]+)['"])"""
    r"""|(?:\bimport\s*['"]([^'"]+)['"])"""
    r"""|(?:\bimport\s*\(\s*['"]([^'"]+)['"]\s*\))"""
    r"""|(?:\brequire\s*\(\s*['"]([^'"]+)['"]\s*\))"""
)


def script_source(path: str, text: str) -> str:
    if path.endswith(".svelte"):
        return "\n".join(re.findall(r"<script\b[^>]*>(.*?)</script>", text, re.S))
    if path.endswith(".astro"):
        m = re.match(r"\s*---\n(.*?)\n---", text, re.S)
        front = m.group(1) if m else ""
        return front + "\n" + "\n".join(re.findall(r"<script\b[^>]*>(.*?)</script>", text, re.S))
    return text


def strip_js_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"(^|[\s;{}])//[^\n]*", r"\1", src)


Alias = tuple[str, str, str, bool]  # (config dir, alias prefix, target prefix, is_wildcard)


def load_aliases(g: Graph, files: list[str]) -> list[Alias]:
    """Path aliases from tsconfig/jsconfig `paths`; each applies below its own config's directory."""
    aliases: list[Alias] = []
    for f in files:
        if posixpath.basename(f) not in ("tsconfig.json", "jsconfig.json"):
            continue
        raw = strip_js_comments(read_text(g.root, f))
        raw = re.sub(r",(\s*[}\]])", r"\1", raw)
        try:
            opts = json.loads(raw).get("compilerOptions", {})
        except json.JSONDecodeError:
            g.warnings.append(f"{f}: not parsed as JSON")
            continue
        base = posixpath.normpath(posixpath.join(posixpath.dirname(f), opts.get("baseUrl", ".")))
        for key, targets in sorted(opts.get("paths", {}).items()):
            if not targets:
                continue
            wild = key.endswith("/*")
            tgt = posixpath.normpath(posixpath.join(base, targets[0].removesuffix("/*").removesuffix("*")))
            aliases.append((posixpath.dirname(f), key.removesuffix("*"), tgt.removeprefix("./"), wild))
    # nearest config first, so a nested project's aliases win over the parent's
    aliases.sort(key=lambda a: (-len(a[0]), a[0], a[1]))
    return aliases


def resolve_js(g: Graph, path: str, spec: str, aliases: list[Alias]) -> str | None:
    # A Vite query ("./file.yml?raw", "./x.svg?url") names the same file.
    spec = spec.split("?", 1)[0]
    base: str | None = None
    if spec.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))
    else:
        for cfg_dir, prefix, target, wild in aliases:
            if cfg_dir and not path.startswith(cfg_dir + "/"):
                continue
            if (wild and spec.startswith(prefix)) or spec == prefix:
                rest = spec[len(prefix):] if wild else ""
                base = posixpath.normpath(posixpath.join(target, rest)) if rest else target
                break
    if base is None:
        return None
    cands = [base] + [base + e for e in JS_RESOLVE_EXTS]
    cands += [base + "/index" + e for e in (".ts", ".js", ".mjs")]
    if base.endswith(".js"):
        cands.append(base[:-3] + ".ts")
    for c in cands:
        if c in g.node_of:
            return c
    return None


def package_name(spec: str) -> str:
    if spec.startswith("node:"):
        return spec
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


def js_edges(g: Graph, path: str, text: str, aliases: list[tuple[str, str, bool]]) -> None:
    src = strip_js_comments(script_source(path, text))
    for m in JS_IMPORT.finditer(src):
        spec = next(s for s in m.groups() if s)
        target = resolve_js(g, path, spec, aliases)
        if target:
            if target != path:
                g.add_edge(path, target, "js")
        elif not spec.startswith((".", "/")):
            g.add_module(path, package_name(spec))
        else:
            g.warnings.append(f"{path}: unresolved import {spec!r}")


# ------------------------------------------ workflows, commands, pyproject

def console_scripts(g: Graph, idx: PyIndex) -> dict[str, str]:
    if "pyproject.toml" not in g.node_of:
        return {}
    try:
        data = tomllib.loads(read_text(g.root, "pyproject.toml"))
    except tomllib.TOMLDecodeError:
        g.warnings.append("pyproject.toml: not parsed")
        return {}
    project = data.get("project", {})
    groups = [project.get("scripts", {}), project.get("gui-scripts", {})]
    groups += list(project.get("entry-points", {}).values())
    scripts: dict[str, str] = {}
    for group in groups:
        for name, ref in group.items():
            module = ref.split(":", 1)[0].strip()
            target = idx.find(module, "src/")
            if target:
                g.add_edge("pyproject.toml", target, "entrypoint")
                scripts[name] = target
            else:
                g.warnings.append(f"pyproject.toml: entry point {name} -> {module} matches no file")
    pkg_data = data.get("tool", {}).get("setuptools", {}).get("package-data", {})
    for pkg, globs in pkg_data.items():
        pdir = "src/" + pkg.replace(".", "/")
        for pat in globs:
            for f in g.files:
                if glob_regex(posixpath.join(pdir, pat)).match(f):
                    g.add_edge("pyproject.toml", f, "package-data")
    wheel = data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {}).get("wheel", {})
    for src_path in wheel.get("force-include", {}):
        hits = [f for f in g.files if f == src_path or f.startswith(src_path.rstrip("/") + "/")]
        for f in hits:
            g.add_edge("pyproject.toml", f, "package-data")
        if not hits:
            g.warnings.append(f"pyproject.toml: force-include {src_path} matches no listed file (build output?)")
    for pat in wheel.get("artifacts", []):
        for f in g.files:
            if glob_regex(pat.lstrip("/")).match(f):
                g.add_edge("pyproject.toml", f, "package-data")
    return scripts


TOOL_PATH = re.compile(r"(?<![\w./-])((?:tools|scripts)/[\w./-]+\.(?:py|mjs|js|sh|ps1))")
USES_LOCAL = re.compile(r"\buses:\s*['\"]?\./([^\s'\"@#]*)")
PY_MODULE = re.compile(r"\bpython[\d.]*\s+-m\s+([\w.]+)")


def command_edges(g: Graph, idx: PyIndex, path: str, text: str, scripts: dict[str, str]) -> None:
    for m in TOOL_PATH.finditer(text):
        if m.group(1) in g.node_of and m.group(1) != path:
            g.add_edge(path, m.group(1), "command")
    if not is_workflow(path):
        return
    for m in USES_LOCAL.finditer(text):
        ref = posixpath.normpath(m.group(1) or ".")
        cands = [ref] + [posixpath.normpath(posixpath.join(ref, a)) for a in ("action.yml", "action.yaml")]
        for cand in cands:
            if cand in g.node_of:
                g.add_edge(path, cand, "uses")
                break
        else:
            g.warnings.append(f"{path}: local action ./{ref} not found")
    for m in PY_MODULE.finditer(text):
        target = idx.find(m.group(1), "src/")
        if target:
            g.add_edge(path, target, "command")
    for name, target in scripts.items():
        if re.search(r"(?<![\w./-])" + re.escape(name) + r"(?=\s|$|['\"])", text, re.M):
            g.add_edge(path, target, "command")


# ------------------------------------------------------------------- build

def build(root: Path) -> Graph:
    root = root.resolve()
    g = Graph(root=root, files=git_files(root), purposes=load_purposes(root))
    assign_nodes(g)
    own = first_party(g)
    idx = PyIndex(own)
    fixtures = collect_fixtures(g, own)
    aliases = load_aliases(g, own)
    scripts = console_scripts(g, idx)
    for f in own:
        if f.endswith((".py", ".pyi")):
            python_edges(g, idx, f, (root / f).read_bytes(), fixtures)
        elif f.endswith(JS_EXTS + (".svelte", ".astro")):
            js_edges(g, f, read_text(root, f), aliases)
        if runs_commands(f):
            command_edges(g, idx, f, read_text(root, f), scripts)
    return g


def node_layer(node: str) -> str:
    return layer_of(node[:-3] if node.endswith("/**") else node)


def graph_dict(g: Graph) -> dict:
    nodes = []
    for node in sorted(g.members):
        entry = {"id": node, "layer": node_layer(node), "purpose": g.purpose(node)}
        if node.endswith("/**"):
            entry["files"] = len(g.members[node])
        if g.modules.get(node):
            # Every module name the file imports (Python dotted names, JS package names);
            # check.py matches its rules against these.
            entry["modules"] = sorted(g.modules[node])
        nodes.append(entry)
    edges = [{"from": a, "to": b, "kind": k} for a, b, k in sorted(g.edges)]
    return {"schema": 1, "generator": "tools/repo_graph/build.py", "nodes": nodes, "edges": edges}


def graph_json(g: Graph) -> str:
    return json.dumps(graph_dict(g), indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- REPO_MAP

def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def tree_lines(g: Graph) -> list[str]:
    tree: dict = {}
    for node in sorted(g.members):
        is_group = node.endswith("/**")
        parts = (node[:-3] if is_group else node).split("/")
        cur = tree
        for p in parts[:-1]:
            cur = cur.setdefault(p + "/", {})
        leaf = parts[-1] + ("/" if is_group else "")
        cur[leaf] = f"vendored, {len(g.members[node])} files" if is_group else None
    lines = ["."]

    def walk(d: dict, prefix: str) -> None:
        keys = sorted(d, key=lambda k: (not k.endswith("/") or isinstance(d[k], str), k))
        for i, k in enumerate(keys):
            last = i == len(keys) - 1
            note = f"  ({d[k]})" if isinstance(d[k], str) else ""
            lines.append(f"{prefix}{'└── ' if last else '├── '}{k}{note}")
            if isinstance(d[k], dict):
                walk(d[k], prefix + ("    " if last else "│   "))

    walk(tree, "")
    return lines


def mermaid_lines(g: Graph) -> list[str]:
    counts = {layer: 0 for layer in LAYERS}
    for node in g.members:
        counts[node_layer(node)] += 1
    between: dict[tuple[str, str], int] = {}
    for a, b, _ in g.edges:
        la, lb = node_layer(a), node_layer(b)
        if la != lb:
            between[(la, lb)] = between.get((la, lb), 0) + 1
    side = [layer for layer in LAYERS if layer not in SPINE]
    lines = ["flowchart LR"]
    lines.append('  subgraph core["Product core"]')
    lines.append("    direction LR")
    for layer in SPINE:
        lines.append(f'    {layer}["{layer} ({counts[layer]})"]')
    lines.append("  end")
    lines.append('  subgraph beside["Beside the core"]')
    lines.append("    direction TB")
    for layer in side:
        lines.append(f'    {layer}["{layer} ({counts[layer]})"]')
    lines.append("  end")
    for a, b in zip(SPINE, SPINE[1:]):
        if (a, b) not in between:
            lines.append(f"  {a} -.-> {b}")
    for (a, b), n in sorted(between.items()):
        lines.append(f"  {a} -->|{n}| {b}")
    return lines


def repo_map(g: Graph) -> str:
    out_edges: dict[str, list[str]] = {}
    in_edges: dict[str, list[str]] = {}
    for a, b, _ in sorted(g.edges):
        out_edges.setdefault(a, [])
        in_edges.setdefault(b, [])
        if b not in out_edges[a]:
            out_edges[a].append(b)
        if a not in in_edges[b]:
            in_edges[b].append(a)
    kinds = sorted({k for _, _, k in g.edges})
    lines = [
        "# Repository map",
        "",
        "Generated by `python tools/dev.py graph` (tools/repo_graph/build.py). Do not edit by hand;",
        "`python tools/dev.py graph-check` fails when this file is stale. Untracked, non-ignored files",
        "are included, so run both from a clean working tree before committing.",
        "",
        f"{len(g.files)} files in {len(g.members)} nodes ({sum(1 for n in g.members if n.endswith('/**'))} vendored folders),"
        f" {len(g.edges)} edges. Edge kinds present: {', '.join(kinds) if kinds else 'none'}.",
        "",
        "## Directory tree",
        "",
        "```text",
        *tree_lines(g),
        "```",
        "",
        "## Layers",
        "",
        "Arrows are observed edges between layers, labelled with their count; dashed arrows are the",
        "intended cli → pipeline → analysis → model spine where no edge exists yet.",
        "",
        "```mermaid",
        *mermaid_lines(g),
        "```",
        "",
        "## Inventory",
        "",
        "| Path | Layer | Purpose | Imports | Imported by |",
        "|---|---|---|---|---|",
    ]
    for node in sorted(g.members):
        imports = ", ".join(f"`{t}`" for t in out_edges.get(node, [])) or "—"
        users = ", ".join(f"`{t}`" for t in in_edges.get(node, [])) or "—"
        purpose = g.purpose(node) or "**MISSING PURPOSE**"
        lines.append(f"| `{node}` | {node_layer(node)} | {_cell(purpose)} | {imports} | {users} |")
    return "\n".join(lines) + "\n"


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    g = build(root)
    write(root, GRAPH_PATH, graph_json(g))
    write(root, MAP_PATH, repo_map(g))
    for w in g.warnings:
        print(f"warning: {w}", file=sys.stderr)
    for f in g.missing:
        print(f"missing purpose: {f}", file=sys.stderr)
    print(f"graph: {len(g.files)} files, {len(g.members)} nodes, {len(g.edges)} edges, "
          f"{len(g.missing)} without purpose -> {GRAPH_PATH}, {MAP_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
