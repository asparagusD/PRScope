#!/usr/bin/env python3
"""Rewrite golden files deliberately and print what changed (TEST_STRATEGY §1).

Usage: python tools/dev.py goldens --update <case> [<case> ...]
       python tools/dev.py goldens --list

Run through `uv run`, so the CLI under test is the locked development install.
"""

from __future__ import annotations

import argparse
import difflib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support.goldens import CASES, GOLDEN_DIR, produce  # noqa: E402


def update(case: str) -> int:
    with tempfile.TemporaryDirectory(prefix="prscope-goldens-") as scratch:
        files = produce(case, Path(scratch))
    changed = 0
    for name, new in sorted(files.items()):
        target = GOLDEN_DIR / case / name
        old = target.read_bytes() if target.exists() else b""
        if old == new:
            continue
        changed += 1
        diff = difflib.unified_diff(
            old.decode("utf-8").splitlines(keepends=True),
            new.decode("utf-8").splitlines(keepends=True),
            fromfile=f"a/{case}/{name}",
            tofile=f"b/{case}/{name}",
        )
        sys.stdout.writelines(diff)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(new)
    print(f"goldens {case}: {changed} file(s) rewritten")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="dev.py goldens")
    parser.add_argument("--update", nargs="+", choices=CASES, metavar="case")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    if args.list or not args.update:
        print("\n".join(CASES))
        return 0
    return max(update(case) for case in args.update)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
