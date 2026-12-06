# Critique 2: the explorer and the site after motion (C12.8)

Round 2 of the design critique, after C12's motion and before the release chunk. Round 1 (CRITIQUE-1.md) reviewed the design system in the lab; this round reviews what ships: the explorer on its five demo reports and in the lab, and the static site (home, docs, demo, 404).

## Method

- **Shots first:** `python tools/dev.py shots` at 88bcdd1: OK, 270 shots, smoke on 19 samples over 114 pages, motion contract pass in both reduced-motion modes.
- **Impeccable critique** (`/impeccable critique`), as its playbook asks: two isolated assessments per target, never shown each other's output.
  - Assessment A, the explorer: a sub-agent with the playwright MCP server, on the five demo pages and the lab (`?zoom=4` for the controls), 1440, 1024 and 390, Day and Night.
  - Assessment A, the site: a sub-agent with the chrome-devtools MCP server, home, docs, 404 and a glance at the demo, 1440, 1024, 390 and 360 at 4x (400 %), Day and Night, the home narrative scrubbed with motion allowed.
  - Assessment B: Impeccable's detector (`detect --json --no-config`) on `web/src` and `web/site/src`, and on seven built pages at 1440×900 and 390×844; every finding opened and classed real or false.
- **Impeccable audit and polish:** their checklists (accessibility, performance, theming, responsive, implementation integrity; flow, layout and type, colour, interaction and state, copy) were run as part of the director's pass below and their findings merged here; the audit score is below.
- **The taste skill's pre-flight** (landing page only, ADR-0038: the skill stays off and its scripts are run by hand): copy-lint 0 FAIL, 1 WARN (code line numbers read as a stat strip: false). `gate.mjs` printed `GATE: OFF (no build active)`; arming it writes `.taste-skill/` state, so its checker (`consistency.mjs --quick --widths 1440,390`) was run instead. Its 55 FAILs are the kit's landing template (one screen per section, CTAs, moments, no captions, AAA text) against a page whose design language asks for the opposite; the real ones are merged below (hero snippet, tap size, theme-color).
- **My own pass, as the design director who wrote the brief:** every control at 400 % (lab `?zoom=4`, computed styles in the in-app browser), the plot at 1x, type against the scale, spacing and optical alignment at 390 and 1440, every use of magenta and of the line styles, and every string against the honest-impact word list.
- **The sameness test:** the second-opinion sub-agent was shown the explorer, the home page and REFERENCES.md "What everyone else's version looks like", and asked what could belong to another product and what looks unfinished. Its answer is under "Sameness test".
- Impeccable's interview questions were not asked: CLAUDE.md forbids stopping to ask, so the answers come from PRODUCT.md, DESIGN.md and the handoff.

Severity: **high** = misleads, hides information or breaks a written rule of the design language; **medium** = visibly wrong or inconsistent, with a workaround; **low** = polish. Every high and medium finding is fixed, one commit each, unless the last column gives the reason it stands.

## Scores

| Surface | Impeccable critique (Nielsen) | Note |
|---|---|---|
| Explorer | 28 / 40, Good | Error recovery 4 (the damaged-report state); Match, Consistency and Recognition 2 |
| Home | 22 / 32, Good (7 and 10 n/a, Persuade) | Consistency and Aesthetic 2 |
| Docs | 29 / 40, Good | Flexibility 2 (phone navigation) |

Impeccable audit (technical): accessibility 3, performance 3, theming 3, responsive 3, implementation integrity 3: **15 / 20, Good**. No P0. Detector: `web/src` 2 findings and `web/site/src` 1 advisory, all false positives (ADR-0042's leading rule on selected rows, a vendored kit theme that never ships); the page scans add the cream ground (ADR-0034, CRITIQUE-1 #23, false) and three real ones (D1–D3).

## Findings

Sources: E = explorer assessment, S = site assessment, D = detector, P = my own pass, T = taste pre-flight. Several findings with one cause are one row.

### High

| # | Finding | Sources | Fix, or the reason it stands |
|---|---|---|---|
| 1 | The course line's labels collide with module labels: on the home hero and step 3, "changes.py:16" overprints "analysis/parser.py" (47×11 px); in the narrow drawing "report_schema.py:23" sits 4 px under "changes.py:16"; legs cut through other labels. The label the narrative points at is illegible. | S1, S2, P | Fixed: a module label off the course yields to the course line: it is hidden when it overlaps a leg label, a hop badge or a leg (`course.ts`), so the course's own labels always read. (C12.8n, 89dba83) |
| 2 | Sector labels and the inner neatline are not obstacles for module labels: "tools 3" runs into "reporting/summary.py", "reporting/validate.py" touches the inner neatline at 7 px, "github/run.py" touches it at 1024. | E8, S3 | Fixed: sector labels are placed first, and a module label that would come within 4 px of one gives way (a count outranks a name); a module label keeps 11 px from the sheet edge. (C12.8o, cf74a44) |
| 3 | A selected leg runs through the centre caption ("15 changed") and the change's own "changed" label sits on hop badge 1 in the narrow hero. | E7, S1 | Fixed: the caption is drawn over the legs, on a patch of the disc's own ground, and under the badges, so a leg passing under it is cut there and its count always reads. (C12.8p, fcb7dab) |
| 4 | Score scale numbers read as points: the side column's scale prints factor numbers ("1 3 4 2") that nothing in view decodes, so readers add them up and fail to make the score. The handoff draws the numbers beside the factor table (E06), which the side column does not have. | E1 | Fixed: the compact scale (side column, phone) prints each segment's points, which sum to the score; the full scale beside the factor table keeps factor numbers. Handoff summary updated (E06). (C12.8s, 76c5889) |
| 5 | Inspector "Why it is here" paths hard-clip mid-word with no ellipsis ("src/prscope/reportin" with "changed" against the cut). | E2 | Fixed: the legs and the origin row use PathLabel's `fit`, so they middle-truncate with the full path for assistive technology. (C12.8e, 29406ff) |
| 6 | The score dialog is 340 px wide but its factor table needs 391: Weight and Points, the answer columns, are behind a sideways scroll; it also opens scrolled 363 px down because focus goes to Close at the bottom. | E3 | Fixed: the score dialog is a "reading" dialog: 576 px wide (capped by the viewport), focus starts at its title and it opens at its top; on phones its headers may wrap and a reason may break anywhere, so the table fits. (C12.8f, 75055cc) |
| 7 | On the 2,000-module plot the change is a lone magenta dot: no "changed" label, no caption, no sector count. Magenta is never alone (design language). | E4 | Fixed: the change's caption is drawn whatever the aggregation, and the changed sector keeps its magenta count when other labels are shed. (C12.8q, 93b2b69) |
| 8 | Radar costume: an aggregate of one module is drawn as a long unlabelled radial bar (a sweep hand), and at 100 sectors the boundary ticks ring the outer circle like a bezel. Unlabelled ticks also read as stray scratches on the home plot. | E6, S11 | Fixed: a group of one module is drawn as its node, never as a bar; a boundary tick only beside a labelled sector; a sheet of more than 24 sectors names about ten, evenly spread, plus every changed sector (handoff E09). (C12.8r, 22d8aba and C12.8ab, d096467) |
| 9 | At 390 the second tab set opens on "Impact", whose panel is empty (the score moved above the list). | E5 | Fixed: below 1024 the side tabs are Findings and Tests; the score stays first. (C12.8g, bf2d26f) |
| 10 | At 390 the list table needs 600 px and scrolls inside its frame, so the Basis column shows "Confirme" and Via and Origin are off screen; the list tabs are clipped at "Fin" with no cue. The handoff's phone list is one line per module. | P, E15 | Fixed: below 600 px the table drops Via and Origin (the inspector gives the why on selection) and fits the screen; the tab strip shows an edge shade when it scrolls. Handoff summary updated (phone list). (C12.8h, 76cfa5b) |
| 11 | The demo page's comment preview is unstyled: it uses `.prose`, but prose.css is loaded only by the docs layout, so headings fall back to browser sizes, a blockquote runs 177 characters a line and the footer `<sub>` is 11.7 px, under the 12 px floor. | D1, E28 | Fixed: the demo page imports prose.css, and `sub` is micro size. (C12.8i, a28d6e3) |

### Medium

| # | Finding | Sources | Fix, or the reason it stands |
|---|---|---|---|
| 12 | Night ghost buttons carry the raised controls' 1 px inset highlight, so a line floats over "Full key" with no box under it (400 %, computed `box-shadow`). | P | Fixed: ghost buttons have no edge. (C12.8b, 6cd89c8) |
| 13 | Disabled text is `--p-ink3` (= secondary text), so a disabled ghost button cannot be told from secondary text; the handoff says ink4, text only when disabled. | E14 | Fixed: `--control-disabled-text` is ink4, as the handoff's token table. (C12.8c, 3ba495b) |
| 14 | Ghost buttons at a column's edge indent their label by their 12 px padding ("Explain the score" at 1052 against 1039; 29 against 16 at 390; findings "Show …"). | E20, P | Fixed: Button's `hang` option pulls a ghost button's padding outside the column so its text aligns. (C12.8d, c9b7396) |
| 15 | The reading measure is 72ch, but ch is a zero of the condensed face, so site prose sets 90 to 97 characters a line (DESIGN.md: about 75). Single words strand on last lines across site prose. | D2, D3 | Fixed: the measure is 30 times the reading size (510 px: the face averages 0.404 em a character, so about 74), and site prose uses `text-wrap: pretty`. (C12.8j, 98c71c3) |
| 16 | The demo's sample picker shrink-wraps each card at 390, so the five cards are ragged. | P | Fixed: below 600 px the samples are one full-width column. (C12.8k, b7fd43c) |
| 17 | Running sentences set in the data face: the list lede and the 390 plot caption are Soundings Mono 12 px; mono is for data. | E22, P | Fixed: both are lettering at small size. (C12.8l, 4cfc9c4) |
| 18 | One word, two counts: the list tab "Changed 137" (all files) beside the plot's "15 changed" (Python files); the home hero says 12 Python files changed, the plot sector 8 changed (8 source, 4 tests). | E9, S7 | Fixed: the tab is "Changed files"; on the home page step 1 says "12 Python files: 8 source modules and 4 tests" above the list it describes. (C12.8m, 7666f1d and C12.8w, fdbf09e) |
| 19 | Explorer copy: "Changed modules no test imports" (ungrammatical), its empty text is a double negative, "Test impact" where the handoff and PRODUCT say "Related tests", "4 bases on", "2100 modules" without a separator, "· 24 / at 7 hops" broken across lines. | E24, P | Fixed: "Changed modules no test imports" → "Changed modules that no test imports"; "Every changed module has a test that imports it."; "Related tests"; "All 4 bases shown" / "2 of 4 bases shown"; thousands grouped; each "n at k hops" kept on one line. (C12.8m, 7666f1d) |
| 20 | Site copy: the film caption calls the comment a "verdict" (the score is never a verdict); the pre-release banner says "the install steps below" on pages with nothing below; "Hostile names are safe" overclaims; "blast radius" in reader copy. | S12, S25, S31, S32 | Fixed: "arrives with its potential change impact"; "the install steps work from v0.1.0"; "Hostile names are escaped"; "reach". (C12.8z, 0d79ea3) |
| 21 | Synthesised faces: the Key's "set slanted" sample is a faux oblique of the sans (no sans italic is embedded; the rule is Plex Mono italic); configuration keys ask mono for 600, which is faux bold. | E12, S28 | Fixed: the Key sample is mono italic; mono emphasis is medium (500); `font-synthesis: none`. (C12.8v, 0ec8ea9) |
| 22 | The hero snippet cuts the one line that matters, the pin, at every width. | S8, T | Fixed: the hero snippet wraps long lines with a hanging indent. (C12.8x, 516380f) |
| 23 | Home step 1 sets test files upright with no square and no "test"; step 3 numbers its list 1–3 opposite to the plot's hop badges. | S6, S5 | Fixed: tests in step 1 use the test lettering (slanted mono, square, "test"); step 3's list is numbered by hop, as the badges. (C12.8w, fdbf09e) |
| 24 | Focus on a segmented control (Plot · List, Day · Night): the 2 px ring at a 2 px offset lands on the group's own border and merges with it, and on the pressed segment focus can hardly be told from pressed (400 %). | S17, E19 | Fixed: segments take the inset ring rows and tabs already use, in the inverse colour on the pressed segment. The inset exception is recorded in the design-language skill. (C12.8u, 487f61a) |
| 25 | Docs configuration tables break identifiers mid-word ("init_changed_with_dependen / ts") and label the key column "Type". | S24 | Fixed: a default breaks only after `_`, `,` and `=`; a "Key" header row names the key rows. (The first column's "Type" was already right.) (C12.8aa, dd9eae1) |
| 26 | The film sits between "Copy one of the two sets" and the sets, breaking the install steps. | S14 | Fixed: the film is its own section after the limitations. (C12.8y, 99c16cf) |
| 48 | At 1440 the plot and the right column scroll away with the long left column (findings, tests, limits), so a reader of the tests loses the plot and the page shows a dead area under it. The 1024 layout already keeps its side column in view. | Sameness, P | Fixed: at 1440 the plot column and the score and inspector column stay in view (sticky), as the 1024 side column does. (C12.8t, e9529ff) |
| 27 | Docs at 390: three disclosures (site menu, Docs menu, On this page) in two border styles before the first sentence. | S20 | Stands: merging the docs menu into the site menu is an information-architecture change to C11's docs shell; recorded as a C13 follow-up. |
| 28 | "Reading the report" explains a visual report without showing the plot or the comment. | S22 | Stands for C13 docs: embedding the build-time PlotFigure with callouts is new content, not polish. Follow-up recorded. |
| 29 | The home page never shows the real report's score (68, High), one of the product's three promises. | S4 | Stands: the handoff's home (site-home-day-1440) has no score; adding one is a design change to storyboard 8. Follow-up for C13 with a Claude Design pass. |
| 30 | At 390 the first screen is the headline and the YAML snippet; the plot and buttons are below the fold. | S9 | Stands: the handoff's phone home (site-home-day-390) draws this order. The snippet is shorter after #22 (wrapped, not wider). |
| 31 | Limitation lines show raw codes ("(possibly-internal): 5"). | S10 | Stands: the text is the report's own limitation line, written by the Python renderer and pinned by goldens; already an open canvas note for C13.5 (comment copy). |
| 32 | The film is a generic browser mock (window dots, skeleton bars, `code.example`). | S13 | Stands: it is labelled made-up, and the film is rendered from the C12.6 Stageshow scene; re-filming is outside this round. Follow-up: neatline frame and real fixture lines in C13. |
| 33 | Dashed and dotted 8 px nodes are hard to tell apart at 1x, and a dimmed heuristic node nearly vanishes. | E13 | Stands: the dash, dot and hatch values are the handoff's (CD1.5) and change the mark grammar for every surface; the basis word on focus and in the table carries the meaning. Follow-up for a Claude Design pass before v0.1.0. |

### Low

| # | Finding | Sources | Reason it stands, or the fix |
|---|---|---|---|
| 34 | The demo reports are all confirmed-only, so a visitor never sees dashed, dotted or hatched marks. | E (verdict) | Follow-up for C13: add the conditional-imports fixture to the demo set (sample data is generated; the demo set is C11's). |
| 35 | Heuristic chip "0" beside "By heuristic 1" in the tests column. | E10 | Stands: the chips count edges drawn on the plot; a heuristic test link is a mapping, not an edge (honest-impact 4), and the tests column names it "By heuristic". Follow-up: say so in the Key's chip line. |
| 36 | Some nodes stay unlabelled with room to spare. | E11 | Follow-up: try the other side before dropping a label. |
| 37 | The findings strip above the plot repeats the Findings column at 1440; List's Tests and Findings tabs repeat the side column. | E16, E18 | Stands: the handoff draws List's five tabs beside the side column (explorer-list-transitive); the strip is the plot column's own summary at every width (C10.5), so the plot never shows without its findings. Revisit with the C13 layout pass. |
| 38 | Title block 17/22, theme segments 13/20, code 12/20 and inline code 13/28 are off the type pairs. | E17, S30 | Stands: 17/22 is the title block as drawn (C01, a component value in tokens.css); code line heights are CodeLine's (C9.4). Recorded in the scale notes. |
| 39 | Off-scale component spacings (tooltip 5, popover 14, toast 10, banner 10/20, title block 14, tab gap 20). | E27 | Stands: each is a C01 component value traced in CRITIQUE-1 #20; the parity test pins them. |
| 40 | Sector and place labels in sans without soundings figures. | E23 | Stands: they are single counts, not columns; every column of numbers is mono or tabular (checked). |
| 41 | The Changed table repeats a magenta "changed" word on every row. | E25 | Stands: the word keeps magenta from standing alone (the wash is colour only). |
| 42 | Segment hover snaps; the switch thumb moves on ease-out. | E26 | Stands: the segment's pressed swap must not fade (C9.4); the thumb is a state change, not a move on screen (MOTION.md, C12.4b). |
| 43 | The centre stop's tooltip anchors under the whole ring 0 disc. | E21 | Follow-up (plot tooltip anchoring). |
| 44 | Half-empty limitations and film sections at 1440; the narrative's blank text column between steps; the film's pause button over the screen corner. | S15, S19, S16 | Stands: the measure, not the sheet, sets the width of running text; the narrative's gaps are its scroll distance (C12.5); the pause sits where the film is (C12.7e). |
| 45 | Copy buttons look different on home and in docs. | S18 | Follow-up for C13 docs. |
| 46 | Docs: self-linking breadcrumb on the index; "Full at" header; no score level in the factor table's Score row; no heading permalinks; plain 404. | S21, S23, S26, S27, S29 | Follow-ups for C13 docs. |
| 47 | Touch laptops at 1024 get 24 px header targets; the header home link is 26 px tall at 390; no theme-color meta. | S33, D4, T | Follow-up for the C13 a11y pass (24 px clears WCAG 2.5.8). |

## Outcome

- **Fixed:** all 11 high and 16 of the 23 medium findings (#12 to #26 and #48), in 27 commits (C12.8b to C12.8ab), each with its regression test (mostly `web/src/ui/critique2.test.ts`) and a re-shoot of the screens it touches. #18 and #8 took two commits each (#8's second moved a lone node off the ring labels after the full shots caught it under one).
- **Stands, with the reason in its row:** medium #27 to #33 (four are design or content changes for C13 or a Claude Design pass; #31 is the Python renderer's copy, pinned by goldens; #32 and #33 change the film or the mark grammar). Every low finding is a follow-up or stands, as its row says.
- **Design changes made in the prototype first:** #4 (E01 to E04 and E11 artboards; HANDOFF_SUMMARY "Score scale"). #8's sampled sector labels and #10's phone list move the code toward the handoff (E09, E10f), so the prototype needed no change.
- **Process notes:** a first full `python tools/dev.py verify`, run while three review agents drove two browsers, was a quarter through pytest after 17 minutes, so it was stopped and each fix ran the web workspace's verify (lint, check, 2,000-odd tests, build, check-site, check-explorer), static-only, graph-check, the detector on the changed files and scoped shots, and the full verify (7 min 11 s alone: 9 steps OK) and the full shots ran at the end. The full shots caught one failure, fixed in C12.8ab. Two token changes re-filmed the review demo (its source hash covers tokens.css). C12.8n's header is `fix(plot)`, not the brief's `style(design)`; it is pushed and stays.

## Sameness test

The second-opinion sub-agent saw the explorer (1440 Day, 390 Night, the 2,000-module demo in Night), the home page (1440 Day, 390 Night) and REFERENCES.md's list. Verdict: **agree with changes**. Nothing from the list appears (no purple gradient, hairball, glow, dial, traffic lights, bento grid, counters or accent word). What it named, and what happens to each:

| It said | Where it lands |
|---|---|
| The plot reads as a radar scope in Night: long strokes from the centre to the rim (a sweep arm) and rim ticks (a bezel) | Real: the strokes are aggregate bars of one module. #8 draws them as nodes and keeps ticks beside labelled sectors only. Warmer Night ring tints stand: they are the handoff's computed table (CD1.5). |
| The 2,000-module plot looks like a circular bar chart; "pkgNN 20" repeats 100 times | Partly #8 (ticks). Thinning sector labels on very large reports is a follow-up (the list names every module). |
| The hero is the stock developer-tool hero; the text box has a double frame | Stands: the title block's double frame is the handoff's (S01, design-language "Title block"); the copy and the plot are product-specific. |
| The big 1 / 2 / 3 step numerals | Stands: storyboard 8 and S01 draw them. |
| The ■■■ level cells, ⓘ icons and boxed basis chips | Stands: level cells are T01's (an open canvas note since CD1.4); the chip is BasisChip, the basis word beside its line sample (REFERENCES principle 3). |
| Clipped Basis column at 390; counts that disagree; label collisions; the cut snippet | #10, #18, #1–#2, #22. |
| Score segments run "1 2 3 5 4 6" with the last one crushed | #4: the compact scale prints points; the order is by contribution, as E06. |
| Dead areas at 1440 | #48. |
| The 390 Night plot is nearly empty | It is #8's lone-aggregate bars in place of nodes; fixed with it. |
| "4 bases on"; two tab sets at 390 | #19, #9. |

## What works (kept)

- **Magenta is the change and nothing else.** Every computed use on every surface: the change's mark and caption, changed counts, changed file names, the changed row's wash and word, the inspector's origin dot. None decorative (all three assessments and my pass agree).
- **The line styles carry basis only.** No CSS dashed or dotted border anywhere in site or explorer code; guides, rings, rules and frames are neutral hairlines; focus is never dashed or magenta.
- **Honest copy.** No forbidden word in any visible string; the score sentence ("not the chance that the change contains a defect") and "a test by its file name only" are kept as they are.
- **The damaged-report state** (cause, quoted error, Copy the error, what to do) scored the only 4.
- **Controls at 400 %:** crisp 1 px edges and 2 px corners, hover by fill and border, press 0.97 for a pointer only, exits faster than entries, 2 px ink focus ring.
- **Tabular figures:** every column of numbers is mono or `tabular-nums`.
