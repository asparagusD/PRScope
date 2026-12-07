# ADR-0055 Ring bands by the handoff's √ rule, with a capacity floor

Status: accepted · Date: 2026-12-06 · Chunk: C12.G · Supersedes ADR-0014's "Ring radius scales with population"; the rest of ADR-0014 stands. Amended by ADR-0057 (large reports).

## Context
G7 re-run item 9 found the plot's ring widths off the handoff. HANDOFF_SUMMARY §1 gives rk = r0 + (rH − r0)·√(k/H), with no population term. Checked against the artboard SVGs to 0.1 px: E01–E04 at 720 and 560, E09, E10c and E10f follow it exactly; E11 (the 150-module stress at 560) alone is linear, equal 36.8 px bands from r0 44. ADR-0014 weighted the √ rule by each ring's population ("total + H·n"). That rule matches no artboard: E01's ring 1 ends at 240 where the artboard ends it at 202.8. ADR-0053 promises that every module the sheet can hold is drawn at its 12 px pitch.

## Options and tradeoffs
- **(a) The pure √ rule, with the least-width lift.** Gain: every √ artboard to the pixel. Pay, measured: the 150 sample at 560 aggregates 33 modules (now 0), and a deep-heavy case (3, 8, 40, 300, 120) at 720 draws 132 marks where the weighted rule draws 292. Reverse: one line.
- **(b) Keep the population weights.** Gain: no change. Pay: every artboard's bands stay off the handoff.
- **(c) Linear bands for H ≥ 5.** Matches E11, but breaks E09 (H = 8, √).
- **(d) (a) plus a capacity floor.** A band whose modules would not fit at the spacing is widened just enough, with a third to spare. That widening uses rows of d and about 0.96 of each row's circumference. The spare third is there because sectors share a ring unevenly. Every other band shares the rest in √ proportion. Gain: (a)'s fidelity where nothing would aggregate, and more modules drawn than (b) where something would. Pay: about 40 lines, and the bands depend on the pitch.

Marks drawn / aggregated, measured with layoutPlot (b → d):

| Case | (b) | (d) |
|---|---|---|
| 150 sample at 560 | 150/0 | 150/0 |
| 150 sample at 358 | 46/104 | 105/45 |
| deep-heavy at 560 | 52/420 | 290/182 |
| deep-heavy at 720 | 292/180 | 297/175 |
| hub 900 + 50 (H = 2) at 720; at 358 | 51/900; 37/914 | 276/675; 37/914 |
| hub 900 (H = 1); 2,000 sample at 720 | 226/675; 60/1,940 | the same |

## Decision
(d): ring bands follow the handoff's √ rule, and a band is widened only where its modules would not fit at the pitch.

## Because
1. Honest output (ADR-0053): no measured case draws fewer marks than today.
2. Fidelity: every √ artboard's radii are reproduced (sheet.test.ts pins E01, E01 1024 and E10f).
3. Determinism: integer arithmetic only, no trigonometry.

## Second opinion
Agree with changes: build (d) on (a), and measure first. All adopted: the measurements above (they showed (a) alone loses E11's "every module drawn"); the hub fixture's role (below); E11 recorded as standing, saying plainly that √ widens ring 1 against both E11 and the old code; floor tests added; the pins re-pinned with a reason; the stale comment fixed. A whole-ring check was enough; a per-segment one was not needed.

## Consequences
- ADR-0014's robustness reason, "population-scaled rings", is now the floor: population widens a ring only when it would otherwise aggregate. Its layered-columns fallback stays tied to the hub fixture, which is unchanged at H = 1 and draws more at H = 2.
- E11's linear bands stand (TEST_REPORT). The chain and fan-in layout pins move to the √ radii.

## Revisit when
The mark pitch (ADR-0053) changes, or a report shape draws fewer marks than the weighted rule did.
