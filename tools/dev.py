#!/usr/bin/env python3
"""Tiny development task runner (standard library only).

Usage: python tools/dev.py <task> [args...]
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import workflow_rules  # tools/, next to this file

ROOT = Path(__file__).resolve().parent.parent

TASKS: dict[str, tuple[str, str]] = {
    "graph": ("tools/repo_graph/build.py", "regenerate docs/repo-graph/graph.json and REPO_MAP.md"),
    "graph-query": ("tools/repo_graph/query.py", "explain one file: graph-query <file>"),
    "graph-check": (
        "tools/repo_graph/check.py",
        "fail on a stale graph, a missing purpose or a forbidden edge",
    ),
    "static-only": (
        "tools/check_static_only.py",
        "fail on exec/eval/import tricks, shells, or misplaced subprocess, network or env",
    ),
}
VERIFY_ABOUT = "run every standard check in order, stopping at the first failure"
WORKFLOWS_ABOUT = "workflow rules, actionlint and zizmor (offline) over workflows and actions"
# No GitHub token ever reaches the linters (ADR-0031): zizmor would go online with one.
_TOKENS = ("GITHUB_TOKEN", "GH_TOKEN", "ZIZMOR_GITHUB_TOKEN")


def workflows() -> int:
    """actions-security 9: every workflow and action file, every check, no finding."""
    uv = shutil.which("uv")
    if uv is None:
        print("workflows FAIL: `uv` is not on PATH")
        return 2
    env = {k: v for k, v in os.environ.items() if k not in _TOKENS}
    # One list for every check (workflow_rules.files). Every file goes by path: given a
    # directory, zizmor collects only what GitHub would run there, so examples/ was
    # skipped silently (C8.5).
    audited = [str(path) for path in workflow_rules.files(ROOT)]
    workflow_files = [name for name in audited if not name.endswith("action.yml")]
    zizmor = [uv, "run", "--locked", "zizmor", "--offline", *audited]
    completed = subprocess.run(zizmor, cwd=ROOT, env=env, capture_output=True, text=True)
    sys.stdout.write(completed.stdout)
    sys.stdout.write(completed.stderr)
    audited_count = completed.stderr.count(" completed ")
    if completed.returncode != 0 or audited_count != len(audited):
        print(
            f"workflows FAIL at zizmor: exit {completed.returncode}, "
            f"{audited_count} of {len(audited)} files audited"
        )
        return 1
    steps = [
        ("workflow rules", [sys.executable, str(ROOT / "tools" / "workflow_rules.py")]),
        ("actionlint", [sys.executable, str(ROOT / "tools" / "actionlint.py"), *workflow_files]),
    ]
    for name, command in steps:
        code = subprocess.call(command, cwd=ROOT, env=env)
        if code != 0:
            print(f"workflows FAIL at {name}, exit code {code}")
            return 1
    # ADR-0033: a pin GitHub could resolve through a fork (impostor commit) or that skips
    # ahead of this history is refused; the dogfood pin must be one of our own commits.
    for sha in sorted(workflow_rules.dogfood_pins(ROOT)):
        ancestor = ["git", "merge-base", "--is-ancestor", sha, "HEAD"]
        if subprocess.call(ancestor, cwd=ROOT, stderr=subprocess.DEVNULL) != 0:
            print(f"workflows FAIL: dogfood pin {sha[:12]} is not an ancestor of HEAD")
            return 1
    # C13.3: the examples users copy carry every publish security fix and our own history.
    floor = workflow_rules.EXAMPLE_PIN_FLOOR
    for sha in sorted(workflow_rules.example_pins(ROOT)):
        for older, newer in ((floor, sha), (sha, "HEAD")):
            ancestor = ["git", "merge-base", "--is-ancestor", older, newer]
            if subprocess.call(ancestor, cwd=ROOT, stderr=subprocess.DEVNULL) != 0:
                print(
                    f"workflows FAIL: example pin {sha[:12]} is not between {floor[:12]} and HEAD"
                )
                return 1
    print(f"workflows OK: zizmor audited {len(audited)} files, then {len(steps)} more checks")
    return 0


GOLDENS_ABOUT = "rewrite golden files deliberately: goldens --update <case>... (via uv run)"
BENCH_ABOUT = "time analysis, report and render at 100, 1,000, 5,000 modules (via uv run)"
SAMPLES_ABOUT = "real reports for the explorer into web/samples/: samples [<name>...] (via uv run)"
DOCS_ABOUT = "the site's configuration and CLI reference into web/site/src/generated/ (via uv run)"
SHOTS_ABOUT = "lab screenshots at 1440/1024/390, Day and Night, into design/shots/ (Chrome)"
PACKAGE_ABOUT = "uv build a wheel and sdist into build/dist/, then tools/wheel_check.py on them"
EXPLORER_ABOUT = "the packaged explorer in Chrome: no request, CSP holds, hostile reports as text"


def _shots_command(node: str, args: list[str]) -> tuple[list[str], Path]:
    """The harness is web/scripts/shots.mjs (ADR-0041); it runs from the web workspace."""
    return [node, str(ROOT / "web" / "scripts" / "shots.mjs"), *args], ROOT / "web"


def shots(args: list[str]) -> int:
    node = shutil.which("node")
    if node is None:
        print("shots FAIL: `node` is not on PATH")
        return 2
    if not (ROOT / "web" / "node_modules" / "playwright-core").is_dir():
        print("shots FAIL: playwright-core is missing; run `npm ci --prefix web --ignore-scripts`")
        return 2
    command, cwd = _shots_command(node, args)
    return subprocess.call(command, cwd=cwd)


def package() -> int:
    """C13.6: the release workflow's build and check, run the same way here."""
    uv = shutil.which("uv")
    if uv is None:
        print("package FAIL: `uv` is not on PATH")
        return 2
    dist = ROOT / "build" / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    if subprocess.call([uv, "build", "--out-dir", str(dist)], cwd=ROOT) != 0:
        print("package FAIL: uv build failed")
        return 1
    check = str(ROOT / "tools" / "wheel_check.py")
    return subprocess.call([uv, "run", "--locked", "python", check, str(dist)], cwd=ROOT)


def explorer_browser() -> int:
    """web/scripts/explorer-browser.mjs on the packaged explorer (ADR-0046, THREAT_MODEL T12)."""
    node = shutil.which("node")
    if node is None:
        print("explorer-browser FAIL: `node` is not on PATH")
        return 2
    if not (ROOT / "web" / "node_modules" / "playwright-core").is_dir():
        print("explorer-browser FAIL: playwright-core is missing; run `npm ci --prefix web`")
        return 2
    script = str(ROOT / "web" / "scripts" / "explorer-browser.mjs")
    with tempfile.TemporaryDirectory(prefix="prscope-pages-") as scratch:
        pages = [sys.executable, str(ROOT / "tools" / "explorer_pages.py"), scratch]
        if subprocess.call(pages, cwd=ROOT) != 0:
            print("explorer-browser FAIL: tools/explorer_pages.py failed")
            return 1
        expect = (Path(scratch) / "hostile.expect.json").read_text(encoding="utf-8")
        page = str(Path(scratch) / "hostile.html")
        return subprocess.call([node, script, "--page", page, "--expect", expect], cwd=ROOT / "web")


def _verify_steps(uv: str) -> list[tuple[str, list[str]]]:
    """Each third-party tool runs from the locked dev environment through `uv run --locked`."""
    tool = [uv, "run", "--locked"]
    return [
        ("ruff check", [*tool, "ruff", "check"]),
        ("ruff format", [*tool, "ruff", "format", "--check"]),
        ("mypy", [*tool, "mypy"]),
        ("pytest", [*tool, "pytest", "-q"]),
        ("static-only", [sys.executable, str(ROOT / TASKS["static-only"][0])]),
        ("graph-check", [sys.executable, str(ROOT / TASKS["graph-check"][0])]),
        ("workflows", [sys.executable, str(ROOT / "tools" / "dev.py"), "workflows"]),
    ]


WEB_SKIP_ENV = "PRSCOPE_SKIP_WEB"


def _web_step(npm: str) -> tuple[str, list[str]] | None:
    """The web workspace's own verify (lint, check, test, build, explorer budget).

    None when PRSCOPE_SKIP_WEB=1: CI's Python matrix sets it because the separate web job
    runs the same command; verify then says so instead of skipping silently.
    """
    if os.environ.get(WEB_SKIP_ENV) == "1":
        return None
    return ("web", [npm, "--prefix", str(ROOT / "web"), "run", "verify"])


def verify() -> int:
    uv = shutil.which("uv")
    if uv is None:
        print("verify FAIL: `uv` is not on PATH (https://docs.astral.sh/uv/)")
        return 2
    steps = _verify_steps(uv)
    npm = shutil.which("npm") or "npm"
    web = _web_step(npm)
    if web is None:
        print(f"verify: web checks skipped ({WEB_SKIP_ENV}=1); the CI web job runs them")
    elif not (ROOT / "web" / "node_modules").is_dir():
        print(
            "verify FAIL: web/node_modules is missing; run `npm ci --prefix web --ignore-scripts`"
        )
        return 2
    else:
        steps.append(web)
        steps.append(
            (
                "explorer-browser",
                [sys.executable, str(ROOT / "tools" / "dev.py"), "explorer-browser"],
            )
        )
    for number, (name, command) in enumerate(steps, start=1):
        print(f"--- verify {number}/{len(steps)}: {name}", flush=True)
        code = subprocess.call(command, cwd=ROOT)
        print(f"verify {number}/{len(steps)}: {name} {'OK' if code == 0 else 'FAIL'}", flush=True)
        if code != 0:
            print(f"verify FAIL at step {number} ({name}), exit code {code}")
            return 1
    print(f"verify OK: {len(steps)} steps")
    return 0


def main(argv: list[str]) -> int:
    known = (
        *TASKS,
        "verify",
        "goldens",
        "bench",
        "samples",
        "docs-data",
        "workflows",
        "shots",
        "explorer-browser",
        "package",
    )
    if not argv or argv[0] in ("-h", "--help", "help") or argv[0] not in known:
        print((__doc__ or "").strip())
        print("\nTasks:")
        for name, (_, about) in TASKS.items():
            print(f"  {name:<12} {about}")
        print(f"  {'verify':<12} {VERIFY_ABOUT}")
        print(f"  {'goldens':<12} {GOLDENS_ABOUT}")
        print(f"  {'bench':<12} {BENCH_ABOUT}")
        print(f"  {'samples':<12} {SAMPLES_ABOUT}")
        print(f"  {'docs-data':<12} {DOCS_ABOUT}")
        print(f"  {'workflows':<12} {WORKFLOWS_ABOUT}")
        print(f"  {'shots':<12} {SHOTS_ABOUT}")
        print(f"  {'explorer-browser':<12} {EXPLORER_ABOUT}")
        print(f"  {'package':<12} {PACKAGE_ABOUT}")
        return 0 if argv and argv[0] in ("-h", "--help", "help") else 2
    if argv[0] == "verify":
        return verify()
    if argv[0] == "workflows":
        return workflows()
    if argv[0] == "shots":
        return shots(argv[1:])
    if argv[0] == "explorer-browser":
        return explorer_browser()
    if argv[0] == "package":
        return package()
    if argv[0] in ("goldens", "bench", "samples", "docs-data"):
        uv = shutil.which("uv")
        if uv is None:
            print(f"{argv[0]} FAIL: `uv` is not on PATH")
            return 2
        tool = "site_docs" if argv[0] == "docs-data" else argv[0]
        script = str(ROOT / "tools" / f"{tool}.py")
        return subprocess.call([uv, "run", "--locked", "python", script, *argv[1:]], cwd=ROOT)
    script, _ = TASKS[argv[0]]
    return subprocess.call([sys.executable, str(ROOT / script), *argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
