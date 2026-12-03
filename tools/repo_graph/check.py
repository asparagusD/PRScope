#!/usr/bin/env python3
"""Fail when the repo graph is stale, a file lacks a purpose, or a rule is broken.

Regenerates graph.json and REPO_MAP.md in memory, compares them with disk,
checks purposes and the forbidden-edge rules in rules.json. Exit 1 on any
failure, 0 otherwise; always prints a one-line summary last.

Usage: python tools/repo_graph/check.py [--root DIR] [--rules FILE] [--only-rules]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import GRAPH_PATH, MAP_PATH, Graph, build, glob_match, graph_json, read_text, repo_map  # noqa: E402

DEFAULT_RULES = Path(__file__).resolve().parent / "rules.json"


def _matches(name: str, prefixes: list[str]) -> bool:
    return any(name == p or name.startswith(p + ".") for p in prefixes)


def rule_violations(g: Graph, rules: list[dict]) -> list[str]:
    out: list[str] = []
    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    edges_from: dict[str, list[tuple[str, str]]] = {}
    for a, b, kind in g.edges:
        edges_from.setdefault(a, []).append((b, kind))
    for node in sorted(g.members):
        if node.endswith("/**"):
            continue
        names = sorted(g.modules.get(node, set()))
        for rule in rules:
            if not glob_match(node, rule["from"]) or glob_match(node, rule.get("except_from", [])):
                continue
            for name in names:
                if _matches(name, rule.get("forbid_modules", [])):
                    out.append(f"{node} imports {name}  [{rule['name']}]")
            for target, kind in sorted(edges_from.get(node, [])):
                if kind in ("python", "js") and glob_match(target, rule.get("forbid_paths", [])):
                    out.append(f"{node} imports {target}  [{rule['name']}]")
            if "allow_only" in rule and node.endswith(".py"):
                for name in names:
                    top = name.split(".")[0]
                    if name == "prscope":  # the base of `from prscope import model`; the submodule is checked
                        continue
                    if top == "prscope":
                        if not _matches(name, rule["allow_only"]):
                            out.append(f"{node} imports {name}  [{rule['name']}]")
                    elif top not in stdlib:
                        out.append(f"{node} imports third-party {name}  [{rule['name']}]")
    return sorted(set(out))


def _top_dir(pattern: str) -> str | None:
    """The literal first path segment of a glob, or None when it is itself a wildcard."""
    first = pattern.split("/", 1)[0]
    return None if any(c in first for c in "*?[") else first


def dead_rules(g: Graph, rules: list[dict]) -> list[str]:
    """A rule whose 'from' matches no file has silently stopped working.

    A rule only counts once the top-level directory it governs has files (src/ from C2,
    web/ from C9), so rules written ahead of their layer are not reported early.
    """
    files = [n for n in g.members if not n.endswith("/**")]

    def live(rule: dict) -> bool:
        for pattern in rule["from"]:
            top = _top_dir(pattern)
            if top is None or any(f.startswith(top + "/") for f in files):
                return True
        return False

    return [f"rule matches no file: {r['name']} (from {r['from']})"
            for r in rules if live(r) and not any(glob_match(f, r["from"]) for f in files)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    ap.add_argument("--only-rules", action="store_true", help="skip drift and purpose checks")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    g = build(root)
    rules = json.loads(Path(args.rules).read_text(encoding="utf-8"))["rules"]

    problems: list[str] = []
    if not args.only_rules:
        for rel, fresh in ((GRAPH_PATH, graph_json(g)), (MAP_PATH, repo_map(g))):
            disk = read_text(root, rel) if (root / rel).is_file() else None
            if disk != fresh:
                problems.append(f"stale: {rel} (run `python tools/dev.py graph`)")
        problems += [f"no purpose: {f}" for f in g.missing]
        for key in g.stale_keys:
            print(f"warning: purpose key matches no file: {key}")
        problems += [f"config: {e}" for e in g.errors]
        problems += [f"not parsed: {u}" for u in g.unparsed
                     if u.startswith(("src/", "tests/", "tools/"))]
    violations = rule_violations(g, rules)
    problems += [f"forbidden edge: {v}" for v in violations]
    problems += dead_rules(g, rules)

    for w in g.warnings:
        print(f"warning: {w}")
    for p in problems:
        print(p)
    stale = sum(p.startswith("stale:") for p in problems)
    status = "FAIL" if problems else "OK"
    print(f"graph-check {status}: {len(g.files)} files, {len(g.edges)} edges, "
          f"{len(g.missing) if not args.only_rules else 0} without purpose, {stale} stale outputs, "
          f"{len(violations)} forbidden edges ({len(rules)} rules)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
