# Soundings handoff summary (CD1.5)

Status: final for C9–C13 · Date: 2026-12-04
Canvas: [Soundings system](https://claude.ai/artifact/APp1LdjxRwUz2JAKPh5PvF), version `1796368863-9196`, 46 artboards on 7 pages.

Sources:
- **Prototype:** [design/handoff/prototype/](handoff/prototype/). Open `Main.dc.html`.
- **Screens:** [design/screens/](screens/), one PNG per artboard.
- **Tokens as data:** [design/handoff/cd1.2-tokens.json](handoff/cd1.2-tokens.json).
- **Decisions:**
  - [ADR-0034](../docs/adr/ADR-0034-design-direction-plotting-sheet.md) (direction);
  - [ADR-0035](../docs/adr/ADR-0035-soundings-tokens.md) (tokens);
  - [ADR-0036](../docs/adr/ADR-0036-critique-zero-claims-and-costume.md) (critique).
- **History:**
  - [DIRECTION.md](../docs/design/DIRECTION.md)
  - [REFERENCES.md](../docs/design/REFERENCES.md)
  - [CRITIQUE-0.md](../docs/design/CRITIQUE-0.md)

This file only restates what the canvas contains. Where the canvas is silent, the entry says **not specified**, and the Gaps section gives the assumption the build will make. Where the canvas and the token file disagreed, CD1.5 fixed the side that was wrong; each fix is listed under "Reconciled in CD1.5".

## 1. Tokens

### Colour (two designed tables; WCAG 2 contrast, computed)

| Token | Job | Day | Night | Day on ground / on d1 | Night on ground / on d1 |
|---|---|---|---|---|---|
| `--ground` | Sheet and page ground | `#F7F6F1` | `#1A1816` | — | — |
| `--raised` | Popover, dialog, inspector surface | `#FCFBF8` | `#23201D` | 1.05 / 1.23 | 1.09 / 1.23 |
| `--ink` | Text, neatline, confirmed edges | `#1C1E21` | `#D6CFC4` | 15.44 / 13.17 | 11.45 / 8.56 |
| `--ink2` | Secondary rules, control borders | `#3A3E44` | `#C0B9AE` | 9.94 / 8.48 | 9.10 / 6.80 |
| `--ink3` | Secondary text | `#575C63` | `#A59E93` | 6.23 / 5.31 | 6.67 / 4.98 |
| `--ink4` | Dimmed marks (3:1); text only when disabled | `#767B82` | `#857E74` | 3.94 / 3.36 | 4.41 / 3.30 |
| `--rule` | Hairline dividers, never text | `#D5D7D7` | `#3A3631` | 1.34 / 1.14 | 1.48 / 1.10 |
| `--d1` … `--d4` | Ring tints, 1, 2, 3, 4+ hops | `#DCE6EA` `#E6EDEE` `#EEF2F1` `#F3F5F2` | `#28322F` `#232A28` `#1F2422` `#1C1E1C` | — | — |
| `--mag` | This pull request: changed marks only | `#A8146E` | `#E47AB9` | 6.49 / 5.53 | 6.56 / 4.90 |
| `--magwash` | Row wash behind a changed row | `#F4E3EC` | `#3A2231` | 1.14 / 1.03 | 1.23 / 1.09 |

Effects:

| Effect | Day | Night |
|---|---|---|
| Shadow | `0 8px 24px -6px rgba(28,30,33,0.22), 0 2px 6px -2px rgba(28,30,33,0.12)` | `0 10px 28px -6px rgba(0,0,0,0.6), 0 2px 6px -2px rgba(0,0,0,0.4)` |
| Scrim | `rgba(28,30,33,0.32)` | `rgba(0,0,0,0.5)` |
| Edge | none | `inset 0 1px 0 rgba(214,207,196,0.10)` |

Levels carry no hue: three cells filled 1, 2 or 3, plus the word.

### Type
- **Lettering:** IBM Plex Sans Condensed 400, 500 and 600. Used for interface, prose, headings, and sector and ring words.
- **Data:** IBM Plex Mono 400, 400 italic and 500. Used for paths, code and numbers in tables. Italic is for test modules only, never for certainty or emphasis.
- **Soundings:** Plex Sans Condensed 600 with tabular lining figures. Used for hop numerals, the ring scale and the score.
- **Scale** (px size / line):

  | micro | small | body | h3 | h2 | h1 | read | score | display-s | display |
  |---|---|---|---|---|---|---|---|---|---|
  | 12/16 | 13/18 | 14/20 | 16/22 | 20/26 | 28/34 | 17/28 | 32/36 | 40/42 | 64/64 |

- **Minimum text:** 12 px everywhere, the plot included.

### Spacing, radius, borders
- **Space (px):** 2, 4, 8, 12, 16, 24, 32, 48, 64, 96.
- **Radius:** sheet 0, control 2 px, surface 4 px. Hop badges are the only discs.
- **Borders:**
  - hairline: 1 px `--rule`;
  - ink: 1 px `--ink`;
  - strong: 1.5 px `--ink`;
  - inner neatline: 0.75 px `--ink`;
  - focus: 2 px `--ink` at a 2 px offset.

### The four line styles

| Basis | As an edge (1.5 px) | As a node outline | As a 1 px underline | As a chip border |
|---|---|---|---|---|
| Confirmed | solid, butt caps | solid | solid | solid SVG rect |
| Conditional | `stroke-dasharray: 6 3`; an edge shorter than 9 px hands the basis to the word | exactly 4 dashes, 60 % on, offset a quarter dash (8 px circle: `3.77 2.51`, offset 1.88) | dash 4, gap 2 | SVG rect `4 2`, never CSS `dashed` |
| Heuristic | `0 3.5`, 1.75 px wide, round caps | round dots 1.75 px, count = round(perimeter / 3.2), at least 6 (8 px circle: `0 4.19`) | dots every 2.5 px | SVG rect dots |
| Not analysed | — (no edge) | 45° hatch, pitch 2.5 px, 0.75 px line | 3 px hatch strip | hatch fill, `--ink3` stroke |

Places and swatches use a 45° hatch with a 5 px period, a 1 px line at 1x and 0.75 px at 2x. Magenta is never a line style: it marks only changed files and their labels and counts.

### Node and ring geometry
- **Sheet:** square. Double neatline: 1.5 px outer at inset 0.75, and 0.75 px inner at inset 7. No degree ticks (retired in CD1.4).
- **Rings:** r0 = 0.105 × sheet; rH = sheet/2 − 10 − 0.075 × sheet; rk = r0 + (rH − r0) × √(k/H).
  - The ring k band is tinted `--d<k>` (4+ shares `--d4`).
  - Ring rules are 0.75 px `--ink4`.
  - Ring labels read "k hops n" and are painted last.
- **North gap:** 14°, with no node placed there. Ring labels sit in it.
- **Sectors:** packages, with spans weighted by their module count. Boundaries are short `--ink3` ticks outside the outer ring. Sector labels sit in the margin as "name n", with "n changed" in magenta below.
- **Nodes:**
  - source: circle r 4;
  - test: 8 px square;
  - changed: r 4.5, filled magenta;
  - selected ring: r 8.5 at 1 px;
  - focus ring: r 11 at 2 px;
  - hit target: 24 px desktop, 44 px touch (see Gaps).
- **Hop badge:** a 20 px outlined disc (ground fill, 1.5 px ink ring) with a 12 px 600 numeral.
- **Label halo:** 3.5 px of `--ground`.
- **Aggregation (ADR-0014):** above 300 visible nodes, the deepest package prefixes collapse. An aggregate shows its weakest basis plus counts per basis.

### Motion tokens

| Token | ms | Easing | Use |
|---|---|---|---|
| press | 120 | `cubic-bezier(0.23, 1, 0.32, 1)` | button and chip press, scale 0.97 |
| hover | 150 | `ease` | colour and border only |
| tooltip | 140 | ease-out (above) | in; instant once one is open |
| popover | 180 | ease-out | in, from its trigger |
| exit | 140 | ease-out | any exit, faster than its entrance |
| select | 240 | `cubic-bezier(0.77, 0, 0.175, 1)` | see Gaps: storyboard 2 governs |
| panel | 220 | `cubic-bezier(0.32, 0.72, 0, 1)` | inspector and score panel in |
| dialog | 220 | ease-out | centred, scale 0.97 → 1 |
| toast | 240 | ease-out | in and out at the same edge |

Only transform, opacity and clip-path move. Under `prefers-reduced-motion: reduce`, nothing carries information by motion alone.

## 2. Fonts

| Family | Styles | Licence | Embeddable | Size (Google Fonts `latin` subset, woff2, measured 2026-12-04) |
|---|---|---|---|---|
| IBM Plex Sans Condensed | 400, 500, 600 | SIL OFL 1.1, Reserved Font Name "Plex" (IBM/plex LICENSE.txt, read 2026-12-04) | Yes: OFL allows embedding and redistribution with the licence | 19,796 + 19,952 + 19,816 B |
| IBM Plex Mono | 400, 400 italic, 500 | same | Yes | 14,648 + 16,440 + 14,904 B |
| **Total, six files** | | | | **105,556 B (103.1 KiB)** |

The latin subset covers U+0000–00FF plus common punctuation. A tighter subset (Basic Latin only) is **not specified** and was not measured; see Gaps.

## 3. Components, variants and states

States are default · hover · active · focus-visible · disabled · loading. Where a state cannot happen, C03 says why rather than inventing one. Sources: C01 (Day), C02 (Night), C03.

| Component | Variants | States drawn |
|---|---|---|
| Button | Primary, Secondary, Ghost, Icon | all six (C01) |
| Segmented control | Plot · List | all six; no motion on switch |
| Tabs | Impact · Findings · Tests (1024) | all six |
| Search field | with "/" hint | all six |
| Filter chip | Confirmed, Conditional, Heuristic, Not analysed (with count) | all six |
| Checkbox | "Show tests" | all six |
| Switch | — | all six; retired from the toolbar, settings only |
| Tree row (List) | package, module | default, closed, hover, selected, focus-visible (C01); active; disabled and loading n/a (C03) |
| Plot node | source, test × confirmed, conditional, heuristic, not-analysed, changed, selected, focused, dimmed | C01; hover (2.5 px outline), press (d1 fill), disabled and loading n/a (C03) |
| Ring label | "k hops n" | default, hover, active, focus-visible; a ring with 0 is text; loading n/a (C03) |
| Sector label | static; button on aggregated plots | C01 static; six states for the 2,000-module plot (C03) |
| Text link | e.g. "Explain the score" | default, hover, active, focus-visible; disabled and loading n/a (C03) |
| Finding row | Info, Notice, with code and subject | default (C01); hover, active, focus-visible; disabled and loading n/a (C03) |
| Basis chip | confirmed, conditional, heuristic, not-analysed | static |
| Level mark | Low, Medium, High | static, `role="img"` with the word |
| Hop numeral | badge (outlined), plain | static |
| Path label | upright, slanted (test), middle-truncated | static |
| Course-line leg | confirmed with label and hop badge, conditional | static; motion in D02 §2 |
| Score scale | segments ordered by contribution, hollow floor, marker; a segment is labelled with its points in the side column and on the phone, and with its factor's number only beside the factor table (E06), where the numbers are decoded (C12.8, CRITIQUE-2 #4: the prototype's E01–E04 and E11 artboards are updated; their PNGs in design/screens still show numbers) | static |
| Aggregate count mark | — | static |
| Factor table row, cautions box, empty-state block, title block, the key, tooltip, toast, banner (info, warning), popover, dialog, code line | as drawn | one state each; their controls carry the states |

## 4. Screens and pages

| Artboard (screen file) | What it fixes for the build |
|---|---|
| E01 plot calm: day/night 1440, day/night 1024 | Toolbar, plot, findings and related tests (left), score and key (right). At 1024, Impact · Findings · Tests tabs and the limits in a scrolling side column |
| E02 plot selected (3 hops): day/night 1440 and 1024 | Course line with file:line on each leg; inspector "Why it is here" with a basis chip per step and a sentence naming the weakest basis |
| E03 ring focused | Ring 2 focused from its label; other bands fade; dimmed labels in `--ink3` |
| E04 tests shown | Squares for tests, slanted names; chips count every drawn line (91, 2, 1); a heuristic link explained in words |
| E05 list transitive: day/night | List view: hops as columns, packages as bands, every module named |
| E06 score: day/night | Factor table with value, cap, weight and points; method note per factor; the uncalibrated-weights sentence |
| E07 findings and tests | Findings list; related tests with the "Imports" and basis columns; "a test by its file name only" qualifier |
| E08a key popover, E08b key reference | The key in a popover, and a reference page with cautions |
| E09 2,000 modules | 100 aggregated sectors, one opened (pkg7); bars are linear counts; module and hops table |
| E10a–g states | No Python change; nothing affected; parse failure; newer report version; damaged data; phone 390 (list first, plot second); loading (no progress bar) |
| E11 150-module stress: day/night 1024 | Every node distinct; past about 50 plotted, names come from the list, search and focus |
| S01 home: day/night 1440, day 390 | Title-block hero, three scroll steps, "What it cannot see", install (two stacked options, full-SHA pins), footer |
| S02 docs: 1440, 390 | Docs template: nav, column, "On this page", callouts |
| S03 demo: 1440, 390 | The explorer embedded on the site |
| S04 not found | Site error page |
| M01 comment | The Markdown comment (see §7) |
| X01 social image | 1280 × 640 README and social card |
| T01, D01, D02, Q01, Main | Tokens; craft details at 400 %; motion; legibility checks; contents |

Canvas notes to honour:
- **North gutter (E01–E05):** keep the 14° gutter at north.
- **Label placement (E02, E04):** the label placer tests against legs and test squares, not only nodes.
- **Phone (E10f):** 44 px hit area, or the phone plot is view-only.
- **Error message (E10e):** escape quoted report text and cap it at 80 characters.
- **Site (S01, S03):** Copy copies the full workflow file; the demo embed hides its own theme toggle.
- **Level cells (C01):** consider three short bars.
- **Sounding (D02):** retired; site sections step ring by ring, never as a sweep.

## 5. Motion storyboards (D02)

| # | Name | Trigger | Frames | Duration | Easing | Reduced motion |
|---|---|---|---|---|---|---|
| 1 | First paint | first load, once; not on theme change or re-filter | plot paints complete; marks fade 0 → 1 | 200 ms | ease-out `0.23, 1, 0.32, 1` | none: the plot appears complete. The 1300 ms sounding frames are kept as a record of what was removed |
| 2 | Course line | click, or Enter on the focused module (roving focus never animates) | unrelated marks dim to `--ink4` (160 ms, ease); legs draw from the change outward by clip reveal, 90 ms each; inspector rows fade 120 ms; selection ring 120 ms; deselect retracts outermost first at half the time | 90 ms per leg, cap 500 ms (3 legs: 270 ms; deselect 135 ms) | in-out `0.77, 0, 0.175, 1` | all legs at once, 100 ms fade |
| 3 | Score assembly | first paint and when the score panel opens; not on re-render | segments extend in order of contribution, 50 ms apart, 120 ms each; total appears with the last; level cells and word together | 300 ms | ease-out | final state |
| 4 | Ring focus and filters | ring label click or Enter; filter chip | other bands fade, focused rules to 1.5 px; filtered marks fade; counts swap in one 80 ms crossfade | band 180 ms (Esc reverses 120 ms); filter 140 ms | ease-out | instant |
| 5 | Open an aggregated sector | select a sector | span widens to 64°, neighbours compress; bars fade; modules fade in 12 ms per ring; labels at 280 ms; close is the reverse | 280 ms (close 200 ms) | in-out | crossfade 120 ms |
| 6 | Theme change | Day/Night toggle | one page crossfade (view transition); selection, scroll and focus kept | 160 ms | ease | instant swap |
| 7 | Micro-interactions | press, tab, tooltip, toast, copy, sort | press scale 0.97 (120 ms, release 160 ms); tab underline 180 ms in-out with 120 ms panel crossfade; tooltip after 400 ms rest, in 140 ms, out 100 ms, instant for neighbours; toast 240 ms in, 180 ms out, stays 4 s, paused on hover; copy icon to check with 2 px blur, 160 ms, back after 1.6 s; sort rows FLIP 200 ms, instant over 30 rows | as listed | as listed | colour only; toast and tooltip fade 100 ms; instant sort |
| 8 | Site scroll steps | each section crossing 40 % of the viewport (IntersectionObserver) | 1: the centre only; 2: rings set ring by ring; 3: the course line (storyboard 2); scrolling up steps back instantly | 280 ms per step | in-out | the static sections, also used without JS |

Never animated:
- roving focus;
- the Plot · List switch;
- typing in search;
- hover over nodes and rows (colour only);
- scrolling the list;
- the theme toggle by shortcut;
- the Markdown comment;
- any number (no number ever counts up or rolls).

## 6. Who builds what

| Part | Chunk |
|---|---|
| Tokens (colour tables, type, space, radius, borders, line styles, geometry, motion tokens) from `cd1.2-tokens.json`; fonts | C9 tokens (C9.2) |
| Mark grammar, aggregate marks | C9.3 (ADR-0014 consequences) |
| Primitives: button, segmented control, tabs, search, chip, checkbox, tree row, link, badges, chips, level mark, tooltip, toast, popover, dialog, banner | C9 primitives |
| Motion language: tokens, reduced motion, storyboards 6 and 7 as primitives | C9 motion language |
| Lab, shots and design-language skill | C9.5 |
| Explorer: plot layout (rings, sectors, north gap, label placement), aggregation, inspector, list, score panel, key, states E10a–g, 1024 tabs and the scrolling side column, phone layout | C10 (aggregation gate C10.2) |
| Site: home, docs, demo embed, 404, social image | C11 |
| Motion: storyboards 1–5 in the explorer, 8 on the site | C12 |
| Markdown comment changes (§7) | C13.5 |

## 7. Comment layout against `reporting/markdown.py`

The comparison is between M01 and the renderer's real output for 50edf97..3541022 (`prscope analyze --markdown`, run 2026-12-04). These are the changes the design asks for. They are made in **C13.5**, not here.

1. **Verdict line.**
   - The renderer prints `**Potential change impact: 68/100 · HIGH** · head <code>3541022</code>`.
   - The design uses the level word in sentence case ("High"), then one plain sentence of reach: "29 modules import the changed files directly and 8 more through them; 55 tests are related: 54 import a changed or affected module and 1 matches by file name."
2. **Disclaimer wording.**
   - The design reads "Potential impact found by static import analysis. A module that depends on a changed file is not necessarily broken."
   - The renderer reads "PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken."
3. **Related tests count.** The summary table shows 54 (import-related only). The design counts the name match too: **55**, the same as the explorer.
4. **Heading.** "### Test impact" becomes "Related tests" (CD1.4 decision).
5. **Factor table.** The design drops the Reason column (Factor, Value, Weight, Points). It replaces the long score paragraph with one sentence: "The score is how far this change reaches through imports, not the chance of a defect. Its weights are uncalibrated: no defect data was used to choose them."
6. **Small graph.** The design adds a "Graph of the nearest dependents": a fenced `mermaid` block inside `<details open>`. Each arrow is an import from dependent to changed, labelled with its basis, with no fills or colour. It is on the safe-to-cut list (CLAUDE.md item 4).
7. **Footer.** The design links base and head as full commit links and adds "Open the explorer (report artifact)". The renderer has plain codes and no explorer link. The renderer's "configuration: defaults, roots …" part is **not specified** by the design; keep it.
8. **Limitations.** Same seven lines and order. The design writes codes in parentheses as plain text; the renderer uses backticks. This is not a requested change (keep backticks).
9. **Not specified by the design, so keep the renderer:**
   - the "Changed files", "Transitively affected" and "Changed modules no test imports" lists;
   - the By import / By heuristic split;
   - the HTML-escaped paths.

## 8. Gaps and the assumption each build will make

| Gap | Assumption |
|---|---|
| Font subsetting beyond Google's `latin` subset; OFL treats a modified font as a Modified Version, and "Plex" is reserved | Ship Google's unmodified `latin` woff2 files with OFL.txt (105,556 B). Any further subsetting is an ADR in C9.2 |
| `motion.select` 240 ms against storyboard 2 (dim 160 ms, legs 90 ms each) | Storyboard 2 governs. C9 drops or renames `select` |
| Widths 360 and 768 (design-review checks them); the canvas has 390, 1024 and 1440 | Below 1024 the explorer uses the 390 layout (list first, plot second); 1024–1439 uses the 1024 layout. The site's fluid columns follow S01 at 390 |
| Night versions of E03, E04, E07, E08, E09, E10a–e, E10g, S02, S03 and S04 | Token swap only; no layout change |
| Forced-colors mode | System colours; line patterns, hatching, fill and words carry every meaning. Checked in C9 |
| The label-placement algorithm | Greedy by importance (changed, selected path, 1-hop), tested against nodes, legs, labels and the north gap; a label that cannot be placed appears only in the list and on focus |
| When the plot stops naming modules | From E11: past about 50 plotted. Aggregation above 300 visible nodes (ADR-0014) |
| Large reports at 1024 and 390 | The E09 rules, at those widths |
| Phone plot touch targets | 44 px hit areas around nodes; if they overlap, the phone plot is view-only and the list is the control |
| Missing report.json | The E10e layout with its own sentence |
| Icons not drawn | The D01 rules: 16 px grid, 1 px strokes on the half-pixel grid, square caps, mitred joins |
| Keyboard map beyond "/" for search, arrows, Enter, Space and Esc | No other shortcuts |
| Level cell shape | Keep the three cells until C9 decides on bars |
| E07's "Python 3.15.2" | It comes from PR #8's report and was not re-checked; C9.5 shots render from a fresh report |
| Should a test role need a `tests/` path? | Out of design scope: classifier follow-up |

## 9. Reconciled in CD1.5

- **Mark grammar, checked again over every artboard:**
  - dashed only for conditional (edges, node outlines, chips, the key, the 2 conditional links in storyboard 4);
  - dotted only for heuristic;
  - hatched only for not analysed;
  - magenta only for changed files and their labels and counts.
  - No violation remained after CD1.4.
- **M01:** the Related tests cell now reads 55, matching its own sentence and the explorer. *Corrected in C13.5 (ADR-0064):* 55 counts relations, and one test file has two (an import and a name match); the report and the explorer count 54 test files, and the comment keeps 54. Its note said `:---:` for right alignment; it now says `---:`.
- **D02:** the reduced-motion row for first paint now says "none: the plot appears complete", matching the retirement note.
- **T01 and `cd1.2-tokens.json`:**
  - score type 32/36 (was 44/44);
  - "Ring tint" (was "Range band");
  - `--ink4` job;
  - outlined hop badge;
  - the mark in ink only;
  - sector opening 280 ms (the token said 360; storyboard 5 and CD1.3 say 280).
