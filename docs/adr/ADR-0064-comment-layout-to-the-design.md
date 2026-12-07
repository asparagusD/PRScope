# ADR-0064 The comment takes the design's layout where it keeps every claim at least as weak

Status: accepted, decision 6 superseded by ADR-0065 · Date: 2026-12-08 · Chunk: C13.5 · Amends ADR-0011 (graph scope) and ADR-0017 (footer ids); recorded as A36

## Context
design/HANDOFF_SUMMARY.md §7 lists seven changes to `reporting/markdown.py` (M01 against the renderer's output for 50edf97..3541022). Some change copy that SPEC §5 F6 or RISK_MODEL §1 fix verbatim, so this is a decision about what the comment claims (HC3, honest-impact 5 and 7). The job summary is the same renderer (`summary.render`), so every change reaches it too. Checked on 50edf97..3541022: 55 test relations over 54 distinct test files (`tests/unit/analysis/test_context.py` imports an affected module and name-matches `github/context.py`); `stats.related_tests` and the explorer (`view.ts`) both count 54. Checked (docs.github.com, "Autolinked references and URLs"): a commit SHA in a comment is converted into a link to the commit in that repository. Not checked: that a job summary autolinks it, and that Mermaid renders inside `<details open>` (the sandbox comment is the check).

## Options and tradeoffs
- **(a) Take all seven as drawn.** Gain: the comment matches M01. Pay: the shorter disclaimer ("not necessarily broken") is a stronger claim than SPEC's; "55" counts one test file twice; the design's score sentence ("how far this change reaches through imports") leaves out test gap, breadth and structural flags, and would sit above the accurate statement; footer links would be built from the artifact's `repository`, which the schema does not check for dot segments. Reverse: copy only.
- **(b) Take the layout, keep every claim at least as weak.** Gain: the design's reading order, the reach sentence, the "Related tests" heading, a factor table without the Reason column, a small labelled graph and linked commits; nothing claims more. Pay: the comment differs from M01 in four places, recorded here. Reverse: copy only.
- **(c) Change nothing.** Gain: no churn before the release. Pay: the design's layout is never made, and the comment's graph keeps "dotted arrows are conditional imports", which breaks the mark grammar (dotted is heuristic).

## Decision
Option (b):
1. The verdict's level is in sentence case. A reach sentence follows it: "N modules depend on a changed file directly and M more through them; K test files are related: I import a changed or affected module and J only match by file name". It says "at least" when the score is a lower bound or files were not analysed. Zero counts get their own words.
2. The SPEC disclaimer stays verbatim, and so does the count of 54 distinct test files.
3. "Test impact" becomes "Related tests".
4. The factor table drops its Reason column. The reasons move to a collapsed "Why each factor scored" list under the table. RISK_MODEL §1's statement stays visible, and the design's sentence is not used.
5. The graph is the nearest dependents: only edges into a changed, deleted or renamed-away file. Each arrow is labelled with its basis. It sits in `<details open>`. A cut or over-cap graph is replaced by a line saying why.
6. The footer prints the full base and head ids bare, for GitHub to link. No URL is built. The explorer line keeps ADR-0047's wording.

## Because
1. Honest results: every adopted change states the same facts or weaker ones; the reasons stay one click away and the definition stays in view.
2. Security: no link is built from a report field; GitHub links the ids in the comment's own repository (also right on GHES).
3. Determinism: edges are sorted by node index, and the cut rule is fixed.

## Second opinion
Agree with changes, all adopted. These were its points:
- Reasons must not leave the job summary, which is the same renderer, and the design's sentence misdescribes the score. Adopted: the reasons are collapsed, the statement is visible and the sentence is dropped.
- The verdict needs "at least" for lower bounds, "depend on" (package-init dependents), "test files" and words for zero counts. Adopted.
- The graph needs a rule over the cap or when cut, deleted targets marked, and no "dotted" caption. Adopted. Renamed-away targets were added after reviewing the renamed-module golden.
- No URL should be built from `report.repository`, and "Open the explorer" overstates a download. Adopted: bare ids, ADR-0047's line kept.
- HANDOFF §9's "55, the same as the explorer" is wrong. Corrected there.

## Consequences
- A36 records the heading, the sentence case, the reach sentence and the graph scope against SPEC §5 F6.
- The goldens change. The site demo shows them, because it reads the goldens at build time.
- Bare 40-character ids make the footer longer when it is read outside GitHub.

## Revisit when
- A job summary or GitHub Enterprise Server shows the bare ids unlinked.
- GitHub stops rendering Mermaid inside `<details>`.
