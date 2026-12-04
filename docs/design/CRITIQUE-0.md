# Design critique 0 (CD1.4)

Status: done 2026-12-04 · Decision: [ADR-0036](../adr/ADR-0036-critique-zero-claims-and-costume.md) · Canvas: [Soundings system](https://claude.ai/artifact/APp1LdjxRwUz2JAKPh5PvF) · Images: [design/screens/](../../design/screens/) (moved there and renamed in CD1.5; the name map is in design/handoff/README.md)

Two critiques of the Soundings canvas:
1. The author's own, as a design director, against the eight points of the CD1.4 brief.
2. A second opinion from the second-opinion subagent. It got the artboard images and the brief, not the author's conclusions.

Then what changed, and what is still open. Notes on the canvas carry the open items next to their artboards.

**Method.**
- Every artboard was rendered from its canvas file in headless Chrome (playwright MCP), at its own size, before and after the fixes.
- The squint test is the same capture with `blur(5px) grayscale(1)`.
- Contrast is computed from the token hex values, with WCAG 2.2 relative luminance.
- The 150-module plot is drawn from a real `prscope analyze` report of `large_synthetic(150, 7)`: 157 modules, 149 affected (12, 41, 66, 23 and 7 at hops 1–5), 58/100 Medium.
- Skills loaded first: impeccable (critique), emil-design-eng and design-review. design-taste-frontend is off until C9.1, so its SKILL.md rules were read directly and applied to the landing page only.

## 1. The author's critique

### 1.1 Squint test on the Explorer (E01, 1440 × 900)

**Before:**
1. The magenta change at the centre.
2. The score: "68" at 44 px semibold, with a solid ink-filled bar under it. Under blur the score bar was the darkest mass on the screen.
3. The limits box: a 1.5 px ink frame around the densest text block.

The nearest ring came fourth. Its 29 hollow nodes are light marks, and nodes painted over the ring label "1 hop 29".

**After:**
1. The change at the centre. Its count is now 34 px, so it is the largest figure in the plot.
2. Ring 1: the darkest band tint, with its label painted last so no node covers it.
3. The score: 32 px, and the segment fills changed from ink to the band tints with ink numerals.

The limits box keeps its place and its content, with a 1 px `--ink3` frame and no hatched icon. The blurred capture confirms the order. The only marks darker than the centre are the selected Plot button and the Day toggle in the chrome (see 1.8).

### 1.2 Mark grammar audit

Counted per artboard in the sources after the fixes: dash arrays, dot arrays, hatch fills and every `--mag` use.

| Artboard | Dashed | Dotted | Hatched fills | Magenta | Every use means |
|---|---|---|---|---|---|
| E01–E04, E08a, E10b–c, S03 (plots, key) | 0–4 | 0–4 | 1–3 | 30–35 | conditional or heuristic edges and outlines, the Not analysed place, changed files |
| E05, E06, E07, E09, E10a | 1 | 1–2 | 1–2 | 1–14 | filter chips and key swatches; changed files in rows |
| E11 (stress, both themes) | 0 | 0 | 1 | 3 | the Not analysed key; the one changed file |
| C01, C02 | 12 | 4 | 4 | 10 | the basis states of nodes, legs and chips |
| D01 | 28 | 26 | 26 | 6 | measured specimens of the four styles |
| D02 | 9 | 0 | 0 | 532 | storyboard frames of changed marks |
| T01, Q01 | 2–8 | 2–8 | 2–10 | 5–62 | token specimens; greyscale and contrast checks |
| S01 (home) | 0 | 0 | 3 | 117–124 | changed files on the three step plots |
| E10d, E10e, E10g, S02, S04, M01, X01, Main, C03 | 0 | 0 | 0–1 | 0–31 | X01: the changed files on the plot |

Decorative uses found and removed:
- **The hatched icon on "Limits of this analysis" and "What it cannot see".** On 21 artboards, plus the collapsed 1024 version on 4 more. Hatching means "not analysed". The limits box is about the whole analysis, so the icon diluted the hatch. It is removed.
- **The magenta dot in the PRScope mark,** on the site, the social image, the docs, the tokens and the details sheet. Magenta means this pull request. In a logo it decorates. The mark is ink-only everywhere now, as it already was inside the explorer.
- **The empty-state icon on E10a (no Python change), E10d (newer version), E10e (damaged data) and the Empty-state block on C01 and C02.** It was rings with a magenta dot at the centre. That claims a changed file where there is none, and it reads as a target. It is now the empty double neatline: a blank sheet.

No guide, ring, axis or focus treatment uses a dash or dot pattern.

### 1.3 Sameness audit against REFERENCES.md

| Cliché | Finding | Action |
|---|---|---|
| Purple gradient hero | none | — |
| Glowing node hairball | none; the 2,000-module plot aggregates by sector | — |
| Speedometer for risk | none; a linear scale. But its solid ink segments made it the heaviest object on the screen, like a progress bar | segments now use band tints with ink numerals |
| Traffic-light dots | none | — |
| Bento grid of feature cards | none | — |
| Live counters, false precision | none; numbers never count up (CD1.3) | — |
| Fake analysis progress | **the 1,300 ms first-paint "sounding"**: an outward sweep that looks like the tool is still searching | retired (see 1.4) |
| Disaster framing | none | — |
| One accent word in the headline | none | — |

Also mistakable for a default kit: **the iOS-style pill switch for "Tests".** It was the one rounded pill in a square, 2 px-radius system. It is now the system's Checkbox, labelled "Show tests".

### 1.4 Costume audit

Drafting convention stays: the double neatline, the title block, line types, the scale bar and dimension labels.

Nautical decoration goes:
- **The 1°, 5°, 10° and 45° neatline ticks.** 360 lines per plot measured nothing, because bearings carry no data. Removed on every plot, and in D01's neatline detail.
- **The first-paint sounding** (1,300 ms rings rippling outward). It is a sonar ping. The plot now paints complete, with one 200 ms opacity fade on first load and none under reduced motion. D02 keeps the old frames under a "Retired" notice as the record.
- **"Range band"** in the key and on the key reference page. Now "Ring".
- **"Course line"** in user-facing copy (the site's step 3 and the key reference). Now "import path". "Course line" stays as the internal name of the component and of the mark.

### 1.5 Density and legibility

- **150 modules at 1024 × 700:** new artboards `E11-Stress-150-1024` (Day) and `-night`. All 149 affected modules are drawn as distinct nodes.
  - Ring 3 holds 66 nodes at about 12.4 px pitch, so each 8 px node has 2.9 px clear.
  - Sector labels sit in the margin and are clamped inside the neatline.
  - Ring labels sit in a 7° gutter at north, where no node is placed.
- **The four line styles in greyscale (Q01 §1):** they are told apart by pattern alone, so greyscale changes nothing. Node outlines use the system's whole-number patterns: 4 dashes, or 6 dots on an 8 px node.
- **Contrast (Q01 §2):**
  - Every mark pair passes 3:1, and every text pair passes 4.5:1, except `--ink4` text: 3.94:1 Day and 4.41:1 Night.
  - `--ink4` was on two dimmed ring labels on E03, now `--ink3` (6.23:1 and 6.67:1). Otherwise it appears only on disabled controls, which WCAG exempts.
- **Colour removed (Q01 §3):** the 3-hop selection still reads in greyscale. The change is the filled marks at the centre with the word "changed", the rings are named, and every leg keeps its pattern and its file:line.
  - Greyscale magenta is #595959 Day and #9C9C9C Night.
  - Magenta against ink is only 2.38:1 and 1.74:1, so the shape and position cues are required, not optional.

### 1.6 Honesty

- **E04 (tests shown):** the basis chips said "Conditional 0" and "Heuristic 0" while the plot drew 2 dashed and 1 dotted test link. That is a count that hides a weaker basis. The chips now count every line drawn (91, 2, 1), and the caption says the counts include test links.
- **E09:** the sector table's numbers had no column name, so "4" could read as a score. It now has "Module" and "Hops" headings.
- No label, tooltip or animation says breaks, coverage or probability. "Potential impact, not breakage", "Related means connected by imports or naming…" and "not a probability that anything breaks" are on every score and test panel. The retired sounding was the one animation that implied ongoing work.

### 1.7 States

Interactive parts with fewer than six states on C01 and C02:
- tree row (5);
- plot node (selected, focused and dimmed, but no hover or press);
- ring label;
- sector label;
- text link;
- finding row (1 each).

The new artboard `C03-States-completion` draws each of them in default, hover, active, focus-visible, disabled and loading, in Day and Night. Where a state cannot happen, the cell says why instead of inventing one. For example, "a filtered-out package is hidden, never greyed".

Screens:

| Surface | Empty | Loading | Error |
|---|---|---|---|
| Explorer | E10a no Python change, E10b nothing affected | **missing → new `E10g-State-loading`**: the empty sheet and "Reading the report", no progress bar, because the page cannot know how far it has got | E10c parse failure, E10d newer version, E10e damaged data |
| Site | home, docs and demo are static; the demo's states are the explorer's | none (static HTML) | **missing → new `S04-Not-found-1440`** |

### 1.8 Other defects fixed

- Bottom sector labels ("1 changed", "4 changed") were struck through by the inner neatline on 18 plots. They are lifted 12 px.
- On the site home, the 40-character SHA lines were clipped in the side-by-side install boxes. The two options now stack, and the lines fit.
- On E09, the score scale was cut off at the bottom of the 900 px artboard. The sector table shows 5 rows ("and 15 more"), so the scale fits.

## 2. Second opinion

The second-opinion subagent saw all 46 artboard images, DIRECTION.md, REFERENCES.md and CLAUDE.md. It was asked three questions:
- "Is there anything here you have seen in another product?"
- "What looks unfinished?"
- "Where does this overclaim what the tool knows?"

It checked its claims against `src/prscope/analysis/risk.py`, `cli.py` and `examples/simple/prscope.yml`. **Verdict: agree with changes.** It reviewed the images from the first fix pass, so some of its findings had already been fixed by then. The author checked each finding against the real report for 50edf97..3541022 (`prscope analyze`, run again) before acting on it.

| # | Finding (reviewer's severity) | Right? | What was done |
|---|---|---|---|
| 1 | Limitations collapsed at 1024: "Limits 7" printed two (blocker, HC3) | Yes | Every limitation is printed in the side column at 1024 (E01, E02, E11, both themes); the column scrolls when a module is selected |
| 2 | E04 counts solid "imports" categories that include conditional links (blocker) | Partly | The report has 54 related tests by import, all confirmed, and 1 heuristic. The 2 dashed lines are a *changed* test (`tests/publish/test_run.py`) importing two modules inside a function. The panel now counts them apart, so 54 + 1 = 55 matches the left panel |
| 3 | C01 banner "The pull request has newer commits" needs the network (blocker, HC6) | Yes | It now reads "This report is for head 3541022. Later commits are not in it; the pull request comment shows the latest run." |
| 4 | E07 table runs into the right column (blocker) | Yes | Columns rebalanced (320, flexible, 380). The relation column is "Imports: a changed module". Checked: the table ends at x 1032 and the aside starts at 1040 |
| 5 | E06 says every factor grows with the logarithm (major) | Yes, verified in risk.py | Method note: log steps for direct reach and change breadth, linear for the other four, each rounded down once (E06 Day and Night, E08a) |
| 6 | Filled hop badges read as changed marks in greyscale (major) | Yes | Badges are outlined in the plots and the panels; Q01 redrawn |
| 7 | Magenta bullseye on the empty and error states (major) | Yes, also found by the author | Replaced by the empty sheet |
| 8 | E10a has placeholder versions and another report's findings and limits (major) | Yes: the `no-python-change` golden has no findings and five limitations | Redrawn from the golden; real tool versions; "listed below and not read" replaces "not analysed" for non-Python files |
| 9 | E10d "the comment is always current"; S01 "charts every module that imports the change" (major) | Yes | "the latest run that finished"; "every module that statically imports the change" |
| 10 | E09's sector bounds are solid lines from the change (major) | Yes | Now short ticks outside the outer ring |
| 11 | The course line draws with `stroke-dashoffset`, so a dashed leg grows solid (major) | Yes | D02: legs are revealed with a clip and keep their pattern |
| 12 | E02-1024 lacks the selected module's label and the first leg's file:line; E10c caption clipped (major) | Yes | Added; the caption ends inside the neatline |
| 13 | M01 "54 tests import them" (major) | Yes | "55 tests are related: 54 import a changed or affected module and 1 matches by file name." |
| 14 | E07 shows `analysis/test_impact.py` as a test with no qualifier (major) | Yes | The row says "a test by its file name only". Whether the role should need a `tests/` path is a follow-up |
| 15 | Ring labels touch nodes; legs cross labels; E04 label collisions; phone touch targets (major) | Yes | Ring labels paint last and one E04 sector label moved. The north gutter (`north_gap_deg` 14, already a token), legs against labels and 44 px phone hit areas belong to C10's layout code; canvas notes record them |
| 16 | E11 names no module at 150 (major) | Right that it names none | Kept as the rule: past about 50 plotted, names come from the List view, search and focus. Every node is distinct (Q01, E11). The aggregation threshold is C10.2's measurement |
| 17 | Plot icon is Lucide's `rss` (minor) | Yes | Now the sheet with the change and a leg, like the mark |
| 18 | "Test impact" title implies tests are affected (minor) | Yes | "Related tests", as in the comment |
| 19 | C03 node hover and press use the Selected double ring (minor) | Yes | Hover thickens the outline; press tints it |
| 20 | C01 "Hide tests" beside the toolbar's "Show tests"; the retired switch still drawn (minor) | Yes | "Show tests"; the Switch row is labelled as retired from the toolbar |
| 21 | Storyboard 8 still "a short sounding" (minor) | Yes | Renamed "ring by ring, once, never a sweep" |
| 22 | Factor count "5 factors" on E11 (minor) | Yes | 6: the zero-point factor still counts |
| 23 | Score segment order differs between screens (minor) | No | Segments are numbered by factor and ordered by contribution, so the order follows each report (CD1.3) |
| 24 | Level-mark squares look like a signal meter and share the test shape; S02 is a stock docs layout; the E10g frame looks like a broken image; two theme toggles on S03; raw codes in the limitation lines; E10e echoes report text; the site snippet's Copy gives an incomplete file; "Python 3.15.2" on E07 unverified (minor) | Mostly | Recorded as canvas notes and below. The empty-sheet frame stays: it is the same sheet the plot is drawn on, with one sentence beside it |

## 3. What changed

On the canvas ([Soundings system](https://claude.ai/artifact/APp1LdjxRwUz2JAKPh5PvF), published as version "CD1.4 critique fixes"):
- **Hierarchy:**
  - the score is 32 px and its segments are band tints with ink numerals;
  - the centre count is 34 px;
  - ring labels paint last;
  - the limits box has a 1 px `--ink3` frame.
- **Mark grammar:**
  - the hatched icons are gone from the limits headings;
  - the mark and the empty-state icon are ink-only;
  - hop badges are outlined;
  - E09's sector bounds sit outside the rings.
- **Costume:** the neatline ticks, the sounding, "Range band" and the user-facing "course line" are gone.
- **Sameness:** a checkbox replaces the pill switch, and the Plot icon is redrawn.
- **Honesty:**
  - E04 counts;
  - E06 method note;
  - E07 test-role qualifier;
  - the C01 banner;
  - E10a from its golden;
  - E10d and S01 wording;
  - M01's sentence;
  - limitations printed at 1024.
- **Layout:**
  - bottom sector labels;
  - the stacked install section on S01;
  - E07 columns;
  - E09 sector rows;
  - E02-1024 labels;
  - the E10c caption.
- **New artboards:** `E10g-State-loading`, `E11-Stress-150-1024` and `-night`, `Q01-Legibility`, `C03-States-completion`, `S04-Not-found-1440`, all listed on Main.
- **Tokens:** `cd1.2-tokens.json` has no neatline ticks and no sounding, and `--ink4`'s job says it is text only when disabled.

## 4. Open, with a note on the artboard

| Where | What | Owner |
|---|---|---|
| E01–E05, E10f, X01, S01 | Ring labels touch nodes that fall at north: apply the 14° north gutter in the layout code | C10 |
| E02, E04 | Labels crossed by legs or sitting on test squares: the label placer must test against legs | C10 |
| E10f | 8 px nodes against a 44 px touch size: give plot nodes a 44 px hit area, or make the phone plot view-only | C10 |
| E11 | The aggregation threshold (about 80 nodes per ring at 1024) | C10.2 |
| E07 | Should a test role need a `tests/` path? `analysis/test_impact.py` is classed as a test by its name | follow-up (RISK_MODEL / classifier) |
| E07 | "Python 3.15.2" copied from the PR #8 report, not re-checked | C9.5 shots |
| S01 | The simple-workflow Copy button copies an excerpt: copy the full file, or "Open the full file" | C12 |
| S01, X01 | The hero's framed title block beside the framed plot: two frames compete | C12 |
| S03 | Two Day/Night toggles: the embed hides its own | C12 |
| C01, E06 | Level cells are squares (the test shape) and read like a meter: try three short bars | C9 |
| E01, E10c | Limitation lines show raw codes, such as "(roots-suspect): 1." | C8 copy follow-up |
| E10e | Quoted report text must be escaped and cut to 80 characters (HC2) | C10 |
| chrome | The selected Plot button and the Day toggle are the darkest marks on the screen; acceptable for chrome, revisit if the squint test fails in C10 | C10 |

## 5. How it was verified

- Every artboard was rendered before and after (playwright, headless Chrome, each artboard's own size), and the 46 current images were exported to `design/handoff/`.
- Squint test: `blur(5px) grayscale(1)` of E01, before and after.
- Overflow on E07 was measured in the DOM: the table's right edge is 1032, the aside's left edge is 1040.
- Contrast was computed from the token hex values with WCAG 2.2 relative luminance (Q01).
- The counts were checked against `prscope analyze` for 50edf97..3541022, the `no-python-change` golden, and `large_synthetic(150, 7)`.
