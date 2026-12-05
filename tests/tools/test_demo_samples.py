"""The site's demo (C11.3) shows, beside each sample report, the comment the real renderer
made for it: tests/golden/<case>/comment.md. Here each pair is tied together, so the comment
on the page is the comment for that report and not for some other run:

- ``prscope render`` on the committed sample gives the golden comment byte for byte (with the
  footer's version normalised, as every golden is);
- where the golden case keeps a report.json too, it is the sample itself.

The golden comments themselves are checked against the CLI by tests/test_goldens.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.goldens import CASES, GOLDEN_DIR, cli, normalise_comment

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "web" / "samples"
DEMO = json.loads((ROOT / "web" / "site" / "src" / "data" / "demo.json").read_text("utf-8"))
_VERSION = b"PRScope <code>&#60;normalised&#62;</code>"


def test_the_demo_names_five_samples_each_with_a_golden_case() -> None:
    assert len(DEMO) == 5
    for entry in DEMO:
        assert (SAMPLES / f"{entry['sample']}.json").is_file(), entry["sample"]
        assert entry["golden"] in CASES, entry["golden"]


@pytest.mark.parametrize("entry", DEMO, ids=[entry["id"] for entry in DEMO])
def test_the_golden_comment_is_the_sample_s_own(entry: dict[str, str], tmp_path: Path) -> None:
    sample = SAMPLES / f"{entry['sample']}.json"
    golden = GOLDEN_DIR / entry["golden"]
    result = cli(tmp_path, "render", "--from", str(sample), "--markdown", "comment.md")
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    # The sample's tool.version is "<normalised>"; the golden's footer says "normalised".
    rendered = (tmp_path / "comment.md").read_bytes().replace(_VERSION, b"PRScope <code>x</code>")
    assert normalise_comment(rendered) == (golden / "comment.md").read_bytes()
    if (golden / "report.json").exists():
        assert (golden / "report.json").read_bytes() == sample.read_bytes()
