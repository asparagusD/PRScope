# ADR-0017 Publish integrity: trusted workflow only, no stale comments

Status: accepted · Date: 2026-12-03 · Chunk: C1.G · Extends ADR-0012 · Decision 3's dogfood clause superseded by ADR-0033 · Decision 3's default clause superseded by ADR-0062 · Decision 8's `queue: max` superseded by ADR-0063

## Context
The G0 review attacked the publishing model, and the attack worked. A fork PR can edit `prscope-analyze.yml`, or add a workflow with the same `name:`. Its run uses the PR's own workflow file, can rewrite `report.json` within every cap, and passes all four PR checks, so the bot posts a forged LOW. Re-running repeats the forgery. The review also found that a killed run leaves no artifact, so a stale comment survives (W3; A21, SPEC §5 F1), that the artifact attempt was unspecified, and that the concurrency keys were unsafe. A second review of this ADR found more: a SHA-only concurrency group lets another fork cancel a victim's pending publish; without an artifact there is no trusted PR number; local actions outside `.github/` were unprotected; and old base branches run older workflows.

## Options and tradeoffs
- **(a) Accept the residual.** Pay: trust in the bot's comment (A2) can be forged by the person being judged.
- **(b) Simple mode as the default.** Pay: no fork comments, and hostile data shares a job with a write token.
- **(c) Verify the workflow and its inputs.** Pay: PRs that edit protected paths get a notice instead of a report.

Facts checked by the reviewers (docs.github.com): the workflow-run object has `path` and `run_attempt`; PR files are capped at 3,000; `GET /pulls` filters by `head` (`user:ref-name`); concurrency groups are case-insensitive, and a new pending run "is canceled and replaced"; `queue: max` holds up to 100 pending runs. Not checked: the exact `path` format (C8.6 records the real values); the permission for `/pulls/{n}/files`.

## Decision
(c), all of:
1. **Workflow path.** `workflow_run.path` must equal the analyze path given as an input of the publish workflow on the default branch.
2. **Base branch.** The PR's `base.ref` must be in `base_branches`, also an input, defaulting to the default branch.
3. **Protected paths.** `GET /pulls/{n}/files` is paginated. A change under `protected_paths` (an input, default `.github/`; PRScope's own dogfood adds `actions/` and `src/`), or a list at the 3,000-file cap, gives the trusted notice: "This PR changes files PRScope runs with; none of this run's output, including its job summary, is verified for head `<sha7>`." Nothing from the artifact is rendered.
4. **No artifact.** With no valid artifact, the PR is found with `GET /pulls?head=<owner>:<branch>&state=open` and checks 2 and 3 on each result. Exactly one match gets "No analysis is available for head `<sha7>` (run `<id>`, conclusion `<x>`)". Anything else gets nothing.
5. **First line.** Every comment's first visible line names its head SHA.
6. **Notice fields.** Every field in a notice is validated: hex SHA, integer run id, and a conclusion from an enum.
7. **Attempts.** The artifact is `prscope-report-<run_attempt>`. Only the triggering attempt's artifact is used, and more than one match is invalid.
8. **Concurrency.** The group is `prscope-publish-<head_repository.id>-<head_sha>`, a numeric id that is not case-folded, with `queue: max`. An empty `head_repository` means nothing is posted.

## Because
1. Security and trust: the bot renders only output from the verified workflow and protected code, on configured base branches.
2. Honest results: no comment outlives its head, and other forks cannot suppress a publish.
3. Simplicity: two REST calls; every notice is built from trusted fields.

## Second opinion
Both reviews agreed with changes. Every change is adopted: the path, files and notice changes from G0; and from the second review, the ID-keyed queue, the PR lookup by head, configurable protected paths, the notice wording, the base-branch check and recording the `path` format.

## Consequences
- THREAT_MODEL §4, §5 and §7, ARCHITECTURE §6 and the TEST_STRATEGY sandbox cases (forged workflow, local-action edit, timeout, cancel, re-run, same-SHA PR from another fork, old base branch) are updated.
- C8.4 and C8.5 implement this.

## Revisit when
GitHub lets a repository pin the workflow file that a `pull_request` run may use.
