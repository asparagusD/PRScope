# ADR-0034 Design direction: the plotting sheet

Status: accepted · Date: 2026-12-04 · Chunk: CD1.1

## Context
CD1.1 drew three directions for the explorer and the site on a Claude Design canvas, all from real reports (DIRECTION.md). The choice is hard to reverse: it sets the tokens, type, mark shapes and layout that C9–C12 will build. Constraints: CLAUDE.md HC3 (honest impact, limitations always printed), HC6 (one self-contained file, no network), HC7 (renderers read only the report), ADR-0014 (radial layout, layered columns as the measured fallback) and the ten principles in REFERENCES.md.

## Options and tradeoffs
- **(A) Plotting sheet.** Light, square double neatline, depth-tinted range bands. Gain: the one idea stays whole and stays stable between pushes. Pay: radial labels crowd; the 150-module stress plot clips and overlaps labels. Reverse: tokens and layout only, since no code exists yet.
- **(B) Night watch.** Dark instrument with a circular bezel. Gain: low glare. Pay: the same geometry as A, and it reads as a radar or sonar scope (the brief forbids that look); its limitations shrank to a footer strip (HC3).
- **(C) Section.** Hops as columns, packages as bands. Gain: every module is labelled and the layout already matches the table view. Pay: it reads as a kanban board or a generic dependency chart, and shared vertical trunks can hide a dotted edge under a solid one (HC3). Choosing it would supersede ADR-0014.

Facts: contrast and colour-blind simulation computed (contrast.py, checked). Font sizes downloaded from Google Fonts on 2026-12-04 (checked). GitHub refuses short SHAs in `uses:` (checked by the reviewer; changelog of 2021-01-21).

## Decision
A is the direction. Its List view is C's section, its Night theme is built from B's tones on A's geometry, and it must pass ADR-0014's hub fixture before C10 locks it.

## Because
1. Honest results: A keeps limitations as a printed box and its straight chords do not merge edges. C's trunks can.
2. Determinism and simplicity: A is ADR-0014 as accepted; no superseding layout ADR.
3. Distinctiveness: only A has no recognisable lookalike (reviewer and author agree).
4. Legibility, where C wins, is recovered by taking C's section as the List view and by the hub gate.

## Second opinion
Verdict: agree with changes. The reviewer rejected B (a radar look, and A's night theme in disguise) and named C a board lookalike.
- Adopted:
  - The full 40-character SHA in the site snippet (blocker, fixed).
  - C's section as the List view.
  - The changed set named per package.
  - Zero rings labelled.
  - B's tones as A's Night theme, with a square neatline.
  - The hub gate.
  - The defect list, carried to CD1.2 (DIRECTION.md).
- Rejected: "slant breaks principle 5". The brief requires slanted lettering for tests. It is redundant with the test mark shape and the word "test", and it never encodes certainty. Principle 5 is narrowed to say so.
- Deferred: a 900-dependent hub artboard, to the C10.2 fixture named by ADR-0014.

## Consequences
- CD1.2 builds the full system on A: Day and Night tokens, P1 type (IBM Plex Sans Condensed and IBM Plex Mono), and marks of a circle for source and a square for test.
- C9 implements the section as the List view.
- No circular bezel, no dark-only identity, no layered-column primary view.

## Revisit when
The hub fixture fails label legibility in C10.2; ADR-0014's fallback then makes the section the plot.
