"""The committed fonts are the subset ADR-0039 describes (C9.2b).

These tests read the committed files only; `tools/subset_fonts.py --check` reproduces them from
the network sources.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "web" / "src" / "styles" / "fonts"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "subset_fonts", ROOT / "tools" / "subset_fonts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


subset_fonts = _load()
FILES = sorted(face.out for face in subset_fonts.FACES)


@pytest.mark.parametrize("name", FILES)
def test_the_family_is_renamed_and_the_notices_are_kept(name: str) -> None:
    font = TTFont(FONTS / name)
    for record in font["name"].names:
        text = record.toUnicode()
        if record.nameID in subset_fonts.NOTICE_IDS:
            continue
        assert "Plex" not in text, (record.nameID, text)
    names = font["name"]
    assert "Soundings" in names.getDebugName(1)
    assert names.getDebugName(0).startswith("Copyright ")
    assert "IBM Corp." in names.getDebugName(0)
    assert "SIL Open Font License, Version 1.1" in names.getDebugName(13)
    assert "Modified Version" in names.getDebugName(10)


@pytest.mark.parametrize("name", FILES)
def test_the_character_set_is_exactly_the_subset(name: str) -> None:
    font = TTFont(FONTS / name)
    assert font.flavor == "woff2"
    assert sorted(font.getBestCmap()) == subset_fonts.UNICODES


@pytest.mark.parametrize("name", FILES)
def test_digits_are_tabular(name: str) -> None:
    font = TTFont(FONTS / name)
    cmap, hmtx = font.getBestCmap(), font["hmtx"]
    assert len({hmtx[cmap[ord(d)]][0] for d in "0123456789"}) == 1


def test_licences_md_records_every_file_size_and_hash() -> None:
    table = (FONTS / "LICENCES.md").read_text(encoding="utf-8")
    total = inlined = 0
    for name in FILES:
        data = (FONTS / name).read_bytes()
        total += len(data)
        inlined += len(base64.b64encode(data))  # each face is its own data: URI, padded alone
        row = re.search(
            rf"^\| {re.escape(name)} \|[^|]*\| ([\d,]+) \| ([0-9a-f]{{64}}) \|$", table, re.M
        )
        assert row, name
        assert int(row.group(1).replace(",", "")) == len(data)
        assert row.group(2) == hashlib.sha256(data).hexdigest()
    assert f"**{total:,}** | {inlined:,} B as base64" in table
    assert inlined <= 100_000  # ADR-0013: fonts <= 100 KB as inlined base64


def test_the_licence_ships_with_the_fonts() -> None:
    licence = (FONTS / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in licence
    assert 'Reserved Font Name "Plex"' in licence
