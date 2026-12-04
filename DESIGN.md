---
name: PRScope Soundings
description: A plotting sheet for a pull request's potential reach. The change sits at the centre, rings are hops, and line style tells how well each link is known.
---

<!-- SEED: established before implementation from the CD1 handoff; re-run /impeccable document once C9.2 has written the token files, to capture the actual tokens and components. -->

# Design System: PRScope Soundings

**Authority, the one order for the whole project.** BRIEF.md and PRODUCT.md point here.
1. design/HANDOFF_SUMMARY.md: tokens, components, states and motion. Where the handoff is silent, its §8 Gaps table gives the assumption.
2. The design ADRs: ADR-0034 (direction), ADR-0035 (tokens), ADR-0036 (critique), ADR-0037 (primitives), ADR-0038 (hooks).
3. This file, a digest for the skills. It is complete for the rules below and points into the handoff for every value; it never overrides the handoff.
4. docs/design/BRIEF.md and REFERENCES.md.

## Overview

A paper plotting sheet, not an instrument and not a dashboard. The change sits at the centre of a square sheet with a double neatline. Rings are hop distance, and sectors are packages, with spans weighted by module count. One rule runs through everything:
- **SOLID** = confirmed;
- **DASHED** = conditional;
- **DOTTED** = heuristic;
- **HATCHED** = not analysed;
- **MAGENTA** = this pull request.

These are never decoration. There are two designed theme tables, Day and Night, not inversions. Type is IBM Plex Sans Condensed for lettering and IBM Plex Mono for data.

## Colors

Two tables, with values and computed contrast in handoff §1. Each colour has one job:
- `--ground`, `--raised`;
- `--ink`, `--ink2`, `--ink3`;
- `--ink4`: dimmed marks at 3:1, and never text except when disabled;
- `--rule`: hairlines only, never text;
- `--d1` to `--d4`: ring tints for 1, 2, 3 and 4+ hops;
- `--mag`: changed marks, their labels and counts;
- `--magwash`: the row wash behind a changed row.

### Named Rules
- **Magenta means this pull request.** Never a line style, an impact level, a focus ring, a state or an accent.
- **Levels carry no hue.** Low, Medium and High are three cells filled 1, 2 or 3 plus the word (ADR-0035). No red, amber or green, and no purple for any state (GitHub uses purple for "Merged").
- **Open, settled in C9.2:** REFERENCES principle 1 says "no blue mark beside magenta". The pale `--d1` ring tint sits under changed-adjacent marks. C9.2 checks `--d1` against `--mag` under deuteranopia and in greyscale and records the result.

## Typography

- **Lettering:** Plex Sans Condensed 400, 500 and 600.
- **Data:** Plex Mono 400, 400 italic and 500. Italic marks test modules only, never certainty or emphasis.
- **Soundings:** Plex Sans Condensed 600 with tabular lining figures, for hop numerals, the ring scale and the score.
- **Scale (px size/line):**

  | micro | small | body | h3 | h2 | h1 | read | score | display-s | display |
  |---|---|---|---|---|---|---|---|---|---|
  | 12/16 | 13/18 | 14/20 | 16/22 | 20/26 | 28/34 | 17/28 | 32/36 | 40/42 | 64/64 |

- **Minimum text:** 12 px everywhere, the plot included. Long-form site text uses `read` and stays under about 75 characters a line.
- **Fonts:** all six faces, subset to 205 characters (Basic Latin and Latin-1), unhinted and renamed "Soundings Sans Condensed" and "Soundings Mono" under the OFL's Reserved Font Name rule (ADR-0039). They are embedded locally: inlined in the explorer, same-origin files on the site. 91,484 B as base64 against the 100 KB budget.

## Layout

- **Explorer at 1440:** toolbar; findings and related tests on the left; the plot; score and key on the right.
- **Explorer at 1024–1439:** Impact · Findings · Tests tabs. The limitations are printed in full in a scrolling side column.
- **Below 1024:** the 390 layout: list first, plot second, limitations printed.
- **Limitations are printed in full at every width, on every surface** (HC3, ADR-0036). They are never collapsed behind a toggle or moved into a footer strip.
- **Site:** S01's order exactly: title-block hero, three steps, "What it cannot see", install, footer. Fluid columns down to 390.
- **Spacing:** 2, 4, 8, 12, 16, 24, 32, 48, 64 and 96 px, and nothing else.

## Elevation & Depth

Flat paper. Only popovers, dialogs and the inspector are raised: `--raised`, one shadow token per theme, and in Night a 1 px inner top edge. A scrim sits behind dialogs. Nothing else casts a shadow.

## Shapes

- **Radii:** sheet 0, control 2 px, surface 4 px. Hop badges (20 px outlined discs) are the only discs.
- **Borders:** hairline 1 px `--rule`; ink 1 px; strong 1.5 px; inner neatline 0.75 px.
- **Focus:** 2 px solid ink at a 2 px offset; never dashed, never magenta.
- **Disabled:** never hatched.

### The four line styles (handoff §1 has every value)

| Basis | Edge, 1.5 px | Node outline | 1 px underline | Chip border |
|---|---|---|---|---|
| Confirmed | solid, butt caps | solid | solid | solid SVG rect |
| Conditional | dasharray `6 3`; an edge under 9 px hands its basis to the word | exactly 4 dashes, 60 % on, offset a quarter dash | dash 4, gap 2 | SVG rect `4 2` |
| Heuristic | `0 3.5`, 1.75 px wide, round caps | round 1.75 px dots, count round(perimeter / 3.2), at least 6 | dots every 2.5 px | SVG rect dots |
| Not analysed | no edge | 45° hatch, pitch 2.5 px, 0.75 px line | 3 px hatch strip | hatch fill, `--ink3` stroke |

- **Patterns are always SVG strokes, never CSS `border-style: dashed`,** whose dash length the browser picks.
- **Places and swatches** use a 45° hatch with a 5 px period.
- **Aggregates show their weakest basis plus counts per basis** (ADR-0014).

### Icons
A 16 px grid, 1 px strokes on the half-pixel grid, square caps, mitred joins; ink only (handoff §8, D01). The mark is a course line inside the double neatline, ink only.

## Motion

- **Tokens (handoff §1):**

  | Token | ms | Use |
  |---|---|---|
  | press | 120 | scale 0.97 |
  | hover | 150 | colour and border only |
  | tooltip | 140 | in; instant for neighbours |
  | popover | 180 | in, from its trigger |
  | exit | 140 | any exit |
  | panel | 220 | inspector and score panel in |
  | dialog | 220 | centred, scale 0.97 → 1 |
  | toast | 240 | in and out at the same edge |

  `select` (240) is replaced by storyboard 2's own values: a 160 ms dim, 90 ms per leg capped at 500 ms, and deselect at half the time.
- **What moves:** only transform, opacity and clip-path.
- **Reduced motion:** a complete design. Nothing carries information by motion alone.
- **Never animated:**
  - roving focus;
  - the Plot · List switch;
  - typing in search;
  - hover over nodes and rows (colour only);
  - list scrolling;
  - the theme shortcut;
  - the Markdown comment;
  - any number, which never counts up.

## Components

Not built yet. C9.3 builds them in `web/src/ui/` on native elements (ADR-0037); handoff §3 lists every variant and state. Every interactive element has default, hover, active, focus-visible, disabled and loading. A state that cannot happen says why (C03).

## Taste dials per surface

design-taste-frontend 2.5.1 has no dial mechanism (SKILL_NOTES.md), so these are our own settings, in words, each anchored to the handoff. The skill itself stays off (ADR-0038). We use only its anti-generic rules, as a review lens on both surfaces, and ignore its photography, stock-layout, dealt-hero, card-hover-lift, shader and "one section per screen" guidance.

| Surface | Layout variance | Motion | Density |
|---|---|---|---|
| Explorer | **Low.** One fixed frame per width, exactly E01–E11; no composition varies between states. | **Moderate.** Storyboards 1–7 only: the 200 ms first paint, course line, score assembly, ring focus and filters, opening a sector, the theme change and micro-interactions. | **High.** Lists and tables at small and body (13–14 px), nothing decorative between rows, every module named in the List view. |
| Site | **Higher.** The sections differ in form (title block, steps, a printed caution box, install code), but their order is S01's and they share one grid. | **Higher.** Storyboard 8: ring-by-ring scroll steps at 280 ms each, GSAP on the site only. The embedded explorer (S03) keeps storyboards 1–7. | **Lower.** `read` type, one idea per section, generous space around the plot. |

## Do's and Don'ts

### Do:
- Draw what was not analysed, in a fixed place, hatched and named.
- Put the basis word beside the mark on focus, in the table and in the comment.
- Keep zero visible: "3 hops 0".
- Use tokens for every colour, radius, size and duration.
- Print the limitations in full at every width.

### Don't (REFERENCES.md "What everyone else's version looks like"):
- The purple gradient hero.
- The glowing node hairball.
- The speedometer for risk.
- Traffic-light dots.
- A bento grid of feature cards.
- Live counters with false precision, or fake analysis progress.
- Disaster framing.
- One accent word in a headline.
- Any radar, sonar or nautical costume: bezels, sweeps, degree ticks, compass roses.
- A dash, dot or hatch for anything but basis; magenta for anything but the change.
- `transition: all`, or a stock component theme.
