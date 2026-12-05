#!/usr/bin/env python3
"""Subset IBM Plex into the fonts the explorer and site embed (ADR-0039).

Downloads the two published npm tarballs (never installed: their postinstall step sends
telemetry), checks each against its pinned sha512, reads only the six woff2 files we use,
subsets them to the characters in UNICODES, renames the families (the SIL OFL 1.1 Reserved
Font Name "Plex" may not be used by a Modified Version) and writes WOFF2 files and the licence
to web/src/styles/fonts/. Running it twice gives byte-identical files.

Usage:
  uv run --locked python tools/subset_fonts.py           write the fonts
  uv run --locked python tools/subset_fonts.py --check   fail if the committed fonts differ
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import sys
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "src" / "styles" / "fonts"

# name -> (tarball URL, npm "integrity" from the registry, read 2026-12-05)
SOURCES: dict[str, tuple[str, str]] = {
    "plex-sans-condensed": (
        "https://registry.npmjs.org/@ibm/plex-sans-condensed/-/plex-sans-condensed-3.0.0.tgz",
        "sha512-vR+27eTFWH9HyGfjuOO0S/odWfe/pXW8FefSt8sGBK8kKVF2J5VlggUXHn1dKWrXwa5n7q0uc49kKqOXE3M8oQ==",
    ),
    "plex-mono": (
        "https://registry.npmjs.org/@ibm/plex-mono/-/plex-mono-2.5.0.tgz",
        "sha512-STBJIPxPomOYPmBMO7z5TKPJUotAF9u3gAUumTqVgwgrAO+K4FRNh0MlhsoJjKhJKsMbBJR10/bk4inkj/wc1w==",
    ),
}
LICENCE_MEMBER = "package/LICENSE.txt"


@dataclass(frozen=True)
class Face:
    out: str  # output file name
    source: str  # key in SOURCES
    member: str  # path inside the tarball


FACES = [
    Face(
        "soundings-sans-condensed-400.woff2",
        "plex-sans-condensed",
        "package/fonts/complete/woff2/IBMPlexSansCondensed-Regular.woff2",
    ),
    Face(
        "soundings-sans-condensed-500.woff2",
        "plex-sans-condensed",
        "package/fonts/complete/woff2/IBMPlexSansCondensed-Medium.woff2",
    ),
    Face(
        "soundings-sans-condensed-600.woff2",
        "plex-sans-condensed",
        "package/fonts/complete/woff2/IBMPlexSansCondensed-SemiBold.woff2",
    ),
    Face(
        "soundings-mono-400.woff2",
        "plex-mono",
        "package/fonts/complete/woff2/IBMPlexMono-Regular.woff2",
    ),
    Face(
        "soundings-mono-400-italic.woff2",
        "plex-mono",
        "package/fonts/complete/woff2/IBMPlexMono-Italic.woff2",
    ),
    Face(
        "soundings-mono-500.woff2",
        "plex-mono",
        "package/fonts/complete/woff2/IBMPlexMono-Medium.woff2",
    ),
]

# Basic Latin (letters, digits, the punctuation of paths and code), Latin-1 Supplement (so
# untrusted paths and names such as café/naïve.py keep their columns in the mono face) and the
# few typographic characters the interface copy uses. Anything else falls back to the next
# font in the stack (ADR-0039).
UNICODES: list[int] = sorted(
    {*range(0x20, 0x7F)}
    | {*range(0xA0, 0x100)}
    | {
        0x2013,  # – en dash
        0x2014,  # — em dash
        0x2018,
        0x2019,
        0x201C,
        0x201D,  # curly quotes
        0x2026,  # … ellipsis
        0x2190,
        0x2191,
        0x2192,
        0x2193,  # arrows
        0x2212,  # − minus
        0x2264,
        0x2265,  # ≤ ≥
    }
)
# Kept OpenType features: fontTools' defaults plus lining figures. Plex has no tnum feature:
# its default digits are already tabular (every digit 540 units wide, checked 2026-12-05).
EXTRA_FEATURES = ["lnum"]
# Name records kept: copyright, names, version, trademark, licence and its URL.
NAME_IDS = [0, 1, 2, 3, 4, 5, 6, 7, 13, 14, 16, 17]
# Records that must keep "Plex": the notices the OFL requires us to preserve.
NOTICE_IDS = {0, 7, 13, 14}
RENAMES = [
    ("IBM Plex Sans Condensed", "Soundings Sans Condensed"),
    ("IBM Plex Sans Cond", "Soundings Sans Cond"),
    ("IBMPlexSansCondensed", "SoundingsSansCondensed"),
    ("IBMPlexSansCond", "SoundingsSansCond"),
    ("IBM Plex Mono", "Soundings Mono"),
    ("IBMPlexMono", "SoundingsMono"),
]
DESCRIPTION = (
    "A subset made by PRScope for its explorer and site from the IBM Corp. fonts named in the "
    "copyright notice: a Modified Version under the SIL Open Font License 1.1, renamed as its "
    "Reserved Font Name requires."
)


def fetch(name: str) -> bytes:
    url, integrity = SOURCES[name]
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (pinned https URL)
        data: bytes = response.read()
    algo, expected = integrity.split("-", 1)
    actual = base64.b64encode(hashlib.new(algo, data).digest()).decode()
    if actual != expected:
        raise SystemExit(f"subset-fonts: {name} tarball integrity mismatch")
    return data


def member(tarball: bytes, path: str) -> bytes:
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as tar:
        handle = tar.extractfile(path)
        if handle is None:
            raise SystemExit(f"subset-fonts: {path} is not a file in the tarball")
        return handle.read()


def rename(font: TTFont) -> None:
    table = font["name"]
    for record in table.names:
        if record.nameID in NOTICE_IDS:
            continue
        text = record.toUnicode()
        for old, new in RENAMES:
            text = text.replace(old, new)
        if "Plex" in text:
            raise SystemExit(f"subset-fonts: name ID {record.nameID} still says Plex: {text!r}")
        record.string = text
    table.setName(DESCRIPTION, 10, 3, 1, 0x409)


def build(source: bytes) -> bytes:
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = [*options.layout_features, *EXTRA_FEATURES]
    options.name_IDs = NAME_IDS
    options.recalc_timestamp = False
    # Unhinted: Latin-1 with hinting is 128,972 B as base64, over the 100 KB budget (ADR-0039).
    options.hinting = False
    font = TTFont(io.BytesIO(source), recalcTimestamp=False)
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=UNICODES)
    subsetter.subset(font)
    rename(font)
    out = io.BytesIO()
    subset.save_font(font, out, options)
    return out.getvalue()


def outputs() -> dict[str, bytes]:
    tarballs = {name: fetch(name) for name in sorted(SOURCES)}
    files = {face.out: build(member(tarballs[face.source], face.member)) for face in FACES}
    # Same text, LF line ends: git stores text as LF here, so --check holds after a checkout.
    licence = member(tarballs["plex-sans-condensed"], LICENCE_MEMBER)
    files["OFL.txt"] = licence.replace(b"\r\n", b"\n")
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the committed files")
    args = parser.parse_args(argv)
    files = outputs()
    stale = [
        name
        for name, data in files.items()
        if not (OUT / name).is_file() or (OUT / name).read_bytes() != data
    ]
    for name, data in sorted(files.items()):
        print(f"{name}: {len(data)} B, sha256 {hashlib.sha256(data).hexdigest()[:16]}")
    if args.check:
        for name in stale:
            print(f"subset-fonts: {name} differs from the committed file")
        return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (OUT / name).write_bytes(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
