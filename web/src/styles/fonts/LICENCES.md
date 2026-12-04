# Embedded fonts: sources, licence and sizes

Decision: [ADR-0039](../../../../docs/adr/ADR-0039-subset-and-rename-plex.md). Reproduce with `uv run --locked python tools/subset_fonts.py`; `--check` fails if a committed file differs.

## Licence

- **Font Software:** IBM Plex, "Copyright © 2017 IBM Corp. with Reserved Font Name "Plex"".
- **Licence:** the SIL Open Font License 1.1. The full text is [OFL.txt](OFL.txt), copied unchanged from the source package's `LICENSE.txt`.
- **These files are a Modified Version under the OFL:** subset, so they may not use the Reserved Font Name.
  - The families are renamed "Soundings Sans Condensed" and "Soundings Mono".
  - The copyright, trademark and licence name records (IDs 0, 7, 13 and 14) are kept unchanged.
  - Name ID 10 says what was done.
- **Distribution:** they are distributed with PRScope (MIT) under the OFL. The OFL allows bundling with software; the fonts themselves stay under the OFL.

## Sources

Two npm tarballs from registry.npmjs.org, downloaded by the script and checked against the registry's sha512 integrity. They are never installed: their postinstall step runs IBM's telemetry (ADR-0039).

| Package | Version | Published | Licence |
|---|---|---|---|
| @ibm/plex-sans-condensed | 3.0.0 | 2026-11-18 | OFL-1.1 |
| @ibm/plex-mono | 2.5.0 | 2026-06-11 | OFL-1.1 |

## Subset

- **Characters (205):**
  - U+0020–007E, Basic Latin: letters, digits, and the punctuation of paths and code;
  - U+00A0–00FF, Latin-1 Supplement: untrusted paths and names such as `café/naïve.py` keep their columns in the mono face;
  - – — ‘ ’ “ ” … ← ↑ → ↓ − ≤ ≥.
- **Fallback:** any other character falls back to the next font in `--font-lettering` or `--font-data`.
- **Features:** fontTools' default features plus `lnum`. Plex has no `tnum`; its default digits are already tabular.
- **Hinting:** removed. Latin-1 with hinting is 128,972 B as base64, over the budget (ADR-0039).

## Files (measured 2026-12-05)

The OFL notice ships as an HTML comment in every page head, because Lightning CSS drops CSS comments. `check-explorer.mjs` requires it.

| File | From | Bytes | SHA-256 |
|---|---|---|---|
| soundings-sans-condensed-400.woff2 | IBMPlexSansCondensed-Regular.woff2 (65,792 B) | 13,668 | e8bd1c9294449298948a9e894e29d4b4e3fa6eed351786df9c03fcec22bdc588 |
| soundings-sans-condensed-500.woff2 | IBMPlexSansCondensed-Medium.woff2 (68,436 B) | 13,888 | 94b535f4832ea2e76f57ca4af11d352ee76893782df8750a50666e1b0dca3968 |
| soundings-sans-condensed-600.woff2 | IBMPlexSansCondensed-SemiBold.woff2 (68,748 B) | 13,884 | 436f9a7508fc73761e6b9cd9c4af29fb984152f30867a711b2905e349d164166 |
| soundings-mono-400.woff2 | IBMPlexMono-Regular.woff2 (49,248 B) | 8,628 | 33f387182eb43c8489c04807eaba82fa63fad9e0209002705fbe2b07a45fb980 |
| soundings-mono-400-italic.woff2 | IBMPlexMono-Italic.woff2 (53,408 B) | 9,872 | 1f6b3b174c9aef2d496faf67aa87f6b28e691ee14f5c29f966b8722b8522d76c |
| soundings-mono-500.woff2 | IBMPlexMono-Medium.woff2 (50,400 B) | 8,668 | eda3edfdf5c8088eace4f9ee2ec6c5d8488ade783469e99bc47591a3b8b6182d |
| **Total** | 356,032 B | **68,608** | 91,484 B as base64 inlined, against the 100 KB budget (ADR-0013) |
