# ADR-0053 Plot marks keep the handoff's pitch; hit circles never overlap

Status: accepted · Date: 2026-12-06 · Chunk: C12.G · Amends ADR-0014's layout (C10.2)

## Context
G7's first run found aggregate bars on the 150-module plot and on the 390 phone plot, where the handoff draws every node: E11 ("every node distinct") at about an 11 px pitch, the phone plot (E-phone) at about 13 px. The layout's least distance between two marks was the 24 px desktop hit target (`DEFAULTS.minSpacing`). A ring segment that could not hold its modules 24 px apart became one counted bar, and on these sheets the bars read as the sweep arms CRITIQUE-2 #8 removed. The handoff's own spec says "hit target: 24 px desktop, 44 px touch (see Gaps)", which E11 cannot meet. ADR-0014 caps drawn marks at 300; it does not fix the pitch.

## Options and tradeoffs
- **(a) Keep 24 px.** Gain: every mark has a 24 px target. Pay: a few dozen modules on one ring become bars, against E11 and the phone plot. The plot hides what it could draw.
- **(b) Pitch 12 px; 24 px hit circles that overlap.** Gain: the drawing matches E11. Pay: a click between two marks picks whichever is on top, so the pointer can choose the wrong module (CRITIQUE-2 saw this with aggregate circles).
- **(c) Pitch 12 px; each hit circle is half the distance to its nearest neighbour, at most 12 px.** Gain: the drawing matches E11, and a pointer never picks a neighbour. Pay: on a crowded ring a target is as small as 12 px across, under WCAG 2.2's 24 px (2.5.8). 2.5.8's "equivalent" exception covers it: the List view selects the same module with full-size rows, and the plot's keyboard path is exact.
- **(d) Nearest-mark picking on the whole sheet.** Gain: large targets everywhere. Pay: a pointer handler with its own geometry, which the CSS hit circles and the keyboard model don't need; harder to reason about at the sheet's edges and over the course labels.

## Decision
(c).
- `DEFAULTS.minSpacing` becomes 12: the pitch of E11 and the phone plot. The changed marks at the centre keep `DEFAULTS.centreSpacing` 18 (S01, E01), in the explorer and on the site alike, so the 34 px count sits clear between them.
- Each stop's hit circle (marks and aggregates alike) has radius `min(12, distance to its nearest stop / 2)`, computed in anchors.ts and set as the circle's `r` attribute; the CSS `r` rule is gone, since it would override the attribute. No two circles intersect (tested on every sample).
- On a coarse pointer the plot is view-only, and the list is the control. This is the handoff's own rule (Gaps: "44 px hit areas around nodes; if they overlap, the phone plot is view-only and the list is the control").
- The selected and the keyboard-focused mark are drawn again in a top layer, so a neighbour at the 12 px pitch never covers their rings.
- A ring's label keeps the north gutter. A row that passes through the label's box stops short of it on either side, and no mark lies under a ring label (tested). This uses the deterministic `sinCosTurn`, not an arcsine.
- When the change is one counted mark, the first ring's marks keep 47 px from the centre, so its caption fits under it at any sheet size.
- The 300-mark cap (ADR-0014), aggregation past it and the 50-label limit are unchanged. On the hub fixture, 9 packages of 75 are counted and 225 marks are drawn, where at 24 px all 12 packages were counted.
- The site's home plots and the review film share the layout, so their rings change with it.
- The List view stays one control away on every width. It is the equivalent target for pointers (WCAG 2.5.8 exception).

## Because
1. Honest results: a module the plot can draw is drawn, not counted into a bar.
2. Robustness: no click lands on a neighbour.
3. Simplicity: the pitch comes from the handoff, and the hit circles stay plain SVG.

## Second opinion
The reviewer agreed with changes. Adopted:
- the coarse-pointer rule from the handoff's Gaps;
- hit radii as attributes, with the CSS rule removed, over marks and aggregates, plus a no-overlap test;
- an explicit centre spacing for the explorer, with the site's and film's changes stated;
- a top layer for the selected and focused marks;
- the pitch as a test (two module marks at least 12 px apart; nodes are 8 px);
- ring labels checked against marks, which found marks under the north labels and led to the gutter rule above;
- the stale comment in layout.ts.

Not adopted: nothing. A trial edit to `DEFAULTS` was in the working tree while the review read it. The review came before any commit.

## Revisit if
- An accessibility audit (C13) shows the List alternative is not reached by pointer users.
- A sample shows marks touching (pitch under the node's outer diameter at any zoom).
