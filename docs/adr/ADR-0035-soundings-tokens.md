# ADR-0035 Soundings tokens: ink-only levels, two theme tables, patterns only for basis

Status: accepted · Date: 2026-12-04 · Chunk: CD1.2

## Context
CD1.2 turns the plotting sheet (ADR-0034) into the token system that C9–C12 will build. The open question: how does the explorer and site show the impact level, and how are Day and Night specified? Constraints: HC3 (potential impact, never breakage; limitations always printed), principles 1, 2, 5 and 8 in REFERENCES.md (magenta only for this pull request, line patterns only for basis, no hue-only meaning, a designed table per theme), and REFERENCES.md's rule that impact gets no red, amber or green. The comment (Markdown) cannot carry colour at all.

## Options and tradeoffs
- **(A) Ink-only levels.** Three cells filled 1, 2 or 3, plus the word, beside the linear scale; magenta only for changed files; Day and Night as two separately designed tables. Gain: no hue claims danger, works in Markdown (the word) and forced colours. Pay: cells can read as a signal meter. Reverse: tokens and one component.
- **(B) Hue ramp plus word** (neutral, amber, red). Gain: familiar. Pay: breaks the REFERENCES.md rule and HC3's tone, merges under deuteranopia, and exists in the explorer only. Reverse: tokens.
- **(C) Magenta strength plus word.** Gain: one accent. Pay: overloads magenta ("this pull request"); a pale Low (the magwash, 1.14:1 on the ground) is under 3:1 and reads as a changed mark. Reverse: tokens.
- **(D) Word and the band on the scale, no glyph** (the reviewer's alternative). Gain: no meter reading. Pay: no compact level in headers and rows. Reverse: one component.

Facts: every contrast in tokens.json was computed with the WCAG 2 formula (checked, generator script). Day ink4 was first #82878E at 2.85:1 on the 1-hop tint (failed 3:1), now #767B82 at 3.36:1; Night ink4 #857E74 at 3.30:1. REFERENCES.md "Traffic-light dots" forbids red/amber/green for impact (checked).

## Decision
A: ink-only level cells with the word, magenta reserved for changed files, two designed theme tables, dash/dot/hatch reserved for basis.

## Because
1. Honest results: no hue implies breakage or safety, and the word carries the level everywhere, the comment included (HC3).
2. Robustness: works without colour (deuteranopia, forced colours, Markdown), each theme meets 4.5:1 text and 3:1 marks.
3. Simplicity: one accent with one meaning; levels are a component, not a palette.

## Second opinion
Verdict: agree with changes.
- Adopted: the score-scale marker is ink, not magenta; level cells stay `aria-hidden` behind a labelled `role="img"`, and Markdown uses the word only; Night ink4 raised to 3.30:1; the uncalibrated-weights sentence (ADR-0009) added to the score panel, the comment and the docs page (it was the review's blocker).
- Adopted for the screens: hop numerals match between plot and inspector; ring labels carry counts; the list prints the full import chain; copy fixes (findings, test gap, the S01 basis sentence); Mermaid edges labelled, arrowed and unfilled; toast 240 ms (principle 10).
- Deferred to CD1.3: per-sector changed counts on the plot; conditional and heuristic node outlines are hard to tell apart at 8 px (the basis word carries it, principle 3); the hero's stock two-column layout; a lint rule that ink4 is never text (C9.2).
- Rejected: D as the default. The level is needed in the header and in dense rows; the cells are paired with the word and the linear scale, never alone.

## Consequences
- C9.2 builds tokens from `design/handoff/cd1.2-tokens.json`; DIRECTION.md's contrast figures describe the CD1.1 tints and are superseded by it.
- No component may colour a level; magenta in a component means "changed in this pull request".

## Revisit when
Users read the cells as "High is three times Low", or a forced-colours check in C9 loses the level.
