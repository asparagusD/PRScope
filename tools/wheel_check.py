#!/usr/bin/env python3
"""Check a built wheel and sdist the way a user would meet them (C13.6, ADR-0066).

Usage: python tools/wheel_check.py <dist directory>

1. The directory holds exactly one wheel and one sdist, both of the version in
   pyproject.toml.
2. The wheel declares no runtime requirement (HC6). It holds the explorer template, and its
   prscope/ files are exactly the tracked files under src/prscope/, byte for byte (the same
   code the actions run from their own directory).
3. It installs into a fresh virtual environment outside the repository, from the file
   alone (pip --no-index --no-deps).
4. That install runs `prscope --version`, `analyze` on the worked-example fixture with
   --json, --markdown and --html, and `validate` on the report, all from an empty
   directory under the system temp directory.

Standard library only, plus the test fixture builder. Prints one OK line or the failures.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support.catalogue import CATALOGUE  # noqa: E402
from support.repo_builder import build  # noqa: E402

FIXTURE = "worked-example"
TEMPLATE = "prscope/reporting/assets/explorer.html"


def _version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        return str(tomllib.load(handle)["project"]["version"])


def _tracked_package_files() -> set[str]:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--", "src/prscope"],
        capture_output=True,
        check=True,
    ).stdout
    return {name.decode("utf-8").removeprefix("src/") for name in out.split(b"\0") if name}


def _check_wheel(wheel: Path, version: str) -> list[str]:
    problems: list[str] = []
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        meta_name = f"prscope-{version}.dist-info/METADATA"
        if meta_name not in names:
            return [f"no {meta_name} in the wheel"]
        metadata = archive.read(meta_name).decode("utf-8")
    if f"Version: {version}\n" not in metadata:
        problems.append("the wheel's metadata names another version")
    requires = [line for line in metadata.splitlines() if line.startswith("Requires-Dist:")]
    if requires:
        problems.append(f"the wheel declares runtime requirements: {requires}")
    if TEMPLATE not in names:
        problems.append(f"the wheel lacks {TEMPLATE}")
    packaged = {n for n in names if n.startswith("prscope/") and not n.endswith("/")}
    tracked = _tracked_package_files()
    if packaged != tracked:
        problems.append(
            f"wheel and src/prscope differ: only in the wheel {sorted(packaged - tracked)}, "
            f"only tracked {sorted(tracked - packaged)}"
        )
    with zipfile.ZipFile(wheel) as archive:
        changed = sorted(
            name
            for name in packaged & tracked
            if archive.read(name) != (ROOT / "src" / name).read_bytes()
        )
    if changed:
        problems.append(f"wheel files differ in content from src/: {changed}")
    return problems


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=300)


def _check_install(wheel: Path, version: str) -> list[str]:
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="prscope-wheel-") as tmp:
        work = Path(tmp)
        if work.resolve().is_relative_to(ROOT):
            return ["the temporary directory is inside the repository"]
        venv = work / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, timeout=300)
        bindir = venv / ("Scripts" if sys.platform == "win32" else "bin")
        python, prscope = bindir / "python", bindir / "prscope"
        install = _run(
            [str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)], work
        )
        if install.returncode != 0:
            return [f"pip install failed: {install.stderr.strip()[-500:]}"]
        built = build(CATALOGUE[FIXTURE], work / "fixture")
        out = work / "out"
        out.mkdir()
        shown = _run([str(prscope), "--version"], out)
        if shown.stdout.strip() != f"prscope {version}":
            problems.append(f"--version printed {shown.stdout.strip()!r}")
        analysed = _run(
            [
                str(prscope),
                "analyze",
                "--repo",
                str(built.path),
                "--base",
                built.base,
                "--head",
                built.head,
                "--json",
                "report.json",
                "--markdown",
                "comment.md",
                "--html",
                "explorer.html",
            ],
            out,
        )
        if analysed.returncode != 0:
            problems.append(f"analyze exited {analysed.returncode}: {analysed.stderr.strip()}")
        for name in ("report.json", "comment.md", "explorer.html"):
            if not (out / name).is_file() or (out / name).stat().st_size == 0:
                problems.append(f"analyze wrote no {name}")
        checked = _run([str(prscope), "validate", "report.json"], out)
        if checked.returncode != 0:
            problems.append(f"validate exited {checked.returncode}: {checked.stdout.strip()}")
        where = _run([str(python), "-I", "-c", "import prscope; print(prscope.__file__)"], out)
        if not Path(where.stdout.strip()).resolve().is_relative_to(venv.resolve()):
            problems.append(f"prscope was imported from {where.stdout.strip()}")
        if not problems:
            print(f"  {analysed.stdout.strip()}")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 2
    dist = Path(argv[0]).resolve()
    version = _version()
    wheels = sorted(dist.glob("*.whl"))
    sdists = sorted(dist.glob("*.tar.gz"))
    expected = ([f"prscope-{version}-py3-none-any.whl"], [f"prscope-{version}.tar.gz"])
    if ([w.name for w in wheels], [s.name for s in sdists]) != expected:
        print(f"wheel-check: expected {expected} in {dist}, found {wheels} {sdists}")
        return 1
    problems = _check_wheel(wheels[0], version) or _check_install(wheels[0], version)
    if problems:
        for problem in problems:
            print(f"wheel-check: {problem}")
        return 1
    print(f"wheel-check OK: {wheels[0].name} and {sdists[0].name}, no dependency, template")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
