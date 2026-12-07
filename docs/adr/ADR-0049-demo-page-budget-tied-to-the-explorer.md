# ADR-0049 The demo pages' JavaScript budget follows the explorer's own budget

Status: accepted, figure amended by ADR-0054 (81,000 B, the same rule re-measured), rounding amended by ADR-0059 (to the 100 B, 81,600 B, with a terminal rule), tour-page budget settled by ADR-0050 · Date: 2026-12-06 · Chunk: C12.4d

## Context
The site's five demo pages mount the real explorer as an island. C11.3 capped them at 75,000 B gzip (70.5 KB measured then) in `web/scripts/check-site.mjs`. C12 added the explorer's motion:
- the sequencer and its Web Animations engine, shipped for the first time;
- the sounding, course line, score assembly, pointer intent and ring focus;
- the drawer slide and the theme change.

The pages reached 76,416 B and `check-site` failed. The explorer's own budget (ADR-0045, 222,000 B raw) still holds at 207,737 B. CLAUDE.md never cuts a gate; budgets change only by ADR on measurement (ADR-0045).

## Options and tradeoffs
- **(a) Rebase the cap on measurement.** It keeps every motion the brief asks for. On its own it would lock in waste, which is what ADR-0045's second opinion warned of.
- **(b) Keep 75,000 and cut motion until it fits.** Removing the drawer transitions and the theme crossfade still leaves the pages 69 B over (checked), so requested work goes for nothing.
- **(c) Lazy-load the motion code.** The gate counts dynamic imports (`scriptsOf`), so the pages would weigh more. Passing would mean loosening the gate. The sounding needs the chunk at once anyway.
- **(d) A round 80,000.** No measurement behind it.

## Decision
- **Shrink first, then set the cap from measurement.** The drawer's Svelte `in:`/`out:` transitions are now one Web Animation (no transition runtime): 76,416 to 75,171 B, measured.
- **Derive the cap from the explorer's own budget.** After the shrink the explorer is 204,766 B raw and 69,189 B gzip (ratio 0.338). Its 17,234 B of raw headroom is about 5,823 B gzip, so a demo page would weigh about 80,994 B with the explorer at its budget. The cap is **80,000 B**, the round figure just under that: stricter than the derivation, never looser.
- **`demo/tour/` is not a demo page.** It is the only page that may carry React, and it fails until C12.6's ADR (now ADR-0050) sets its budget.
- **Breakdown output.** A page over budget is listed chunk by chunk, and `demo/index.html`'s chunks are always printed.

## Because
1. **Honest gates:** the cap still catches growth, and it is tied to the explorer's measured budget rather than to where the build landed.
2. **Simplicity:** one rule links the two budgets, and the chunk listing says which island grew.
3. **Nothing requested is cut,** and the shrink keeps the drawer's entrance.

## Second opinion
Agree with changes.

All adopted:
- shrink before rebasing;
- derive the cap from the explorer's headroom;
- exclude the tour from the demo rule and limit React to it;
- print chunks with their gzip sizes;
- update every place that cites 75 KB, leaving PROGRESS C11.3's history as written.

Its estimate that the theme code could be kept out of demo pages was checked: `theme.ts` is 206 B gzip on the demo page. It is the site's own theme switch; the explorer's toggle is hidden there (ADR-0048), so its call never runs. Kept, at that cost.

## Consequences
- The drawer leaves at once: the exit transition was the runtime's price (MOTION_PLAN row 6).
- ADR-0048 names "ADR-0049" for the Stageshow tour; that decision is now ADR-0050.
- Docs pages carry the site theme helper: 1,192 to 1,435 B of 20,000 B.

## Revisit when
- The explorer's own budget changes (recompute this cap the same way).
- Shared chunk growth shows in the breakdown.
