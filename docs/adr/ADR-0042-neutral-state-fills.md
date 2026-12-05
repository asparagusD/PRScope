# ADR-0042 Neutral state fills, not the ring tints

Status: accepted · Date: 2026-12-05 · Chunk: C9.6 (CRITIQUE-1 finding 15)

## Context
The handoff (C01–C03) fills control and row states with the plot's depth tints: controls hover d2 and press d1; rows hover d3, press d2 and are selected in d1. Inside the plot those tints mean "1 hop" to "4+ hops". In the explorer the List view sits beside the plot, so a selected row in d1 can read as "1 hop" (CRITIQUE-1 finding 15). The design-language skill already says that outside the plot a tint never stands for a hop count. design-review lets the handoff win unless an ADR says otherwise.

## Options and tradeoffs
- **(a) Three neutral steps, ink mixed into the ground, for every state fill.** Gain: no state shares a colour with a hop. Pay: a departure from C01–C03 and three more primitives per theme. Reverse: point the semantic tokens back at d1–d3.
- **(b) Keep the tints; rely on the row's other cues.** Pay: the selected row's fill is its only cue in TableRow and TreeRow.
- **(c) Ink overlays with alpha (`color-mix` or `rgba`).** Gain: no new hex values. Pay: the contrast tests resolve hex, and the result depends on what lies beneath.
- **(d) Change only the selected row, plus a leading ink rule.** Gain: the smallest departure. Pay: hover and press stay tinted, which still breaks the skill's rule.

## Decision
(a), plus (d)'s leading rule.
- `--p-state-1/2/3` per theme. Day: ink mixed into the ground at 5, 9 and 13 % (`#ecebe7`, `#e3e3de`, `#dbdad6`). Night: 9, 12 and 15 % (`#2b2826`, `#312e2b`, `#363330`).
- Controls: hover 1, press 2, disabled 1. Rows: hover 1, press 2, selected 3. The code-line highlight is 2.
- A selected TableRow or TreeRow also draws a 2 px ink rule on its leading edge (`--row-selected-rule`), the width of the tab indicator.

## Because
1. Honest impact: a colour that encodes hops in the plot never appears beside it with another meaning.
2. Accessibility: every text role is at least 4.5:1 on every state fill, in both themes (tokens.test.ts). Selection is not told by fill alone.
3. The steps are warm, like the paper ground, so the fills read as pressure on the paper and not as a second palette.

## Second opinion
Agree with changes. Its strongest alternative was (d). Adopted:
- The leading ink rule on selected rows, tested in states.test.ts.
- The Night steps moved up from 7, 11 and 15 %, because hover at 7 % measured about 1.05:1 against the raised surface. A test now asks at least 1.1:1 in both themes.

Not adopted:
- Its request that state 3 differ from the rule colour by at least 1.1:1. Deepening the selected fill that far takes secondary text under 4.5:1 (about 4.1:1 measured). The leading rule carries the selection instead. A row divider against a selected row is the weaker case, and it is accepted.
- Disabled sharing step 1 with hover was judged acceptable: a disabled control never hovers, and it also carries the disabled border and text.

## Consequences
- C01–C03's state fills are superseded for d1–d3. The handoff images still show tints; the lab shows the neutral steps.
- design-language SKILL.md says ring tints stay inside the plot.
- Forced colours are unchanged: state fills map to system colours.

## Revisit when
C10 puts the List view beside the plot and the selected row is checked there, or critique 2 (C12.8) finds the steps too faint on a real screen.
