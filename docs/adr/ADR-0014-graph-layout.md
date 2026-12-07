# ADR-0014 Deterministic radial layout in SVG

Status: accepted; "Ring radius scales with population" superseded by ADR-0055; layout pitch amended by ADR-0053 · Date: 2026-12-03 · Chunk: C1.6

## Context
D14 asks how the explorer places the affected subgraph. The constraints:
- the layout is computed in the browser from report data only (HC7);
- it must be stable between pushes;
- it must work offline and be accessible (keyboard, reduced motion, a text alternative);
- the report caps the graph at 2,000 nodes, and the explorer aggregates above 300.

The basis marks must never upgrade a claim (HC3).

## Options and tradeoffs
- **(a) Radial.** Rings by hop distance, sectors by package, sorted placement, our own code. Gain: the changed set sits visibly at the centre, and one new dependent moves little. Pay: hub changes put most nodes on the innermost, smallest ring; labels crowd.
- **(b) Layered columns.** Hop distance left to right, ordered by a deterministic barycenter sweep. Gain: horizontal labels and the full height per layer. Pay: tall, scrolling layouts and a less distinctive shape.
- **(c) Force-directed (d3-force, seeded).** Pay: deterministic only per engine, and one extra node reshuffles everything.
- **(d) Canvas or WebGL.** Pay: loses DOM accessibility; SVG suffices at ≤ 300 drawn nodes.

Facts: none external. Not checked: that `Math.sin`/`Math.cos` match across engines (ECMAScript allows them to differ in precision).

## Decision
(a), with these changes:
- **Ring radius scales with population**, not only with hop index.
- **Hierarchical aggregation.** The deepest package prefixes collapse first, at the depth that keeps the visible node count ≤ 300; ties are resolved by path. A single-package repository still splits.
- **Aggregates never upgrade a claim.** An aggregate node or edge shows its **weakest** member basis plus counts per basis, and an aggregate notes "contains farther members".
- **Integer coordinates.** Angles come from integer sector arithmetic, and coordinates are rounded to integers, so a pre-rendered site and the client layout match.
- **Truncation is visible.** `graph.truncated` is shown in the plot and in the text alternative.
- **Keyboard and text alternative.** Roving tabindex in ring order, plus a sortable table view that is always available.
- **Fallback.** Layered columns are the recorded alternative. If the C10.2 hub fixture (900 direct dependents) cannot keep the focused ring's labels legible, a superseding ADR switches.

## Because
1. Honest results: the aggregate marks rule.
2. Determinism: integer layout, sorted order.
3. Robustness: population-scaled rings and hierarchical aggregation handle hubs and single-package repositories.
4. Polish: a centred, stable picture that matches the site's motion.

## Second opinion
The reviewer agreed with changes and preferred layered columns for label legibility. Adopted: all five changes. Columns rejected for now, because the radial form keeps the changed set central and stable across pushes. Columns stay the measured fallback (above).

## Consequences
- C10.2 implements the layout with the hub fixture as its legibility test.
- The mark grammar (C9.3) defines aggregate marks.
- The table view is required in C10.5.

## Revisit when
The hub fixture fails legibility, or users rely on the table view more than on the plot.
