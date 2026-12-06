---
name: design-language
description: "Use for any UI, copy or motion work in the prscope repo's web/ folder."
---

# Design language: Soundings

Sources: docs/design/DIRECTION.md, BRIEF.md, REFERENCES.md, MOTION.md, design/HANDOFF_SUMMARY.md. Where they disagree with this page, they win.

## The one idea
A plotting sheet with the change at the centre: rings are hops, the change sits in the middle, and every mark says how sure we are. Drafting, never sonar: no radar, sweep, bezel or nautical costume.

## The mark grammar
- **solid** = confirmed import; **dashed** = conditional; **dotted** = heuristic; **hatched** = not analysed (a named place with a count, never blank).
- **magenta** = this pull request: changed files and their labels and counts. Nothing else. Never alone either: the change is also filled, central and labelled "changed".
- A path's mark is its weakest edge. Context recedes; it never upgrades.
- Never use the grammar for:
  1. **decoration** (logos, ornaments, dividers, illustration);
  2. **guides**: rings, axes, ticks and frames are neutral hairlines, never a dash or a dot;
  3. **control states**: focus is never dashed or magenta, disabled is never hatched.

## Lettering
Upright for source modules, slanted (Plex Mono italic) for tests, always with the test's square mark and the word "test". Slant never carries certainty or emphasis.

## Focus and disabled
- Focus-visible: a 2 px solid `--ink` ring at a 2 px offset, on every interactive element. Inside a framed group (rows, tabs, the segments of a segmented control) the ring is inset, so it never lies on the frame; on an ink-filled segment it is drawn in the ground colour (CRITIQUE-2 #24). Keyboard paths are complete; Escape closes what it opened.
- Disabled: `--ink4` text and no hover, still readable; never hatched, never hidden.
- Every interactive element has default, hover, active, focus-visible, disabled and loading, or a written reason why a state cannot happen (C03).

## Tokens only
No hard-coded colour, radius, space, size or duration in components (`tests/hardcoded-values.test.ts`). Components use the semantic layer, never `--p-*`. 12 px is the smallest text. AA in Day and Night, and forced colours keep every meaning.

## Supporting devices, and where they belong
- **Double neatline**: frames the plot only. The empty state's glyph is that frame drawn empty (C01 "Empty state"): the plot with nothing in it, not a second use of the device.
- **Title block**: the report's identity at the top of the explorer and in the site hero.
- **Ring tints** (the depth scale): the bands inside the plot, and nowhere else. Controls and rows use the neutral state steps instead (`--p-state-1/2/3`: hover 1, press 2, selected 3), and a selected row also carries a leading ink rule (ADR-0042, superseding C01–C03's tint fills).
- **Hop numerals** (outlined badges): on legs, ring labels and list rows.
- **The Key**: the side column and its popover; the comment uses words instead.
- **Limitations box**: printed in every report and at every width.

## Motion (docs/design/MOTION.md)
- Motion shows order, cause and connection. Only transform, opacity and stroke-dashoffset move; colours may cross-fade on a state change.
- Tokens only; ease-out to enter or leave, in-out to move on screen, never ease-in; exits faster than entrances; under 300 ms except the toast.
- CSS transitions for control states, Svelte `in:`/`out:` from `motion/transitions.ts` for entering and leaving, the sequencer for anything ordered across elements. GSAP only on the site.
- Never animated: roving focus, the Plot · List switch, typing, scrolling, hover on nodes and rows (colour only), and any number shown as text.
- Reduced motion is a complete design: nothing moves, surfaces fade, sequences jump to their end and still complete.
- Hover effects only under `@media (hover: hover) and (pointer: fine)`.

## Copy
- Plain English, short sentences, numbers as numbers. Say what was found and how sure we are.
- **Allowed:** "potentially affected", "depends on", "imports", "related tests", "potential change impact".
- **Never:** "will break", "broken by", "bug", "probability", "safe to merge", "covered by", "risk of failure", "likelihood" (honest-impact).
- The score is a number on a labelled linear scale beside its factors, never a dial or a verdict.
- Every report string is text, never markup (no `{@html}`, no `innerHTML`).

## Avoid
Purple gradient heroes; glowing node hairballs; speedometers for risk; traffic-light red, amber and green; bento grids of feature cards; live counters and false precision; fake progress; disaster framing; one accent word in a headline; numbers that count up.

## Before and after
Open the lab (`npm --prefix web run dev`, the page for your component) and its handoff image in design/screens/ before you build. Take shots after (`python tools/dev.py shots`), look at both themes at 390, 1024 and 1440, then run the design-review skill.
