"""The built wheel carries the explorer template byte for byte (ADR-0013, ADR-0046):
`prscope render --html` works from an installed package, not only from a checkout."""

from __future__ import annotations

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "src" / "prscope" / "reporting" / "assets" / "explorer.html"


def test_the_wheel_contains_the_explorer_template(tmp_path: Path) -> None:
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH")
    subprocess.run(
        [uv, "build", "--wheel", "--out-dir", str(tmp_path), "--quiet"],
        cwd=ROOT,
        check=True,
        timeout=300,
    )
    (wheel,) = tmp_path.glob("prscope-*.whl")
    with zipfile.ZipFile(wheel) as archive:
        packaged = archive.read("prscope/reporting/assets/explorer.html")
    assert packaged == TEMPLATE.read_bytes()
