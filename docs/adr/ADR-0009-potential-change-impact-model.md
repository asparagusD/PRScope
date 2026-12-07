# ADR-0009 Potential change impact model

Status: accepted; package-init counting, the init flag and the analysis-truncated floor amended by ADR-0016 · Date: 2026-12-03 · Chunk: C1.6

## Context
D9 asks how the 0–100 score is computed. SPEC §5 F5 asks for determinism, explainability and configurability, and states the weights are uncalibrated. RISK_MODEL.md (A31) proposes six saturating integer factors.

## Options and tradeoffs
- **(a) RISK_MODEL.md.** Gain: discriminates structural reach; integer-exact. Pay: a more complex explanation than per-unit points.
- **(b) SPEC §5 F5 unchanged.** Gain: simplest to explain; anchor 43. Pay: saturates almost at once (4 direct dependents reach the cap), so any non-trivial change scores high, and `lines_changed` rewards splitting PRs.
- **(c) A single affected count.** Pay: loses the factor table SPEC §5 F5 requires.

Facts:
- **Not checked by us:** cross-platform exactness of `math.log2`. The reviewer found the Python docs call the math module "thin wrappers around the platform C math library" with no accuracy guarantee for `log2`, so `int.bit_length` steps are kept.
- **Re-computed independently by the reviewer:** R0, R2, R4 and the DATA_MODEL example.

## Decision
(a), with these changes. R0–R6 are unchanged.
- **Package-init edges** never count in direct reach, transitive reach or fan-in (A5, ADR-0005). A root `__init__` version bump scores LOW: example R7 gives 11.
- **Type-checking edges.** Dependents reachable only through `type-checking` edges are not scored; their number appears in the factor detail (ADR-0006).
- **Population from the merge-base.** `N` and the hub population are the source nodes that exist at the merge-base, plus ghosts. Files added by the PR cannot dilute reach, which repairs P3.
- **Lower bound.** When any limit drops or skips nodes (`too-many-files`, `limit-hit`, the parse budget), the score is a **lower bound**. The report says "analysis truncated; the score is a lower bound", and the `analysis-truncated` floor lifts it to at least medium.
- **Display fields.** Each factor also shows its `saturation`, the raw value at full points. Every report states that the weights are uncalibrated.

## Because
1. Honest results: no high score for a version string, no dilution by added files, and no confident LOW when the analysis was cut.
2. Determinism: integer arithmetic only.
3. Simplicity: six named factors, every point attributable (P5).

## Second opinion
The reviewer agreed with changes, and all of them are adopted, including fixing the A15 text (43 → 33) and adding the `saturation` field so honest-impact 7's "cap" is shown.

## Consequences
- RISK_MODEL §2, §4 and §9 are updated.
- DATA_MODEL `RiskFactor` gains `saturation`, and `Floor` ids add `analysis-truncated`.
- C7.3 and C7.4 implement this; golden tests R0–R7; property tests P1–P7, including the dilution counterexample.

## Revisit when
Dogfood and sandbox reports show a level judged wrong by reviewers in more than one in five PRs, or calibration data becomes available.
