# ADR-0036 Critique 0: limits at every width, counts that match the drawing, no sonar costume

Status: accepted; the first-paint decision superseded by ADR-0048 · Date: 2026-12-04 · Chunk: CD1.4

## Context
CD1.4 critiqued the Soundings canvas (CD1.2 and CD1.3) and had it reviewed by a second opinion ([CRITIQUE-0.md](../design/CRITIQUE-0.md)). Several findings change what the explorer claims (HC3) or reverse a CD1.3 motion decision.

- **Limitations collapsed at 1024.** At 1024 wide the limitations sat behind a `<details>` summary that printed two of seven.
- **E04 test counts.** With tests shown, the side panel counted a changed test's 2 conditional imports among the related tests.
- **Sounding.** The first-paint sounding was a 1,300 ms outward reveal.
- **Badges.** Hop badges were filled ink discs, and "filled" is the non-colour cue for "changed".

## Options and tradeoffs
- **Limitations at 1024**
  - (A) Print every limitation in the side column, which scrolls.
  - (B) Keep the summary and print two.
  - (C) Move the limitations under the plot.
  - B breaks HC3's "always printed". C has no room at 700 px high. A costs a scroll in the selected state, and nothing is hidden behind a control.
- **Basis counts with tests shown**
  - (A) The chips count every line drawn.
  - (B) The chips count only module edges.
  - B is how the counts came to say "Conditional 0" over 2 dashed lines. A matches the drawing.
- **First paint**
  - (A) Paint the plot complete, with one 200 ms opacity fade.
  - (B) Keep the 1,300 ms sounding.
  - B reads as a sonar ping, which is costume, and as a search still running, which is fake progress (REFERENCES.md).
- **Hop badges**
  - (A) Outlined badges.
  - (B) Filled badges.
  - Under greyscale, B looks the same as a changed mark.

Facts checked:
- PRScope's report for 50edf97..3541022 (`prscope analyze`, run again here): 55 tests, of which 33 import a changed module, 21 import an affected module (all confirmed) and 1 is a heuristic name match. Its 2 conditional edges are `tests/publish/test_run.py` importing `pipeline.py` and `reporting/report_json.py` inside a function.
- `src/prscope/analysis/risk.py`: only `direct_reach` and `change_breadth` use log steps (`bit_length`). The other four factors are linear.

## Decision
- **Limitations:** A. Every limitation is printed at every width, and the side column scrolls when it has to.
- **Chips:** A. The basis chips count every drawn line.
- **First paint:** A. The sounding is retired.
- **Badges:** outlined.
- **Mark grammar outside data:** the mark, the empty-state icon and the limits heading carry no magenta and no hatching.
- **Ticks:** the neatline has no degree ticks.
- **Tests control:** "Show tests" is a checkbox.

## Because
1. **Honest results (HC3).** No limitation is hidden behind a control. No count disagrees with the lines it describes. No motion suggests work still in progress. No filled mark suggests a change that is not there.
2. **Simplicity.** One meaning per pattern and per fill. The neatline is a drafting border, not a compass.
3. **Identity.** The plotting sheet stays without the sonar and nautical costume the brief forbids.

## Second opinion
Verdict: agree with changes. Adopted:
- the limitations at 1024;
- the E04 counts, reconciled against the real report;
- the "newer commits" banner rewritten to what a static page can know;
- the E06 method note made true per factor;
- outlined badges;
- E10a redrawn from its golden;
- the E07 overflow, the E10c caption and E02-1024's missing labels;
- E09's sector bounds moved outside the rings;
- the course line revealed with a clip, not `stroke-dashoffset`;
- the Plot icon (it was the RSS glyph);
- "Related tests" as the panel title;
- C03's node hover no longer uses the Selected ring.

Partly adopted: the reviewer called the E04 panel a basis upgrade. The report shows all 54 import-related tests are confirmed. The error was mixing a changed test's conditional imports into the related-test totals, and that is what was fixed.

Not adopted here, recorded on the canvas and in CRITIQUE-0.md: label placement against legs and the north gutter (C10), phone touch targets (C10), the site snippet's Copy button (C12), level-mark cells (C9), and raw codes in the limitation lines (C8 copy).

## Consequences
- C9 builds the score panel, chips, badges and first paint as above. C10 builds the side column as a scroll region that holds the limits.
- `design/handoff/cd1.2-tokens.json` no longer has neatline ticks or a sounding.
- D02 keeps the retired storyboard frames as a record, under a notice.

## Revisit when
Users miss the first-paint motion, or the side column's scroll at 1024 hides the limits in practice (C10 keyboard and screen-reader checks).
