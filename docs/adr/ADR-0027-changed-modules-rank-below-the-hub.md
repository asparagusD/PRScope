# ADR-0027 Other changed modules count below the hub

Status: accepted · Date: 2026-12-04 · Chunk: C7.G

## Context
RISK_MODEL §3.3 ranks the most-imported changed module (the hub) by `below`, the other population modules with a lower fan-in; modules that tie are not below. Gate G5's end-to-end check (TEST_STRATEGY §5) found a counterexample to §7 P3: in `app/{m0,m1,m2}` with m2 importing m0 and the PR changing m0 and m1, the score is 35; adding `m2 → m1` (an importer of a changed module) raises m1's fan-in to tie the hub, m1 leaves `below` (3 → 2 of 3) and the score falls to 30. HC3 (honest impact) and the gate both require P3; the floors, factor list and weights are not in question.

## Options and tradeoffs
- **(a) Other changed modules count in `below` when the hub's fan-in is above 0.** Gain: P3 holds (a rise in another changed module's fan-in keeps it counted; a newly changed module is counted or becomes a higher hub). "Fan-in 0 scores 0" holds. Pay: in a flat repository a wide change ranks higher, which overlaps change breadth; the sentence must say how many are counted only as changed. Reverse: one function and a detail key.
- **(b) Compare the hub with unchanged modules only** (numerator and denominator). Pay: adding a changed module that was below lowers `below/others`, breaking P3's "add a changed module not previously affected". Rejected on the property.
- **(c) Ties count as below for every module.** Gain: monotone, one rule. Pay: in a flat repository the median module reads as "above every other module", an overstatement of exactly the small-repository effect §3.3 already warns about.
- **(d) Keep the rule and document a second P3 exception.** Pay: drops of up to a third of the factor's weight from adding an importer; fails the gate.

Facts: the counterexample and every monotonicity claim were checked by hand and by tests (`tests/unit/analysis/test_risk.py`, `tests/property/test_score.py`, `tests/integration/test_gate_g5.py`). No external facts.

## Decision
When the hub's fan-in is above 0, every other changed population module counts in `below`, and the hub factor's detail records how many count only because they changed (`also_changed`).

## Because
1. Honest results: P3 is the promise that more reach never reads as less; (b) and (d) break it, (c) overstates unchanged ties.
2. Determinism and simplicity: integer counts, one extra pass over the same fan-ins, disclosed in the sentence.
3. Easiest to reverse among the monotone options: no score in RISK_MODEL §9 changes (R0–R8b have one changed module or fan-in 0).

## Second opinion
- Without a guard, ten unimported changed leaves in a 12-module repository would get 12 hub points: adopted, `below` stays 0 at fan-in 0, with its own test (R5 cannot detect it: 15·19 // 299 = 0).
- Disclose the count in the sentence: adopted ("or changed with it (k of them counted as changed)").
- Note the overlap with change breadth in §3.3: adopted.
- Strongest alternative was (c) with "as many or fewer" wording: rejected for overstating ties in small repositories.
- Re-run the goldens: done; only the `also_changed` key (0) was added, no score moved.

## Consequences
- RISK_MODEL §3.3's tie rule is rewritten; report.json's hub detail gains `also_changed` (an added detail key; the schema shape is unchanged, 0.7).
- A wide change touching modules as imported as its hub scores more hub points than before.

## Revisit when
Dogfood or sandbox PRs (G6) show hub points driven mostly by `also_changed` on ordinary wide changes.
