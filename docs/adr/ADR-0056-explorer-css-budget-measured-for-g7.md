# ADR-0056 The explorer's CSS budget, measured with G7's named fixes

Status: accepted · Date: 2026-12-07 · Chunk: C12.G · Amends ADR-0045's CSS figure, not its JS, fonts or shell budgets; ADR-0049/0054's demo cap is unchanged

## Context
G7 round 5 left fixes that need bytes: E10d/E10e (the state block centred below the title bar, at most 520 px wide, a full-width banner, a primary action) and E06 (the reading dialog's 20 px title, Close as an icon button). The explorer's CSS stood at 72,496 of ADR-0045's 72,500 B (its measured build, 62,872 B, plus about 15%; the C11-C12 handoff work used all of that 15%). The demo pages stood at 80,985 of 81,000 B gzip. CLAUDE.md: never cut a gate; ADR-0045: a budget is rebased only by a recorded decision on measurements.

## Options and tradeoffs
- **(a) Keep every budget; record the fixes as differences that stand.** Gain: no figure moves. Pay: E10d/E10e and E06 stay off the handoff for about 200 B. Reverse: trivial.
- **(b) Rebase CSS to a chosen round 74,000 B; re-derive the demo cap to 82,000 B.** Gain: room for this round and the next. Pay: 74,000 has nothing measured behind it (ADR-0049 rejected that move), and the demo rule would be re-derived a second time without the explorer's budget changing (80,994, 81,731, 82,201: it drifts with whatever grows). Reverse: one number each.
- **(c) Shrink first, measure the named fixes, set CSS by rule; touch the demo cap only if the fixes need it.** Gain: every byte of room is named and measured. Pay: one shrink pass with an uncertain yield. Reverse: one number.
- **(d) Fresh 15% on every explorer budget.** Undoes ADR-0045's measured basis.

Facts, checked with `check-explorer` and `check-site`: the shrink pass found no safe CSS saving (lightningcss already merges every repeated rule body; the one large duplicate is the night palette, written for the explicit choice and for the system setting, which the C9.2 token parity pins) and won 11 B of JS (one chain-cut helper shared by inspect.ts and layout.ts). With E10d/E10e and E06 built: CSS 72,706 B, demo pages 80,983 B. ADR-0054's follow-up, settled: since ADR-0054 the demo pages grew 952 B, all of it the DemoExplorer island (53,427 to 54,379 B); every shared chunk is byte-identical.

## Decision
(c): the explorer's CSS budget is 73,000 B, the build with the named fixes (72,706 B) rounded up to the next 500 B; the demo cap stays 81,000 B because the fixes fit.

## Because
1. Honest gates: the figure is a measurement, and its room is named: E10d/E10e's block and banner (148 B) and E06's title (62 B).
2. Simplicity: one number moves; the demo cap is not re-derived a second time.

## Second opinion
Agree with changes, all adopted: shrink first (done, savings recorded above); set CSS by a stated rule, not 74,000; record the demo rule's drift (80,994, 81,731, 82,201) and its marginal gzip ratio since ADR-0054 (about 0.56, so the demo cap binds before the explorer's JS budget); close ADR-0054's attribution follow-up first (above); re-check every difference that stands because of a budget; update every place that cites the old figure. Its stop rule is adopted as stated: no further demo-cap re-derivation in C12; a fix that does not fit stands, or an explorer-budget ADR recomputes both numbers together.

## Consequences
- `check-explorer.mjs` enforces 73,000 B of CSS. The fixes as committed came to 72,683 B (the state page's layout settled smaller than the measured draft), leaving 317 B: the next CSS fix needs bytes back or stands.
- Differences that stood "for want of bytes" are re-checked with the new room (TEST_REPORT).

## Revisit when
The explorer's CSS reaches 73,000 B again, the explorer's JS budget changes, or a shared demo chunk grows.
