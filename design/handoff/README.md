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
