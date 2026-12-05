# Critique 1: the design system (C9.6)

Status: done 2026-12-05 · Target: the component lab (`web/lab/`, every page, Day and Night, 1440, 1024 and 390) and `web/src/ui/` · Evidence: `python tools/dev.py shots` (Chrome 158.0.8127.89), the handoff images in `design/screens/`

## Method

- **Shots:** `python tools/dev.py shots`. 36 shots and a contact sheet; the motion contract passed with and without reduced motion.
- **`/impeccable critique`** ran in two isolated sub-agents:
  - **Assessment A, design review:** scored against `critique-rubric.md`.
  - **Assessment B, evidence:** `impeccable detect --json --no-config web/src web/lab`, 18 URL scans (six pages, Day and Night at 1440, Day at 390), and browser checks for console output, overflow, text under 12 px, targets under 24 px and focus visibility.
  - Impeccable's question step was skipped: CLAUDE.md forbids stopping to ask, and the brief fixes the scope (fix every high and medium finding).
- **`/impeccable audit`:** scored below from the same evidence.
- **Own pass at 400 %:** element clips at 4x of every button state, node marks and type, with computed styles. The four line styles at 1x in both themes and in greyscale, with each one's rendered contrast measured against the ground.
- **Second opinion:** the second-opinion subagent compared the contact sheet and shots with T01, C01, C02, C03, D01 and D02.

Result: 26 findings. Three high and twelve medium, each fixed in its own commit (C9.6b–p). The eleven low were fixed afterwards (C9.6q–v), except finding 23, four detector false positives that need no change.

Severity:
- **high:** breaks a rule in CLAUDE.md, the handoff or WCAG AA, or a brief requirement;
- **medium:** misleads a reader or misrepresents a state;
- **low:** polish, lab-only, or a deliberate choice.

## Scores

**Critique (Nielsen, Assessment A): 22/32, Good (69 %).** Visibility 3, match 3, control 3, consistency 2, error prevention 3, recognition 3, aesthetic 3, recovery 2. Flexibility and help are n/a for a component catalogue.

Design-specificity verdict: **authored for PRScope.** The basis grammar, the warm paper ground, Plex Condensed and Plex Mono, the neatline and the hop badges belong to no other product. The plain controls are acceptable because the identity lives in the grammar.

**Audit: 15/20, Good.**

| Dimension | Score | Key finding |
|---|---|---|
| Accessibility | 2 | Hatch strip under 3:1 (1); 18 px checkbox and switch targets (12); test and changed rows told by slant and colour alone (5, 7) |
| Performance | 4 | Transform and opacity only, compositor engine; no forced reflow from motion code (C9.4 trace) |
| Theming | 4 | Tokens throughout; Night is its own table |
| Responsive | 3 | No sideways scroll at 360–1440; under-sized targets (12) |
| Implementation integrity | 2 | Several states read the same as others (4, 8, 10); coverage gaps in the lab (3) |

## Findings

| # | Finding | Severity | Fix or reason it stands |
|---|---|---|---|
| 1 | The not-analysed underline strip renders at 1.76:1 (Day) and 1.99:1 (Night) against the ground: its 0.75 px hatch lines antialias to grey. Principle 8 asks 3:1 for marks and hatch strokes (own measurement; second opinion) | high | C9.6b: the strip's hatch lines are 1.5 px (`--strip-hatch-line`): 3.48:1 Day, 4.22:1 Night |
| 2 | The heuristic underline and chip-border dots render at 3.20:1 (Day) and 3.77:1 (Night), against 15.4:1 and 11.5:1 for the other bases. Dots every 2.5 px put every other 1 px dot across a pixel boundary, so the weakest basis looks fainter, not just dotted (own measurement; second opinion) | high | C9.6c: 1 px square dots every 3 px on whole pixels (`1 2`, butt caps). This replaces the handoff's 2.5 px pitch, recorded here |
| 3 | The lab shows Tabs, TreeRow and TableRow in only some states, and never shows a tooltip, popover or toast open, so shots cannot prove them against C01 and C03 (second opinion). The brief for C9.5 asked for every component in every state | high | C9.6d: States gets Tab, Tree row and Table row rows ("n/a (C03)" where a state cannot happen); new lab pages `overlays` (tooltip, popover and toast open) and `dialog` (the modal open), which shots capture |
| 4 | An off filter chip (a hidden basis) looks like a disabled one: both have a rule-colour border, no fill and grey text (A F5) | medium | C9.6e: off keeps the 3:1 chip border and its basis word is struck through, so hiding is visibly a choice (the word, because a struck 0 reads as the empty-set sign); disabled is unchanged |
| 5 | Test paths in TreeRow and TableRow are slanted only. There is no square mark and no word "test", and assistive tech hears a bare path (A F2). DIRECTION.md: slant always travels with the square and the word | medium | C9.6f: a test row shows the word "test" after its path. TableRow also draws the 8 px test square in the row's own basis; TreeRow has no basis to draw it with, so it shows the word only |
| 6 | TreeRow's "4 1 changed" reads as "41 changed" (A F3) | medium | C9.6g: the row reads "4 · 1 changed"; assistive tech hears "4 modules 1 changed" |
| 7 | A changed TableRow is told by its magenta wash alone: no word, and assistive tech hears nothing (A F4). "Magenta never alone" | medium | C9.6h: a changed row carries the word "changed" in magenta beside its path (4.5:1 or more on the wash in both themes, tested). The lab fixture's changed row with a Heuristic chip at 0 hops stays until C10.1's data contract says what basis a changed module carries |
| 8 | A checked checkbox and an on switch have no hover state: their hover rules apply only when unchecked (own check; second opinion) | medium | C9.6i: checked and on controls take the on-hover fill under the pointer |
| 9 | A loading checkbox replaces its check with the spinner, so it no longer says whether it is checked (A F7) | medium | C9.6j: the check stays; the spinner follows the label |
| 10 | A disabled segmented control keeps its selected segment in full ink, so it reads as enabled (A F8) | medium | C9.6k: the selected segment takes the disabled fill and text, and the frame the disabled border |
| 11 | SearchField uses its label as its placeholder: a long label clips mid-word with no ellipsis, and the lab's States row drops the "/" hint (A F6; second opinion) | medium | C9.6l: the field's text and placeholder end in an ellipsis when clipped, and the lab shows the "/" hint in every state. The accessible name already stays after typing: a visually hidden label inside the field's label (SearchField.svelte), not the placeholder |
| 12 | Checkbox and switch rows are 18 px tall at a fine pointer, under WCAG 2.5.8's 24 px (B) | medium | C9.6m: the checkbox label is at least 24 px tall (44 px coarse), and the switch button gets an invisible 24 px hit area (44 px coarse) through `::before`. C9.3's "44 px on coarse pointers" had enlarged the switch's row but not its target, which is the button alone |
| 13 | The design-language skill says ring tints are "never behind text panels". The handoff uses the depth tints as control and row state fills (C01–C03; tokens.css "Hover is d2, press d1; rows hover d3") | medium | C9.6n: the skill is corrected to say where tints appear and that they never encode hops outside the plot |
| 14 | The token sheet's type specimen sets every role in 400, while headings and the score ship in 600 (second opinion) | medium | C9.6o: the specimen shows each role in the weight it ships in |
| 25 | The Tab's focus ring sits on its label with no offset and is clipped at the tablist's left edge (seen in C9.6d's forced focus-visible shot) | medium | C9.6p: the tab's focus ring takes the 2 px offset inside the tablist's own padding, like every other control |
| 26 | The token sheet's own Basis swatches draw the heuristic line thin and faint at 1x (seen in C9.6o's tokens shot) | low | C9.6v: the sheet draws each basis with LineStyle, as an edge and as an underline, at its own size. The old swatches were 120-unit lines squeezed into 96 px, which scaled the pattern down |
| 15 | Control and row state fills borrow the plot's depth tints, so a selected row in the List view may read as "1 hop" (A F1) | low | C9.6r (ADR-0042): three neutral state steps, ink mixed into the ground, replace d1–d3 as state fills, and a selected row also draws a leading ink rule. C10 still checks the list beside the plot |
| 16 | Token names differ from T01 (`--surface` against `--ground`) (second opinion) | low | C9.6q: the primitives take T01's names verbatim (`--p-ink2`, `--p-d1`, `--p-mag`, `--p-magwash`), and the parity test derives each from its handoff key. Components still use the semantic layer by rule |
| 17 | The empty-state glyph is a small double-framed square, while the skill says the neatline frames the plot only (A F9) | low | C9.6u: the skill now says the empty-state glyph is the plot's frame drawn empty (C01 "Empty state"), so the glyph and the rule agree |
| 18 | The lab's dialog demo asks before a download (A F10) | low | C9.6s: the demo dialog is the keyboard-shortcuts sheet with one Close action, so the lab no longer models a confirmation. C10 still decides which actions confirm |
| 19 | Info and warning banners differ by icon only (A F11; second opinion: acceptable) | low | C9.6t: each banner leads with its word in semibold, "Note:" or "Warning:", besides its icon and the warning's heavier rule |
| 20 | `--control-gap: 6px` and `--radius-segment: 1px` sit off the space and radius scales (A F12) | low | C9.6u: both are C01's own values (`gap:6px` over 60 times, `border-radius:1px` on the segments). The radius is now derived, the control radius less its border; the gap is recorded as a component value T01's scale lacks. A test holds both |
| 21 | The motion page is a harness: no change node, badges or dimming, and Interrupt is a ghost button (A F13; second opinion) | low | C9.6v: the page plays storyboard 2 in small: a magenta change node, stops in their bases, hop badges fading in with their legs, the unrelated leg and node dimming to ink4, Select as the primary action and Interrupt as a secondary button. C12.3 still builds the explorer's course line |
| 22 | Surfaces: a TitleBlock h1 followed by section h3s skips a level (B) | low | C9.6s: TitleBlock takes a `level` (1 by default, the report's h1 in the explorer); the lab sets it under its h3s, and an embedding page can too |
| 23 | cream-palette, flat-type-hierarchy, em-dash-overuse, straggler (B) | low | C9.6u: no change. All four are false positives: the ground is ADR-0034's, the scale the handoff's, the dashes and digit row samples, not prose. design-review already records detector exceptions per commit, never with an ignore |
| 24 | No styled scrollbar visible in headless shots; Banners span the sheet; the 390 States table has no scroll cue (second opinion) | low | C9.6s: banners take the main column's width; the States table shades the edge that has more columns beyond it. The styled scrollbar was seen in a headed Chromium (the app's browser pane, Chrome 156): thin, ink4 thumb, clear track, in Day and Night. C10.7 still checks the explorer's own side column |

The CLI detector returned `[]` over 69 files with regex rules only, which is an undercount, not a clean result. The parsed-page rules ran in the 18 URL scans.

## What works (kept)

- The basis grammar holds at every size: node outlines stay distinct at 8, 10 and 12 px.
- Two real theme tables, with Night's own ink and magenta.
- The focus ring matches §1 on every control: 2 px solid ink at a 2 px offset.
- Honest small copy, with zero shown.
