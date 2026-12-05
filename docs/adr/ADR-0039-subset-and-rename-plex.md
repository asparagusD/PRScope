# ADR-0039 Subset and rename IBM Plex for the embedded fonts

Status: accepted · Date: 2026-12-05 · Chunk: C9.2

## Context
How do the explorer and the site embed the handoff's IBM Plex faces: Sans Condensed 400, 500 and 600, and Mono 400, 400 italic and 500 (HANDOFF_SUMMARY §2)? The explorer is one offline file with CSP `font-src data:` and a 100,000 B base64 fonts budget (ADR-0013). The handoff's Gaps row asks for an ADR on subsetting. HC6 (no network or telemetry) and HC8 (dependency age and licence) apply. Report text is untrusted and may hold any characters (HC2).

## Options and tradeoffs
- **(A) Google's unmodified latin woff2.** Gain: unmodified, so no rename. Pay: 105,556 B, about 140,700 B as base64, over budget. Reverse: swap files.
- **(B) Unmodified, without the 500 weights.** Gain: about 94,300 B base64. Pay: the handoff's Medium is lost. Reverse: swap files.
- **(C) Subset all six and rename.** Gain: every face fits.
  - Subset: Basic Latin, Latin-1 Supplement and 13 typographic marks (205 characters), unhinted, fontTools' default features plus `lnum`.
  - Rename: "Soundings Sans Condensed" and "Soundings Mono". Name records 0, 7, 13 and 14 are kept, and OFL.txt ships.
  - Size: 91,484 B base64 inlined (measured). With hinting, Latin-1 measured 128,972 B; Basic Latin hinted measured 93,644 B.
  - Pay: a build step we own, and slightly softer small text on Windows without hinting. Reverse: rerun the script with other settings.
- **(D) Raise the budget, or use system fonts in the explorer.** Gain: nothing to build. Pay: the budget protects the offline file, and system fonts lose the handoff's lettering.

Facts (checked 2026-12-05 unless marked):
- **OFL.txt:**
  - "Copyright © 2017 IBM Corp. with Reserved Font Name "Plex"";
  - a Modified Version is "any derivative made by ... deleting ... any of the components";
  - "No Modified Version of the Font Software may use the Reserved Font Name(s)"; the reviewer read OFL FAQ 2.6–2.8: subsetting is modification, so the rename is required.
- **npm packages:** @ibm/plex-sans-condensed 3.0.0 and @ibm/plex-mono 2.5.0 (OFL-1.1) run `ibmtelemetry` on postinstall. The script downloads the tarballs with the registry's sha512 and reads six members, never installing them. `web/.npmrc` sets `ignore-scripts=true`. Tools: fontTools 4.68.0 (MIT), brotli 1.2.1 (MIT), zopfli 0.4.3 (Apache-2.0), under uv's 14-day cutoff.
- **Output:**
  - byte-identical across runs once `recalcTimestamp` is off;
  - chrome-devtools shows no request but the file and its `data:` fonts;
  - Plex has no `tnum`, and its digits are tabular already (sans 540, mono 600 units, é included in mono).
- **Not checked:** any extra permission from IBM.

## Decision
C: the six faces subset to 205 characters, unhinted and renamed, built by `tools/subset_fonts.py`. Sizes and hashes are in `web/src/styles/fonts/LICENCES.md`.

## Because
1. Security and $0: no installed font package and no telemetry; tarballs pinned by hash.
2. Robustness: untrusted Latin-1 names keep their mono columns.
3. Determinism and polish: byte-for-byte reproducible (`--check` catches drift), every face within budget, the OFL rename and notices kept.

## Second opinion
Verdict: agree with changes. Strongest alternative: Latin-1 unhinted, or system fonts in the explorer.
- Adopted: Latin-1 unhinted, replacing Basic Latin hinted, after measuring. A `café/naïve.py` path no longer breaks a mono column.
- Adopted: the OFL notice as an HTML comment in every page head, required by `check-explorer.mjs`. A CSS `/*! */` comment was tried, and Lightning CSS drops it (Vite 8's default minifier, context7).
- Fixed: base64 is counted per face, since each face is padded alone. 93,640 was wrong; the test now sums the faces.

## Consequences
- Characters outside the 205 fall back to the token's next font: Greek, Cyrillic and CJK paths may misalign mono columns. That stays a known limit until the budget or the set changes.
- `--check` needs the network, so it stays out of `verify`; pytest checks the committed files offline. Headroom is 8.5 %: adding a character means a measurement.

## Revisit when
The interface needs more scripts, the budget changes, or IBM ships Plex without telemetry.
