# ADR-0057 Ring bands and ring labels on large reports (E09)

Status: accepted, landed after the shrink pass (2026-12-07; see "As landed") · Date: 2026-12-07 · Chunk: C12.G · Would amend ADR-0055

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

## Measurements (2026-12-07, uncommitted build, reverted)
1. **Layout time** (Node, 40 runs): 2,000 sample single layout median 17.8 ms (p95 19.0) at 720, 15.5 (17.1) at 600, 16.2 (17.8) at 358; with D's second layout 35.4 (36.2), 16.3 (33.3), 32.6 (35.4); 2,600 sample 12.1 to 23.9 ms at 720; 3541022 at most 0.6 ms (it never lays out twice). In the browser at 4x CPU slowdown, 1440 px, a basis-filter toggle that shows every module again takes 290 ms from click to painted frame at HEAD (median of 6, max 317) and 343 ms with B, D and F (max 364): D adds about 50 ms to a toggle that is already slow on this report. A resize re-derives the layout the same way (not timed separately).
2. **Marks per ring, floor against pure √**, every sample with and without tests, the synthetic deep-heavy and hub cases and a constructed ring1-250 (250 modules at 1 hop in 3 sectors, 10, 10, 120 beyond), widths 300 to 1024 in 2 px steps: wherever pure √ and the floor differ, "more marks in total" and "no ring draws fewer" agree except on ring1-250 at 600 to 662 px (31 widths) and the 2,000 sample at 930 to 932. At 600 on ring1-250 pure √ draws all 250 direct dependents where the floor draws 83, but loses 120 at 4 hops: "no ring draws fewer" would keep the floor and hide 167 direct dependents. **Revised D:** compare lexicographically from ring 1 outward (more ring-1 marks wins, then ring 2, ...; a full tie goes to pure √). It picks pure √ on ring1-250 at 600 and the floor on deep-heavy at 558 and 720 (rings 1-3 tie; the floor draws 100 at 4 hops), and on the 2,000 sample at 720 the two draw identical marks per ring, so pure √ (E09) wins the tie.
3. **Flips:** the choice changes with width on large reports: the 2,000 sample is pure √ to 742 px and floor from 744; deep-heavy and hub alternate over narrow ranges (deep-heavy is floor at 410-958 with pure √ widths between). A resize across such a width moves every ring radius at once. Basis filters change the plotted set and with it the choice; not enumerated per filter.
4. **Bytes** (demo pages gzip from HEAD's 80,990 B; explorer CSS from 72,959 B): B about 7 B; D about 53 B; F as first built 112 B and 67 B of CSS. All three: 81,161 B and 73,026 B.

## Reading the measurements
- D's time cost is bounded (it doubles only when the report aggregates, and the browser toggle is 18% slower) but real; memoising the bands per (counts, size, d) would remove the second layout on a resize that does not change the counts.
- The flips argue for hysteresis or for deciding by the report rather than the width: for example, pure √ whenever the floor and pure √ draw the same marks per ring at the explorer's reference width (720), applied at every width.
- With 10 B of demo room, B, D and F cannot land without the shrink pass or an explorer-budget ADR that recomputes the JS budget and the demo cap together (ADR-0056's stop rule).

## D's width rule (decided 2026-12-07)
**Decide at a reference width, with a ring-1 guard.** For each plotted set and size-independent options, the rule is chosen once at 720 px (the explorer's largest sheet, E09's artboard): the floor if nothing aggregates there, else marks per ring compared from ring 1 outward, a full tie to pure √. The choice is kept at every width. At the actual width, if the chosen rule aggregates part of ring 1 and the other draws more ring-1 marks, the other is used there.
- **Rejected:** hysteresis (the output would depend on resize history, not on report and width: HC4); the reference rule without the guard (loses up to 83 direct dependents on ring1-250 at 430-662 px and 7 on the 150 sample at 300-508: HC3); a per-width lexicographic choice (never draws fewer marks, but moves every ring radius at several widths inside the explorer's range on deep-heavy and hub). The chosen rule draws fewer outer marks than the per-width best only where those marks become counted bars.
- **Measured** over 300-720 px in 2 px steps (the explorer's range; the site draws at 600 and 358), every sample with tests on and off, ring1-250, deep-heavy, hub, comparing ring edges (the rule used), not mark counts: ring 1 never draws fewer marks than the better rule; rule changes across widths: none on any real sample but the 150 sample (once, at 508); ring1-250 4, deep-heavy and hub none. Outer marks given up to bars: deep-heavy 516-716 (up to 120 at 4 hops), ring1-250 646-662 (120), hub 300-320 (50).
- **Accepted consequence:** the 150 sample at 358 goes from [9,30,35,23,7] marks per ring to [12,5,0,23,7]: the guard gains 3 direct dependents and rings 2-3 become counted bars (screenshot checked, Playwright). The 2,000 sample at 720 draws the pure √ edges 153, 186, 210, 231, 249, 266, 281, 296 round the 76 px disc. **Corrected (G7 round 9):** these are not E09's edges; E09's are 130.5, 168, 196.8, 221, 242.4, 261.7, 279.5, 296 round a 40 px disc (Context). The rule matches E09's; the disc does not ("Disc" above), so rings 1-6 stay 4 to 22 px wider out than E09's.
- **As landed (shrink pass, 2026-12-07):** the guard compares ring 1 at every width, not only where the chosen rule aggregates ring 1: the same result (with ring 1 whole, the other rule cannot draw more), 2 layouts per call, under 1 ms on small reports; the cache is a record per input keyed by the normalised options.
- **Cost (as first built):** the explorer's plot input now depends on the report, the hidden bases and Show tests, not on size or search, so the choice is cached (a WeakMap on that object) and a resize does not recompute it. Layouts per call on the 2,000 and 2,600 samples: a resize 2 (the guard: ring 1 aggregates there), a filter toggle up to 4 (both rules at 720, then the chosen and the other at the width; 2 at 720 itself). Node, 40 runs: single 7.7-27 ms, cached 15-35 ms, uncached 23-69 ms (p95). 3541022 under 1 ms. Not re-timed at 4x CPU in the browser.
- B's threshold (`held * 3 < n * 4` against `held < n`): identical output on every case.
- Second opinion: agree with changes, all adopted (stable plot input, a normalised cache key, both 720 layouts reused, a warm-against-cold determinism test, flips by ring edges over 300-720, B's threshold measured, this section).

## Built (2026-12-07, ADR-0057-build.patch)
- B, D (rule above) and F as revised: ring 1 never buried; a label past ring 1 with a mark or a bar's stroke under its box (the stroke sampled along its length, 1.5 px half-width) shows its numeral; hover (fine pointers only), focus, emphasis and a pin show it whole on the text halo every label has; Escape (on the plot, or anywhere while the pointer is on the label) puts the numeral back until the pointer or focus leaves; the label's hit box is the numeral's unless pinned; no new `pointer-events`.
- Checked in Chromium (Playwright, 2,000 sample at 1440 px, sheet 716): rings 3-6 show 3, 4, 5, 6; rings 1, 2, 7, 8 whole; hover on ring 4 shows "4 hops 761", Escape gives "4" back. Web tests 2,246 pass with it (SSR snapshots updated for the markup); svelte-check clean; svelte-autofixer not yet run (due when it lands).
- **Bytes** (gzip demo pages from 80,990 B, cap 81,000; explorer CSS from 72,959 B, budget 73,000): B and D 81,293 B, CSS unchanged; F +328 B and +385 B CSS; all three 81,621 B, CSS 73,344 B, explorer JS 220,131/222,000 B. It does not fit: the shrink pass first, then ADR-0056's route.

## As landed (2026-12-07, after the shrink pass)
- Shrink pass: the explorer build drops custom properties nothing in the page reads (CSS 72,959 to 70,496 B); the site's islands get ADR-0045's short hashes and no version marker (demo pages 80,990 to 80,508 B). The held patch was then trimmed and landed in two commits (B and D, then F); ADR-0057-build.patch is gone.
- F as landed is state-driven, not CSS: one text per label shows the numeral or the whole label (`whole` = not buried, or not dismissed and hovered, focused, emphasised or pinned). Hover reveals with the tooltip's delay (the plot's one hover state). Escape on the plot or anywhere while hovered puts the numeral back until the pointer or focus leaves. No CSS added.
- Bytes after: demo pages 80,998/81,000 B gzip; explorer CSS 70,496/73,000 B; explorer JS about 219.5/222 KB.
- Checked in Chromium (Playwright, 2,000 sample, 1440): rings 3-6 show numerals; hover on 4 shows "4 hops 761", Escape gives "4"; focus and a pin on 5 show "5 hops 518"; Escape unpins, a second Escape gives "5". svelte-autofixer: no issues.

## Found at G7 round 9 (2026-12-07)
- F's burial test misses single-module aggregates: they are drawn as marks (anchors.ts `singleAt`) but are neither `layout.marks` nor bars, so "2 hops 113" stays whole on the 2,000 sample at 716 with pkg98's and pkg99's 2-hop nodes under its box (and pkg99's 3-hop node under ring 3's, which is buried by bars anyway). **Fixed (2026-12-07):** burial tests every drawn node, marks and one-module groups alike, and samples each bar's stroke at 129 fixed points (under 2.5 px apart on a 1024 sheet's longest bar); E09 at 720 buries rings 2-6. Demo pages 81,000/81,000 B.

## Revisit when
The measurements above are in; or the mark pitch (ADR-0053) or the mark cap changes.
