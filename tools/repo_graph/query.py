#!/usr/bin/env python3
"""Explain one file: purpose, layer, imports, dependents and the workflows that reach it.

Usage: python tools/repo_graph/query.py <file> [--root DIR]
"""
from __future__ import annotations

import argparse
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import build, is_workflow, node_layer  # noqa: E402


def reach(start: str, adjacency: dict[str, set[str]]) -> set[str]:
    seen, queue = {start}, deque([start])
    while queue:
        for nxt in adjacency.get(queue.popleft(), ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    seen.discard(start)
    return seen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    g = build(root)

    raw = Path(args.file)
    rel = (raw.resolve().relative_to(root) if raw.is_absolute() else raw).as_posix().removeprefix("./")
    if rel not in g.node_of:  # Windows users may type another case
        rel = next((f for f in g.node_of if f.lower() == rel.lower()), rel)
    if rel not in g.node_of:
        print(f"not in the graph: {rel} (not tracked, ignored, or missing)", file=sys.stderr)
        return 2
    node = g.node_of[rel]

    forward: dict[str, set[str]] = {}
    backward: dict[str, set[str]] = {}
    for a, b, _ in g.edges:
        forward.setdefault(a, set()).add(b)
        backward.setdefault(b, set()).add(a)
    direct_in = sorted(backward.get(node, set()))
    transitive_in = sorted(reach(node, backward) - set(direct_in))
    reached_by = sorted(
        n for n in g.members
        if any(is_workflow(f) for f in g.members[n]) and node in reach(n, forward)
    )

    def show(title: str, items: list[str]) -> None:
        print(f"{title} ({len(items)}):")
        for item in items or ["(none)"]:
            print(f"  {item}")

    print(f"file:    {rel}" + (f"  (in vendored node {node})" if node != rel else ""))
    print(f"purpose: {g.purpose(node) or '(missing)'}")
    print(f"layer:   {node_layer(node)}")
    show("imports", [f"{b}  [{k}]" for a, b, k in sorted(g.edges) if a == node])
    show("modules", sorted(g.modules.get(node, set())))
    show("imported by", [f"{a}  [{k}]" for a, b, k in sorted(g.edges) if b == node])
    show("transitive dependents (beyond direct)", transitive_in)
    show("reached from workflows/actions", reached_by)
    return 0


if __name__ == "__main__":
    sys.exit(main())
