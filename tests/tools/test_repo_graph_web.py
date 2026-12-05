"""The repo graph reads .svelte and .astro imports and enforces the web layer rules (C9.1)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

TOOL_DIR = Path(__file__).resolve().parents[2] / "tools" / "repo_graph"


def _load(name: str) -> ModuleType:
    sys.path.insert(0, str(TOOL_DIR))
    spec = importlib.util.spec_from_file_location(f"repo_graph_{name}", TOOL_DIR / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("check")
build = sys.modules["build"]  # check.py imports build.py by that name from its own folder
RULES = json.loads((TOOL_DIR / "rules.json").read_text(encoding="utf-8"))["rules"]

TSCONFIG = '{"compilerOptions": {"paths": {"$web/*": ["./src/*"]}}}'
SITE_TSCONFIG = (
    '{"extends": "astro/tsconfigs/strictest",'
    ' "compilerOptions": {"paths": {"$web/*": ["../src/*"]}}}'
)


def _script(statement: str, attrs: str = 'lang="ts"') -> str:
    return f"<script {attrs}>\n  import {statement};\n</script>\n"


def _graph(tmp_path: Path, files: dict[str, str]) -> Any:  # build.Graph, loaded by path
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    g = build.Graph(root=tmp_path, files=sorted(files), purposes={})
    build.assign_nodes(g)
    aliases = build.load_aliases(g, g.files)
    for f in g.files:
        if f.endswith(build.JS_EXTS + (".svelte", ".astro")):
            build.js_edges(g, f, build.read_text(tmp_path, f), aliases)
    return g


def test_svelte_instance_and_module_scripts_are_both_read(tmp_path: Path) -> None:
    component = (
        _script('{ x } from "./x"', attrs='module lang="ts"')
        + _script('B from "$web/ui/B.svelte"')
        + "<B />\n"
    )
    g = _graph(
        tmp_path,
        {
            "web/tsconfig.json": TSCONFIG,
            "web/src/ui/A.svelte": component,
            "web/src/ui/B.svelte": "<p>b</p>\n",
            "web/src/ui/x.ts": "export const x = 1;\n",
        },
    )
    assert ("web/src/ui/A.svelte", "web/src/ui/x.ts", "js") in g.edges
    assert ("web/src/ui/A.svelte", "web/src/ui/B.svelte", "js") in g.edges


def test_astro_frontmatter_with_crlf_line_ends_resolves_the_site_alias(tmp_path: Path) -> None:
    page = "\r\n".join(
        ["---", 'import V from "$web/ui/V.svelte";', 'import { gsap } from "gsap";', "---"]
    )
    g = _graph(
        tmp_path,
        {
            "web/tsconfig.json": TSCONFIG,
            "web/site/tsconfig.json": SITE_TSCONFIG,
            "web/site/src/pages/index.astro": page + "\r\n<V />\r\n",
            "web/src/ui/V.svelte": "<span>v</span>\n",
        },
    )
    assert ("web/site/src/pages/index.astro", "web/src/ui/V.svelte", "js") in g.edges
    assert "gsap" in g.modules["web/site/src/pages/index.astro"]
    assert check.rule_violations(g, RULES) == []


def test_a_vite_query_import_resolves_to_its_file(tmp_path: Path) -> None:
    page = '---\nimport file from "../../../../examples/simple/prscope.yml?raw";\n---\n'
    g = _graph(
        tmp_path,
        {
            "web/site/src/pages/index.astro": page,
            "examples/simple/prscope.yml": "name: PRScope\n",
        },
    )
    assert ("web/site/src/pages/index.astro", "examples/simple/prscope.yml", "js") in g.edges
    assert g.warnings == []


def test_web_layer_rules_refuse_the_forbidden_edges(tmp_path: Path) -> None:
    g = _graph(
        tmp_path,
        {
            "web/tsconfig.json": TSCONFIG,
            "web/src/plot/Plot.svelte": _script('App from "$web/explorer/App.svelte"'),
            "web/src/ui/Chip.svelte": _script('P from "$web/plot/Plot.svelte"'),
            "web/src/motion/tween.ts": 'import { gsap } from "gsap";\nexport const g = gsap;\n',
            "web/src/explorer/App.svelte": _script('"../../site/src/x"'),
            "web/site/src/x.ts": "export {};\n",
        },
    )
    found = "\n".join(check.rule_violations(g, RULES))
    assert "web/src/plot/Plot.svelte imports web/src/explorer/App.svelte" in found
    assert "web/src/ui/Chip.svelte imports web/src/plot/Plot.svelte" in found
    assert "web/src/motion/tween.ts imports gsap" in found
    assert "web/src/explorer/App.svelte imports web/site/src/x.ts" in found
