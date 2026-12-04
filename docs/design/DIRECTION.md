# Design direction (CD1.1)

Status: chosen 2026-12-04 · Decision: [ADR-0034](../adr/ADR-0034-design-direction-plotting-sheet.md) · Canvas: [Soundings directions](https://claude.ai/artifact/XKRRLaKaeCj4JC5ZezKd6z) · Images: [design/handoff/](../../design/handoff/)

**Chosen: A, "Plotting sheet".** Its List view is C's section, its Night theme takes B's tones on A's geometry, and the C10.2 hub fixture must pass before the layout is locked.

## What was drawn

Each direction has two artboards at 1440 × 900: the explorer, with a 2-hop module selected and its course line drawn, and the site's first screen. All numbers come from real `prscope analyze` runs:
- **PRScope's own pull request #8** (merge-base `7ea8fef`, head `5b21f80`): 83 plotted modules, of which 57 are changed, 24 at one hop and 2 at two hops. The score is 84/100 High. The selected module is `analysis/findings.py`, which imports `analysis/graph.py` at line 32; that imports the changed `model/policy.py` at line 38.
- **`large_synthetic(150, 7)`**: 149 affected modules at 1 to 5 hops, for the legibility stress plots.
- **The `chain`, `fan-in` and `deleted-module` fixtures** (38, 33 and 37/100) were run to check wording. They are not drawn, because one explorer shows one report.

The artboards were generated from report.json by a scratch script that is not committed, then published to the canvas and rendered in headless Chrome for the images.

| | A Plotting sheet | B Night watch | C Section (wildcard) |
|---|---|---|---|
| Ground and ink | #F7F6F1 / #1C1E21 (15.4:1) | #1A1816 / #D6CFC4 (11.5:1) | #FBFBFA / #16181B (17.2:1) |
| Magenta | #A8146E: 6.49:1 on ground, 5.57:1 on the ring-1 tint | #E47AB9: 6.56:1, 5.45:1 | #B3176F: 6.20:1, 5.27:1 |
| Type (UI + data) | P1: IBM Plex Sans Condensed + IBM Plex Mono | P2: Barlow Semi Condensed + Red Hat Mono | P3: Archivo (87.5% and 125% width) + JetBrains Mono |
| Latin woff2, 6 styles, before subsetting | 105.0 KiB | 95.3 KiB | 155.9 KiB |
| Marks | circle for source, square for test, filled magenta for changed | circle, triangle, filled magenta | square, circle, filled magenta |
| Unmistakable for | the square double neatline with degree ticks, depth-tinted range bands, hop numerals as soundings | a graduated circular bezel | hops as columns and packages as bands, like a cross-section |

All four candidate monospaces have a true italic; IBM Plex Mono, JetBrains Mono and Source Code Pro dot their zero, and Red Hat Mono slashes it (seen at 64 px, `design/references/cd11-mono-glyphs.png`, git-ignored). Under a deuteranopia simulation (Machado 2009), A's magenta becomes #5F626B at 2.74:1 against ink and B's becomes #9EA4B6 at 1.61:1. So magenta is never alone: changed marks are also filled, sit at the centre and carry the word "changed".

## Scores (1–5)

Author and reviewer scored separately. The author's first marks were higher for A (20) and C (20). After checking the reviewer's evidence in the images, the author takes the reviewer's marks below.

| Criterion | A | B | C | Evidence |
|---|---|---|---|---|
| Distinctiveness | 4 | 2 | 2 | A has no lookalike. B reads as a radar or sonar scope. C reads as a kanban board or Graphviz columns. |
| Legibility with 150 nodes | 2 | 2 | 4 | In the stress plots A and B clip "pkg5/mod145.py", ring labels collide, and most of the 66-node ring 3 is unlabelled. C names all 150 modules. |
| Mark grammar | 3 | 2 | 3 | Rings are neutral hairlines and magenta marks only the changed set. Weaknesses: no hatched "not analysed" place in any of them; C's course line has numbers but no file:line on the plot. |
| Accessibility | 3 | 2 | 4 | Contrast passes, but 8–10 px grey sector labels and numerals miss the 12 px data size. B moves limitations into a footer. C's reading order is the table order. |
| One self-contained file | 4 | 4 | 4 | All are plain SVG with integer coordinates. A and B need label collision logic; C needs measured text and loads the largest fonts. |
| **Total** | **16** | **12** | **17** | |

## The choice and why

C scores one point more on the raw sum. A is chosen anyway, in the decision-record skill's order of priorities:
1. **Honest results.** A's straight chords never merge two edges. C's shared vertical trunks can hide a dotted edge under a solid one, which would upgrade a basis (HC3). A also keeps limitations as a printed box.
2. **Simplicity and an accepted decision.** A is ADR-0014 as accepted, and C is its recorded fallback. Choosing C would need a superseding ADR before any evidence from the hub fixture exists.
3. **Identity.** The brief's one idea is the plotting sheet with the change at the centre. A is the only direction nobody could name a lookalike for.
4. **Legibility, C's strength, is borrowed rather than lost** (below). The hub gate keeps the choice honest.

B is rejected as a direction. It is A's geometry on a dark ground, and the bezel tips it into the radar look the brief forbids.

## What A borrows

From C:
- **The section becomes the List view.** Hops are columns, packages are bands, every module is named, and DOM order is reading order. It replaces a bare table, and the table twin required by principle 9 comes free.
- **Name the changed set.** Each sector gets a count of changed modules, and changed tests fold per package with their count, instead of an anonymous ring of 57 dots.
- **Zero stays visible.** An empty ring is labelled ("3 hops 0"), and a hatched "Not analysed" place appears even when it is empty.

From B:
- **The Night theme**: warm black #1A1816, ink #D6CFC4, magenta #E47AB9, and 1.5 px outlines on the dark ground. It keeps A's square neatline, and limitations stay a box.
- **More room for the plot.** B gave it about 720 px against A's 640. The key moves into the side column, freeing the space under the plot.

## Lettering and principle 5

The brief requires upright type for source modules and slanted type for tests. The reviewer read this as a breach of principle 5, "no slant carries meaning". It is kept, because the brief is the user's own rule and slant here is redundant: a test also has its own mark shape (a square) and the word "test" in the inspector and the list. Slant never encodes certainty. Principle 5 in REFERENCES.md is narrowed to say exactly that.

## Defects carried to CD1.2

The reviewer's list, checked against the images:
- **Blocker, fixed in CD1.1:** the site snippet pinned a 12-character short SHA, which GitHub refuses in `uses:` and which breaks HC5. It now shows the full 40-character SHA.
- **Major:** label collisions on A, B and the site plots ("prscope/__main__.py" with "findings.py:32", the sector label "prscope/git" with "git/changes.py"), and labels clipped at the plot's edge.
- **Major:** sector labels, ring labels and hop numerals at 8–10 px in grey. The system must set them at 12 px or move them into the margin.
- **Major:** C's course line shows step numbers instead of file:line. In A's List view each leg is labelled.
- **Minor:**
  - A's registration marks overlap the plot caption.
  - The 1-hop modules crowd one quadrant: sector spans should weight rings 1+ over the changed set.
  - Pale blue tints sit next to magenta; check them under colour-blind simulation in CD1.2.
- **Not a defect:** the cyan and amber label hues in the stress-B image are antialiasing in the screenshot. The generated SVG gives every label the same neutral fill (#BDB6AB), checked in the source.

## Not verified

- The hub case (900 modules at one hop) was not drawn. ADR-0014's C10.2 fixture is the gate.
- Font sizes in the images were not measured with a ruler; the review estimated them from pixels.
- These are fixed 1440 × 900 artboards, not pages: themes, widths from 360 to 1440, keyboard paths and the Impeccable detector belong to CD1.2 onwards, when there is a system to check.
