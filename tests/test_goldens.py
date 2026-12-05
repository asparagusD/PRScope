"""Every golden equals what the CLI produces now. Update with `dev.py goldens --update`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.goldens import CASES, GOLDEN_DIR, HISTORY_CASES, has_commits, produce


@pytest.mark.parametrize("case", CASES)
def test_cli_output_matches_the_golden(case: str, tmp_path: Path) -> None:
    if case in HISTORY_CASES and not has_commits(*HISTORY_CASES[case][:2]):
        pytest.skip(f"{case}: this checkout does not hold its commits (shallow clone)")
    files = produce(case, tmp_path)
    assert sorted(path.name for path in (GOLDEN_DIR / case).iterdir()) == sorted(files)
    for name, content in files.items():
        assert content == (GOLDEN_DIR / case / name).read_bytes(), f"{case}/{name} differs"
