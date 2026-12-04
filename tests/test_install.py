"""The composite actions' install (ADR-0012): a venv without pip and a .pth file pointing at
the action's own src/. This checks the fact ADR-0012 left unchecked: Python's isolated mode
(`-I`, which the actions use) still processes a .pth file in the venv's site-packages."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import prscope

SRC = Path(__file__).resolve().parents[1] / "src"


def test_isolated_mode_imports_prscope_through_a_venv_pth(tmp_path: Path) -> None:
    venv = tmp_path / "venv"
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True, timeout=120
    )
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    site = subprocess.run(
        [str(python), "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout.strip()
    (Path(site) / "prscope.pth").write_text(f"{SRC}\n", encoding="utf-8")
    cwd = tmp_path / "empty"  # A19: never the checkout's directory
    cwd.mkdir()
    done = subprocess.run(
        [str(python), "-I", "-m", "prscope", "--version"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert (done.returncode, done.stdout.strip()) == (0, f"prscope {prscope.__version__}")
    where = subprocess.run(
        [str(python), "-I", "-c", "import prscope; print(prscope.__file__)"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout.strip()
    assert Path(where).resolve().is_relative_to(SRC.resolve())
