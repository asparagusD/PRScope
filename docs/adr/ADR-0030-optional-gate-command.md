# ADR-0030 An optional, separate gate command; exit codes 3 and 4

Status: accepted · Date: 2026-12-04 · Chunk: C8.3 · Narrows A23, extends A17

## Context
The C8.3 brief asks for `prscope analyze --fail-on high|medium|never` (default `never`), exiting 4 when the level reaches the threshold, "documented as a policy choice, not a verdict". A23 says the exit code never depends on the score and that no threshold is built, and A17 says exit codes stay 0, 1 and 2. SPEC §12 rules out merge blocking. RISK_MODEL §1 says the score is "not advice to merge or not to merge" and its weights are uncalibrated. THREAT_MODEL §5.4 check 1 lets publish trust a run only when its conclusion is `success`, or `failure` with an incomplete report (A21).

## Options and tradeoffs
- **(a) `--fail-on` on analyze, as asked.** Gain: one step. Pay: a flagged run ends as `failure`, which `workflow_run` reports for the whole run. The publisher cannot tell exit 4 from a crash after the report was written, and it cannot read the threshold, which lives in PR-controlled YAML. Check 1 would have to trust the artifact's own `status`, which the PR author can write (B2). A security check would be weakened for a product feature.
- **(b) Not built** (A23 as written). Pay: the owner's request is refused.
- **(c) A separate `prscope gate --from report.json --fail-on …`** that validates the report and exits 4 at the threshold, run in the owner's own workflow. Gain: analyze's exit codes, check 1 and A21 are unchanged. Pay: one more command and workflow, which either analyses again or downloads the artifact.

Facts checked in this repository: A17, A23, SPEC §12, RISK_MODEL §1, THREAT_MODEL §5.4.

## Decision
(c): `prscope gate`, default `never`. Exit 4 comes only from `gate`; exit 3 means an invalid report (`render`, `validate`, `gate`). `analyze` keeps 0, 1 and 2, and A23 is narrowed to "analyze's exit code never depends on the score".

## Because
1. Security: no publish check is weakened.
2. Honest results: the shipped workflows never fail on the score. Documentation states that it is the owner's policy, that the weights are uncalibrated, that a low score does not mean nothing is affected, and that a PR author can remove the step from their own copy of the workflow.
3. Simplicity: one more subcommand, no change to publish.

## Second opinion
It disagreed with (a), for three reasons: the check-1 weakening, a red check reading as a verdict, and the PR author being able to bypass it. It proposed (c), and I adopted that. This departs from the brief's flag placement, not from what the brief asks for: an opt-in exit 4 that defaults to `never`, applied after every output exists.

## Consequences
- A17 and A23 are updated.
- C8.5 adds an example gate workflow, which the shipped template does not use. C13.5's README carries the limitations above.

## Revisit when
GitHub lets a `workflow_run` consumer read a step's exit code, or owners ask for the gate inside the analyze job.
