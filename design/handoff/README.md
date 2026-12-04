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
