# ADR-0057 Ring bands and ring labels on large reports (E09)

Status: proposed (not built; measurements below are from an uncommitted experiment, reverted) · Date: 2026-12-07 · Chunk: C12.G · Would amend ADR-0055

## Context
G7 rounds 5 and 8 left E09 open: on the 2,000-module report the explorer's rings differ from the artboard and the ring labels lie on aggregate bars. Checked against `build/cd12/canvas/project/E09-Large-2000-modules.dc.html`: E09's ring edges are the handoff's pure √ rule (HANDOFF_SUMMARY, "Node and ring geometry") with r0 = 40 at 720 (130.5, 168, 196.8, 221, 242.4, 261.7, 279.5, 296); E09 draws one ring label, "8 hops"; its bars run to the 14° gap's edge at every radius. E01 labels all three rings, with marks kept clear. Shipped: ADR-0055's capacity floor squeezes rings 1-2 (edges 90, 114, 154, 209, ...) though only 60 marks are drawn either way (the 300-mark cap and small sectors aggregate the rest); 13 bars lie under ring labels at 720. Sliding bars within their sectors fixed 3 of 13 (the sectors next to north are a few degrees wide; a label needs about ±27°). ADR-0055's guarantee: no measured report draws fewer marks.

## Options and tradeoffs (measured on an uncommitted build: 150-sample at 560/358, 2,000-sample at 720, 3541022 at 720/358, deep-heavy 3/8/40/300/120 at 560/720, hub 900+50 at 720/358)
- **B. A band that cannot hold its modules across the whole span asks only the spacing** (`widthFor`). Changes one case, for the better: hub at 358, 34 to 51 marks. Gain: the floor stops squeezing other rings for modules that aggregate anyway. Reverse: one line.
- **C. Pure √ whenever modules exceed the mark cap.** Loses marks: deep-heavy at 720, 272 to 132; hub at 720, 201 to 51. Rejected (ADR-0055).
- **D. Lay out with the floor; if anything aggregates, lay out with pure √ too, and keep pure √ unless the floor draws more marks.** Only the 2,000-sample changes (edges 153, 186, 210, 231, 249, 266, 281, 296), and no case draws fewer marks. Pay: layout time on the 2,000-sample doubles, 19 to 37 ms per layout in Node (20 runs, both widths); layout re-derives on every filter change and resize. Open: the total-count comparison can trade direct dependents for outer marks (second opinion, story 1).
- **F. Hide a ring label with a mark or bar under it, except while its stop has focus.** 2,000-sample at 720 hides rings 3-6 (E09 hides 1-7); 3541022 hides none at 720 and 558, and ring 1 at 358. Open: the second opinion's failures below.
- **Disc.** E09 draws a 40 px disc for one change at 720, E11 44 at 560, E10c 70.6 at 672 (0.105), E01 0.105: no rule fits all three. Not changed; E09 would be matched by rule, not in radii.
- Bytes with B, D and F built: demo pages 81,161 B gzip (cap 81,000), explorer JS 218,913/222,000 B, CSS 73,026/73,000 B.

## Decision (proposed)
Build B, and D and F as revised below, after the measurements under "Before building"; no budget moves until the shrink pass and those measurements are done.
- **D revised:** compare ring by ring from ring 1 outward; pure √ only if it aggregates no more modules than the floor on any ring (ties to pure). Memoise bands per (counts, size, d), or set a layout-time pass threshold, before committing.
- **F revised:** never hide ring 1. A buried label shows its hop numeral alone and the full "k hops n" on hover, focus, when pinned (aria-pressed) and when emphasised; no `pointer-events: none` on a stop in the keyboard order; Esc dismisses a revealed label (WCAG 1.4.13). Burial tested against each bar's stroke, not its bounding box.

## Because
1. Honest output: direct dependents are never demoted to make a count (HC3); ring 1's count always reads.
2. Fidelity: E09's bands by the handoff's rule where the floor gains nothing.
3. Determinism: integer bands, estimated text widths, ties to pure (HC4).

## Second opinion
Q1 agree with changes, all adopted above: per-ring comparison; measure and bound the double layout; F reworked (ring 1, hover and pinned reveal, no dead pointer events, Esc, stroke test); E09 matched by rule only. Q2 disagree, adopted: re-deriving the demo cap with the explorer's JS budget unchanged is the ratchet ADR-0056's stop rule forbids. Shrink first (F's CSS merged into the existing opacity rules may recover its 26 B); if B/D/F still do not fit, they wait for an explorer-budget ADR that recomputes the JS budget and the demo cap together from a stated headroom policy and the marginal gzip ratio (about 0.56 since ADR-0054, not the average 0.34).

## Before building
1. Layout time, single and double, on the 2,000-sample at 720, 600, 358: median and p95, also with 4x CPU throttling, plus a resize drag and a filter toggle.
2. Marks per ring under both layouts for every fixture above; a property test that D never aggregates more ring-1 modules than the floor.
3. Whether any fixture flips between floor and pure across 300-1024 px or one filter toggle.
4. Bytes for B, D and F each, before and after merging F's CSS.

## Revisit when
The measurements above are in; or the mark pitch (ADR-0053) or the mark cap changes.
