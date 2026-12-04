"""Differential self-check (C5.5, gate G3): PRScope's engine on this repository agrees with
docs/repo-graph/graph.json on every Python edge under src/ and tests/.

The two are independent implementations: tools/repo_graph/build.py imports nothing from
prscope (a forbidden-edge rule in tools/repo_graph/rules.json).

Both sides see the same tree. graph.json describes the working tree (tracked and untracked,
non-ignored files), and graph-check keeps it fresh. PRScope reads git objects only, so the
test commits the working tree, with `git add -A`, into a temporary bare repository that
borrows this repository's objects through `objects/info/alternates`. Nothing is written to
this repository. On a clean checkout (CI) that commit's tree is HEAD's.

Pairs are compared as (importer, imported file) with the kinds mapped (``import`` is
``python``, ``package-init`` is ``python-init``). Every difference must be an error in one
of them, fixed, or one of the documented differences below.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from prscope.pipeline import graph_at

ROOT = Path(__file__).resolve().parents[2]
SCOPE = ("src/", "tests/")
KINDS = {"import": "python", "package-init": "python-init"}

# Documented differences, by repo_graph edge kind, with the reason PRScope has no such edge.
JUSTIFIED_ONLY_IN_REPO_GRAPH = {
    "python-sibling": (
        "a script's or test's own directory on sys.path (pytest's rootdir insertion, "
        "`python tools/x.py`) is not modelled: PRScope resolves names against source roots "
        "only (IMPORT_RESOLUTION §1), so `from support.catalogue import X` in tests/ is external"
    ),
}


def _git(*args: str, env: dict[str, str] | None = None) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, check=True, env=env, timeout=120
    )
    return done.stdout.decode("utf-8").strip()


def _pin_src_root(scratch: Path, env: dict[str, str]) -> None:
    """Compare under repo_graph's model: `src` is the only root. The repository's own
    `[tool.prscope]` (C8.7 dogfood) adds `tests`, which resolves the `support` and
    `publish` helpers that repo_graph sees only as same-directory siblings, or not at all."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8").replace("\r\n", "\n")
    pinned = text.replace('source_roots = ["src", "tests"]', 'source_roots = ["src"]')
    assert pinned != text, "the dogfood roots line moved; update this pin"
    blob_file = scratch / "pyproject.toml"
    blob_file.write_bytes(pinned.encode("utf-8"))
    blob = _git("hash-object", "-w", str(blob_file), env=env)
    _git("update-index", "--cacheinfo", f"100644,{blob},pyproject.toml", env=env)


def _working_tree_commit(scratch: Path) -> Path:
    """A bare repository holding one commit of the working tree; returns its path."""
    common = (ROOT / _git("rev-parse", "--git-common-dir")).resolve()
    bare = scratch / "self.git"
    _git("init", "--bare", "--quiet", str(bare))
    (bare / "objects" / "info" / "alternates").write_text(f"{common / 'objects'}\n")
    env = {
        **os.environ,
        "GIT_DIR": str(bare),
        "GIT_WORK_TREE": str(ROOT),
        "GIT_INDEX_FILE": str(scratch / "index"),
        "GIT_AUTHOR_NAME": "self-check",
        "GIT_AUTHOR_EMAIL": "self-check@invalid",
        "GIT_COMMITTER_NAME": "self-check",
        "GIT_COMMITTER_EMAIL": "self-check@invalid",
    }
    _git("add", "-A", env=env)
    _pin_src_root(scratch, env)
    tree = _git("write-tree", env=env)
    commit = _git("commit-tree", tree, "-m", "working tree", env=env)
    _git("update-ref", "HEAD", commit, env=env)
    return bare


def test_prscope_agrees_with_the_repo_graph_on_this_repository(tmp_path: Path) -> None:
    graph_json = ROOT / "docs" / "repo-graph" / "graph.json"
    if not (ROOT / ".git").exists() or not graph_json.exists():
        pytest.skip("not a git checkout with docs/repo-graph/graph.json")
    theirs: dict[tuple[str, str], set[str]] = {}
    for edge in json.loads(graph_json.read_text(encoding="utf-8"))["edges"]:
        if edge["kind"].startswith("python") and edge["from"].startswith(SCOPE):
            theirs.setdefault((edge["from"], edge["to"]), set()).add(edge["kind"])
    view = graph_at(_working_tree_commit(tmp_path), "HEAD")
    ours: dict[tuple[str, str], set[str]] = {}
    for _, edges in view.result.graph.forward:
        for edge in edges:
            if edge.src.value.startswith(SCOPE):
                pair = (edge.src.value, edge.dst.value)
                ours.setdefault(pair, set()).add(KINDS[edge.kind.value])

    only_ours = {pair: kinds for pair, kinds in ours.items() if theirs.get(pair) != kinds}
    only_theirs = {
        pair: kinds
        for pair, kinds in theirs.items()
        if pair not in ours and not kinds <= set(JUSTIFIED_ONLY_IN_REPO_GRAPH)
    }
    assert only_ours == {}, "edges PRScope finds that repo_graph does not (or other kinds)"
    assert only_theirs == {}, "edges repo_graph finds that PRScope does not"
    assert len(ours) > 300  # the comparison covers the whole engine, not an empty graph
