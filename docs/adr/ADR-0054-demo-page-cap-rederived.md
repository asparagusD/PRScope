# ADR-0054 The demo pages' JavaScript cap, derived again by ADR-0049's rule

Status: superseded by ADR-0059 (second opinion: agree with changes, adopted) · Date: 2026-12-06 · Chunk: C12.G · Amends ADR-0049's figure, not its rule

## Context
G7's fixes added the explorer's ring panel (E03), the Key block, hit circles that never overlap, the north gutter and the loading state. The demo pages reached 79,993 B gzip against ADR-0049's 80,000 B cap, and the next two fixes took them to 80,033 B:
- the Key popover closes when "Full key" opens the Key page;
- the no-Python test panel stops claiming that every changed module has a test.

The last two trims to fit (a shorter ring sentence, a simpler width measure) already cost the ring panel E03's wording. The explorer itself is still inside its own budget (ADR-0045): 216,983 of 222,000 B raw.

ADR-0049 tied the demo cap to that budget: the cap is what a demo page weighs when the explorer reaches 222,000 B, rounded down. At the time that was 80,994 B, and the cap was set at 80,000.

## Options and tradeoffs
- **(a) Keep 80,000 and trim copy and code to fit.** Gain: no budget change. Pay: each honest fix costs words elsewhere; the plot already lost E03's sentence, and a 12 B margin will fail the next fix too.
- **(b) Derive the cap again by ADR-0049's rule, on today's measurements.** Gain: the cap still follows the explorer's own budget and still catches growth beyond it. Pay: about 1.5 KB more script allowed on five pages.
- **(c) Raise the explorer's own budget.** Not needed: the explorer is under it.

## Decision
(b). The measurements, from `check-explorer` and `check-site`:
- The explorer's JavaScript is 216,983 B raw and 73,438 B gzip, a ratio of 0.3385.
- Its 5,017 B of raw headroom is about 1,698 B gzip.
- A demo page now weighs 80,033 B, so with the explorer at its budget it would weigh about 81,731 B.

The cap is **81,000 B**: rounded down to the thousand below the derivation, as ADR-0049 rounded. It leaves 967 B over today's pages.

Where the growth is:
- Today's growth since the start of the G7 work (78,105 to 80,033 B) is all explorer code: the demo's DemoExplorer island went from 51,560 to 53,427 B, and the Icon chunk from 746 to 807 B (two new icons). The shared chunks are byte-identical: client 18,898, sequencer 3,084, inline 1,929, ThemeSwitch 650, client 547, theme 335, disclose-version 80.
- Measured as "page less the offline explorer's gzip", the rest of the page grew 613 B since ADR-0049 (5,982 to 6,595 B). Part of that is the island and the offline file compressing differently (different bundles); the part from C12.5 to C12.8 is not attributed chunk by chunk here (follow-up: the breakdown at ADR-0049's commit against HEAD).
- Growth outside the explorer spends the explorer's headroom under this rule: a site chunk can grow, unnoticed by the explorer's own gate, until the cap stops it.

## Because
1. Honest gates: the rule is ADR-0049's, re-measured; the cap stays stricter than the derivation.
2. Nothing requested is cut: E03's ring sentence and future fixes need no copy trims.

## Second opinion
Agree with changes. All adopted:
- 81,000, not the 81,500 first proposed: ADR-0049 rounded down to the thousand, and the extra 500 B would have been a new policy;
- the growth outside the explorer attributed (above), with the part not attributed named as a follow-up;
- that this growth spends the explorer's headroom, stated and added as a revisit trigger;
- the comment beside `BUDGETS` updated with the figure.

Its arithmetic check agreed: 5,017 B of raw headroom, a ratio of 0.33845, about 1,698 B gzip, 81,731 B.

## Revisit when
- The explorer's budget changes.
- A demo page's shared chunks grow (the chunk listing shows which): that growth uses the explorer's headroom.
