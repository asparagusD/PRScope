# ADR-0059 The demo cap rounds to the 100 B, and stops at the explorer's budget

Status: accepted · Date: 2026-12-07 · Chunk: C13.1 · Amends ADR-0049's rounding (not its rule); supersedes ADR-0054's figure

## Context
The C13.1 accessibility audit found four WCAG 2.2 AA faults in the explorer (TEST_REPORT "C13.1 accessibility audit"): a tooltip Escape does not dismiss (1.4.13, issue #13); an open popover covers the control Tab moves to (2.4.11); search and filters change what is shown with no status message (4.1.3); the inspector reads "hops" twice. PRODUCT.md commits to AA, and G8 requires a complete audit, so letting them stand (ADR-0056's first route) is not open. Measured with all four built (`check-explorer`, `check-site`): explorer JS 220,740 of 222,000 B raw, 75,352 B gzip (ratio 0.3414); demo pages 81,197 B gzip against 81,000 (were 80,999). Fixes 1, 2 and 4 alone give 81,066 B; the status region costs about 131 B.

ADR-0049's rule: the cap is what a demo page weighs when the explorer reaches its budget, rounded down to the thousand. Today: 81,197 + 1,260 × 0.3414 ≈ 81,627 B, which rounds to 81,000. The rounding now throws away more (627 B) than the whole remaining headroom (430 B gzip), so the rule binds before the explorer's own budget and can give no room at all.

## Options and tradeoffs
- **(a) Shrink first.** One pass over the demo island's string literals and the four fixes' own code found nothing removable without cutting copy (checked: every long literal is user-facing words or a template). Yield 0 B.
- **(b) Same rule, rounded to the 500: 81,500.** Gain: one number. Pay: the figure ADR-0054's second opinion rejected as "a new policy"; it keeps the rounding defect at a smaller step and buys one round.
- **(c) Raise the explorer's JS budget and re-derive both.** Gain: room for longer. Pay: nothing measured supports a new explorer figure (ADR-0045 and ADR-0049 reject round figures).
- **(d) Leave the faults as known issues.** Conflicts with PRODUCT.md's AA commitment and with G8.

## Decision
The explorer's budgets stay; ADR-0049's derivation is rounded down to the 100 B instead of the 1,000 (today 81,600 B), and once the explorer's JS reaches its 222,000 B budget the demo cap is frozen at that derivation and any further growth needs an explorer-budget ADR that sets both numbers.

## Because
1. Honest gates: the cap stays below the derivation (by under 100 B, less than the headroom), so it still follows the explorer's measured budget instead of where the build landed.
2. The fixes are accessibility requirements, and the rule's rounding, not their size, is what blocked them.
3. Simplicity: one rule, stated once, with an end; no new figure for the explorer.

## Second opinion
Agree with changes. It argued against (b) (rejected before; same drift at a smaller step; buys one round) and named the strongest alternative: fix the rule, not the figure, with a terminal clause. Adopted in full: each fix's cost measured first (above); the shrink pass time-boxed to one pass and its yield recorded; 100 B rounding with the reason ADR-0054's objection no longer applies (the rounding loss now exceeds the headroom); a terminal clause; (d) rejected.

## Consequences
- `web/scripts/check-site.mjs` enforces 81,600 B. As committed (the status region announced from the filter handlers, not an effect): demo pages 81,189 B, explorer JS 220,757 B; 411 B remain, about the explorer's own 424 B gzip of headroom, so the two budgets now bind together.
- Further growth is decided once, for both numbers, by an explorer-budget ADR (issue #14).

## Revisit when
The explorer's JS budget changes, its JS reaches 222,000 B, or a shared demo chunk grows (that growth spends the explorer's headroom, ADR-0054).
