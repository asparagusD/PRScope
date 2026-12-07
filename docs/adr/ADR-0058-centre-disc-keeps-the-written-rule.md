# ADR-0058 The centre disc keeps the written rule on every report

Status: accepted · Date: 2026-12-07 · Chunk: C12.G

## Context
G7 round 9 (TEST_REPORT, E09 item 1) left the disc open: E09 draws a 40 px disc at 720 (0.056 of the sheet), E11 44 px at 560 (0.079); E10c (one change, named at the centre) 70.6 at 672 and E01 follow HANDOFF_SUMMARY line 83, r0 = 0.105 × sheet; E10f keeps a 58 px floor for several changed marks (sheet.ts `sheetRadii`). Line 255 sends large reports at 1024 and 390 to "the E09 rules". The disc encodes no quantity (HC3); the ring bands round it follow ADR-0057's D (floor or pure √, chosen at 720 by marks per ring, ring 1 first). Demo pages have 831 B gzip of room (80,169/81,000 B after 2a9608c, ADR-0056).

## Options and tradeoffs (measured with a temporary hook, reverted: r0 = round(size × 40/720), the 58 floor kept, on large-synthetic-2000, -2600, -150, prscope-3541022, fifty-findings, deep-heavy 3/8/40/300/120 and hub 900+50, at 720, 600 and 358)
- **A. 0.105 × sheet on every report** (today). Gain: the written rule; E01, E10c, E10f to the pixel; 0 B. Pay: E09's and E11's discs stand as differences. Reverse: one line.
- **B. E09's ratio when the plot aggregates at 720, 0.105 otherwise.** Measured: marks per ring identical to A in every case, burial and the centre caption unchanged; the 2,600 sample gets E09's edges (130, 168, 196, 221, 242, 261, 279, 296). But on the 2,000 sample at 720 the extra room makes D pick the floor (rings 1-4 tie; the floor draws one more 5-hop mark), so ring 1 runs 40-60, 20 px wide, where E09 gives it 90 px and A 78 (edges 153, 186, 210, 231, 249, 266, 281, 296). Its trigger depends on the plotted set, so a filter toggle near the threshold moves every ring at once. Does not fit E11 (31 px at 560 against 44). Pay: tens of bytes and a second rule. Reverse: easy.
- **C. B with D changed to keep pure √ there** (ignore rings past 2, or prefer pure when the floor narrows ring 1). The first gives up deep-heavy's 100 four-hop marks at 558 and 720 that ADR-0055 and ADR-0057 keep; the second is not measured and probably does the same. A change to D, not to the disc.
- **D. A fixed 40-44 px disc for a single change not named at the centre.** Fits E09 and E11 as pixels (no ratio does). At 720 it is B's disc, so the same 20 px ring 1 on the 2,000 sample; it would apply to every one-file pull request; not measured; that E11 has exactly one change not checked.

## Decision
The centre disc stays r0 = max(58 for several changed marks, round(0.105 × sheet)) on every report; E09's and E11's smaller discs stand as recorded differences.

## Because
1. Honest results: no smaller disc measured shows a module A does not; through D's ring-1-first comparison it can narrow the direct dependents' band to 20 px on the headline large report.
2. Determinism and robustness: one rule, no trigger that moves every ring when a filter crosses a threshold.
3. Simplicity: the written rule, three boards to the pixel, no bytes.

## Second opinion
Agree with changes, all adopted: an E09 row in the stands table with the measurement and the reason (TEST_REPORT); ADR-0057's "no rule fits all three" corrected (a fixed pixel disc fits E09 and E11; no rule fits without changing D); disc sizes named with their sheet (75 at 716, 76 at 720); B, C and D rejected for the reasons above; what was not checked listed below. The sheet.ts comment ("a single change keeps the rings their room") stands.

## Consequences
- G7's E09 item 1 (the disc) is a stands row, not a failure; E09's ring geometry follows from it (rings 1-6 end 4-22 px further out than E09's, by the rule).
- Not checked: large reports at 1024 and 390; a named centre on an aggregated report; filter toggles near the aggregation threshold (they do not move the disc under A).

## Revisit when
ADR-0057's D is revised; a board shows a single unnamed change on a small report; or a measured smaller disc shows more modules on some report.
