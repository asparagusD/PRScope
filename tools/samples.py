#!/usr/bin/env python3
"""Write web/samples/*.json: real reports for the explorer, made by the real CLI (C10.1).

Usage: python tools/dev.py samples [--list] [<name> ...]

Each sample builds a catalogue fixture, or names two commits of this repository, and runs
`python -I -m prscope analyze` from an empty directory, exactly as the goldens do. Version
fields are normalised so the files hold across machines (ADR-0001, A16). Samples are never
hand-written: the explorer is developed against engine output.
Run through `uv run`, so the CLI is the locked development install.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support.catalogue import CATALOGUE  # noqa: E402
from support.goldens import cli, normalise_report  # noqa: E402
from support.repo_builder import Fixture, build, large_synthetic  # noqa: E402

OUT = ROOT / "web" / "samples"
FIXTURES: dict[str, Fixture] = {
    "chain": CATALOGUE["chain"],
    "fan-in": CATALOGUE["fan-in"],
    "cycle": CATALOGUE["cycle"],
    # Conditional paths (TYPE_CHECKING, a local import) and a stronger longer path (IR E15, E16).
    "conditional-imports": CATALOGUE["conditional-imports"],
    "deleted-module": CATALOGUE["deleted-module"],
    "hostile-paths": CATALOGUE["hostile-paths"],
    "no-python-change": CATALOGUE["no-python-change"],
    "syntax-error-hub": CATALOGUE["syntax-error-hub"],
    "worked-example": CATALOGUE["worked-example"],
    "large-synthetic-150": large_synthetic(150, 7),  # handoff E11, hops 1 to 5
    "large-synthetic-2000": large_synthetic(2000, 7),
}
# This repository's own history, as (base, head): the two parents of a chunk's merge.
HISTORY: dict[str, tuple[str, str]] = {
    "prscope-c7": (  # test impact and the risk score
        "219bad38038b2172808c22ce3a354d2fdf3264c8",
        "de6eacbdf025bf43a7169cd033c799da4e88fdfc",
    ),
    "prscope-c8": (  # report, publisher and actions
        "7ea8fef879f982c2956edca850430b48b8440930",
        "5b21f805615a3ecc6673090ec1eff73dfc338fa0",
    ),
}
NAMES = (*FIXTURES, *HISTORY)


def produce(name: str, workdir: Path) -> bytes:
    """The normalised report.json for sample ``name``, made in the empty ``workdir``."""
    if name in FIXTURES:
        built = build(FIXTURES[name], workdir / "repo")
        refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    else:
        base, head = HISTORY[name]
        refs = ["--repo", str(ROOT), "--base", base, "--head", head]
    cwd = workdir / "cwd"
    cwd.mkdir()
    result = cli(cwd, "analyze", *refs, "--json", "report.json")
    if result.returncode != 0:
        raise RuntimeError(f"{name}: prscope failed: {result.stderr.decode(errors='replace')}")
    return normalise_report((cwd / "report.json").read_bytes())


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="dev.py samples")
    parser.add_argument("names", nargs="*", metavar="name")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(NAMES))
        return 0
    unknown = sorted(set(args.names) - set(NAMES))
    if unknown:
        parser.error(f"unknown sample(s): {', '.join(unknown)}; see --list")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in args.names or NAMES:
        with tempfile.TemporaryDirectory(prefix="prscope-samples-") as scratch:
            data = produce(name, Path(scratch))
        target = OUT / f"{name}.json"
        same = target.exists() and target.read_bytes() == data
        target.write_bytes(data)
        print(f"samples {name}: {len(data)} B{' (unchanged)' if same else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
