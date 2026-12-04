# Design handoff (Chunk CD1)

Exports from the Claude Design canvases, saved as the work goes. The canvases are private artifacts in the maintainer's Claude account. The images here are the record anyone can read.

## CD1.1: three directions

- Canvas: [Soundings directions](https://claude.ai/artifact/XKRRLaKaeCj4JC5ZezKd6z), six artboards at 1440 × 900 and one note per direction.
- Choice and scores: [docs/design/DIRECTION.md](../../docs/design/DIRECTION.md).

The images were rendered from the canvas's artboard files in headless Chrome (playwright, 1440 × 900) on 2026-12-04.

| File | What it shows |
|---|---|
| `cd1.1-A-explorer.png`, `cd1.1-A-site.png` | A "Plotting sheet": the explorer and the site's first screen |
| `cd1.1-B-explorer.png`, `cd1.1-B-site.png` | B "Night watch" |
| `cd1.1-C-explorer.png`, `cd1.1-C-site.png` | C "Section", the wildcard |
| `cd1.1-stress-A.png`, `-B`, `-C` | Each direction's plot with a 150-module report (legibility test) |

**Data.** Every artboard draws real `prscope analyze` output, not invented numbers:
- Explorers and site plots: PRScope's own pull request #8, merge-base `7ea8fef`, head `5b21f80`. 170 modules were analysed and 83 are plotted (57 changed, 24 at one hop, 2 at two hops); the score is 84/100 High. The selected module is `src/prscope/analysis/findings.py`, two hops from `src/prscope/model/policy.py` via `analysis/graph.py`.
- Stress plots: the `large_synthetic(150, 7)` fixture from `tests/support/repo_builder.py`. 157 modules were analysed and 149 are affected, at 1 to 5 hops.
- The `chain`, `fan-in` and `deleted-module` fixtures were also run (38, 33 and 37/100, all Medium). They were used to check wording, not drawn: one report per explorer keeps the screens honest.

## CD1.2: the full Soundings system

- Canvas: [Soundings system](https://claude.ai/artifact/APp1LdjxRwUz2JAKPh5PvF), 38 artboards on six pages, plus a contents artboard (`Main`). The main flow is clickable: Plot → select `reporting/graph.py` → Show in list → Explain the score → Key.
- Tokens as data: [`cd1.2-tokens.json`](cd1.2-tokens.json). Decision: [ADR-0035](../../docs/adr/ADR-0035-soundings-tokens.md).

Every image is named `cd1.2-<artboard>.png` after its canvas artboard, so code can refer to it by name. They were rendered from the artboard files in headless Chrome (playwright) at each artboard's own size on 2026-12-04.

| Artboards | What they show |
|---|---|
| `Main` | Contents: every artboard and its title |
| `T01-Tokens` | Day and Night colour tables with computed contrast, type roles and scale, spacing, radius, borders, the four line styles at 1x and 2x, node and ring geometry, motion |
| `C01-Components-day`, `C02-Components-night` | Every component, controls in six states (default, hover, active, focus-visible, disabled, loading) |
| `E01`–`E06`, `E08a`, `E08b` | Explorer flow at 1440 × 900: calm plot, 3-hop selection, ring focus, tests with a heuristic link, List, Score, Key popover and reference |
| `E07` | Findings and test impact |
| `E09` | 2,000 modules: 100 sectors aggregated, one opened |
| `E10a`–`E10f` | States: no Python change, nothing affected, parse failure, newer report version, damaged data, 390-wide layout |
| `*-1024`, `*-night` | The explorer at 1024 × 700, and the Night theme |
| `S01`–`S03` | Site home, docs template and demo, at 1440 and 390 |
| `M01` | The pull-request comment, Markdown and `<details>` only, in a neutral frame |
| `X01` | Social and README image, 1280 × 640 |

**Data.** Every artboard draws real `prscope analyze` output:
- Explorer flow, site and comment: PRScope's own commit `3541022` against its parent `50edf97`. 160 modules; 12 Python files changed; 37 dependents (29 at one hop, 5 at two, 3 at three); 55 related tests, one by file name; 68/100 High. It replaces PR #8 from CD1.1 because PR #8 reaches only two hops and the brief needs a 3-hop selection: `reporting/graph.py` → `model/report.py:21` → `model/report_schema.py:23` → `model/policy.py`.
- `E07`: pull request #8 (the only report at hand with findings).
- `E09`: `large_synthetic(2000, 7)`: 2,100 modules, 1,999 affected over 8 hops.
- `E10a`: the `no-python-change` golden. `E10b`: a two-file fixture where nothing imports the changed file. `E10c`: the catalogue's `syntax-error-hub`. `E10d` and `E10e` show page states that need no report.

## CD1.3: craft details and motion

Same canvas, new page "Details and motion": two artboards, exported as `cd1.3-D01-Details.png` and `cd1.3-D02-Motion.png`. The craft pass also changed details on every other artboard, so all the `cd1.2-*.png` images were exported again from the current canvas; the token data in `cd1.2-tokens.json` was updated to match.

- `D01-Details`: everything at 400 % with its measurements. Button edges, the Night inner edge, the press and focus treatments, and each state-to-state transition. The four line styles as edges, as node outlines at 8, 10 and 12 px, as 1 px underlines and as chip borders, in Day, greyscale and Night. Node marks and how close nodes are spaced. The neatline (1°, 5°, 10° and 45° ticks, the corner, sector labels) and the range rings. The hop numeral, level mark, basis chip and path label. The course line, the score scale with a floor, row anatomy, the 1 px icon family and the new mark. Optical alignment and the 12 px minimum text size.
- `D02-Motion`: eight storyboards with milliseconds and easing, drawn from the 3541022 report: the first-paint sounding, the course line, score assembly, ring focus and filters, opening a sector, the theme change, micro-interactions and the site's scroll steps. Then what is never animated, and the reduced-motion version of each.

What changed across the system:
- The mark is now a course line inside the double neatline. The earlier ringed dot read as a target.
- Icons are 1 px on the half-pixel grid; the plot icon no longer looks like a target.
- Node outlines use a whole number of dashes or dots, so the pattern never ends mid-dash. A hatched node uses a 2.5 px pitch.
- The neatline has 1°, 5°, 10° and 45° ticks.
- Hop badges are 20 px with 12 px numerals; nothing is set smaller than 12 px.
- Leg labels show the importing file:line.
- The score scale orders its segments by contribution and can draw a floor.
- Each sector label carries its changed count in magenta.
- The home hero copy sits in a chart-style title block.

After a second opinion, the motion rules are stricter: a number never counts up, the Plot · List switch does not animate, a one-off Enter selection animates like a click while roving focus never does, and every interaction stays under 300 ms. The one exception is the first-paint sounding (1300 ms, once per load, skippable), which the brief asks for.

## CD1.4: critique and fixes

Same canvas. The critique, both reviews and every change are in [docs/design/CRITIQUE-0.md](../../docs/design/CRITIQUE-0.md). The fixes touched most artboards, so every `cd1.2-*.png` and `cd1.3-*.png` image was exported again from the current canvas. The new artboards are exported as `cd1.4-<artboard>.png`. All images were rendered from the artboard files in headless Chrome (playwright), at each artboard's own size, on 2026-12-04.

| New artboard | What it shows |
|---|---|
| `E10g-State-loading` | The explorer while it reads report.json: an empty sheet and one sentence, no progress bar |
| `E11-Stress-150-1024`, `-night` | A real 150-module report (`large_synthetic(150, 7)`: 157 modules, 149 affected over 5 hops, 58/100 Medium) at 1024 × 700, Day and Night |
| `Q01-Legibility` | The four line styles in colour and greyscale, both themes; computed WCAG contrast for text and marks; the selected plot with colour removed |
| `C03-States-completion` | The six states for tree row, plot node, ring label, sector label, text link and finding row, Day and Night |
| `S04-Not-found-1440` | The site's error page |

What changed across the system:
- The neatline's degree ticks and the 1300 ms first-paint sounding are gone: they were nautical decoration.
- The logo and the empty-state icon are ink-only, and the limits box lost its hatched icon: magenta and hatching mean only "this pull request" and "not analysed".
- The score numeral is 32 px and the score segments use band tints, so the eye goes to the change at the centre, then ring 1, then the score.
- Ring labels paint above the nodes, and bottom sector labels clear the neatline.
- "Show tests" is a checkbox, not a pill switch.
- With tests shown, the basis chips count test links too.

After the second opinion (agree with changes; details in CRITIQUE-0.md):
- Limitations are printed in full at 1024; the side column scrolls.
- Hop badges are outlined, so they never read as changed marks.
- The score method note now matches risk.py: log steps for two factors, linear for four.
- E10a is redrawn from its golden report, and the E07 table fits.
- The C01 banner claims nothing a static page cannot know.
- Course legs are revealed with a clip, so a dashed leg is never drawn solid.
- The Plot icon is no longer the RSS glyph.
- "Related tests" replaces "Test impact".
- Ten notes on the canvas record what is left for C9, C10 and C12.
