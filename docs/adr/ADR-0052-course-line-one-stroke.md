# ADR-0052 The course line draws as one in-out stroke, legs timed by length

Status: accepted · Date: 2026-12-06 · Chunk: C12.7

## Context
ADR-0048 and MOTION.md row 2 draw the course line leg by leg: each leg on `--ease-in-out` (cubic-bezier(0.77, 0, 0.175, 1)), 90 ms a leg, chained, capped at 500 ms. The review-animations verdict on C12.7 flagged it: chained strong in-out legs stop and start at every hop. The home narrative (ADR-0051) draws the same line the same way. Honest impact (HC3) is not touched: the legs, their order and their styles stay the report's; only the timing inside the fixed total changes.

## Options and tradeoffs
- **A. In-out per leg (status quo).** Gain: nothing to change. Pay: measured, a third of each leg moves under a quarter of its mean speed, about 30 ms of near-stillness per hop at 90 ms legs (21 ms at 62 ms); in the built explorer (150-module sample, a 4-leg course) the pen falls to 2 % of its mean speed at hops and surges to 6.4×. Checked (numeric curve and chrome-devtools frame samples).
- **B. Linear legs of equal time.** Gain: no stall. Pay: a leg's speed is its length over 90 ms, and adjacent legs differ: the median course on the 150 sample has a joint where one leg is 2.2× its neighbour, the worst 10× (checked, chrome-devtools on every module of five samples). The last leg stops dead. Needs a new easing token.
- **C. Ease-out per leg.** Pay: a 44 ms near-still tail per hop, worse than A (checked, numeric).
- **D. One stroke: the step's in-out runs over the whole path, each leg taking its share of the curve by length.** Gain: one speed at every joint, a soft start and a soft landing, the MOTION.md curve kept, the same total time and cap. Pay: about 70 lines in `place()` (a `stroke` step field, an `alongStroke` field for badges and rows) and each leg's easing becomes a sampled CSS `linear()` (WAAPI) or a function (GSAP). Reverse: drop the two fields.

## Decision
D: the path is one `--ease-in-out` stroke over the course line's usual total, each leg drawing its stretch of it by length, its badge and row starting with it.

## Because
1. Polish without cost to honesty or determinism: the timing comes from the drawn geometry, the same for the same report and size.
2. It removes the stall (A) without the speed jumps (B) or a dead stop at the end.
3. It keeps MOTION.md's curve and the 500 ms cap, so no token changes and the review film's sources stay as they are.

## Second opinion
Agreed with changes. Its strongest alternative was linear legs timed by length; adopted in substance: D times legs by length, and the whole-path in-out also answers its point that a linear last leg lands at full speed. Measure the leg ratios first: done (median 2.2, worst 10, so equal times were rejected). Change the narrative in the same commit: adopted. Add a `linear` token: not needed under D. Amend MOTION.md: adopted (row and note below). Keep badges and rows on ease-out: adopted. Its warning that an overall ease-out would starve the first leg: agreed, which is why D keeps in-out.

## Consequences
- A long path's middle legs draw fastest (peak about 4.6× the mean on the 4-leg course), short legs pass quickly, the first and last legs take longer.
- A takeover mid-draw still continues from the frame shown: each leg's start frame is read as before.
- MOTION.md row 2 now reads "one in-out stroke over the path".

## Revisit when
Frames or a reader show the middle of long paths rushing; then try a gentler in-out for the stroke (a token change, which re-films the review demo).
