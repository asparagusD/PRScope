# ADR-0033 The dogfood runs PRScope's pinned actions, never the pull request's

Status: accepted · Date: 2026-12-04 · Chunk: C8.7 · Supersedes ADR-0017 decision 3's dogfood clause

## Context
From C9 on, every chunk's pull request should carry a PRScope comment that the Closer reads. The C8.7 brief asked for the fork-safe pair built from the local actions: the PR's own `actions/analyze` in the unprivileged job ("no write permission and no secret"), and `actions/publish` from a checkout of the default branch. But the analyze job's artifact becomes the comment. ADR-0017 therefore says a dogfood that runs the PR's analyzer must protect `actions/` and `src/` as well, so nearly every chunk PR would get the "not verified" notice instead of a report. ADR-0032 already says the dogfood publish uses its reviewed shape: one pinned step, no checkout. This repository is public and accepts forks (CLAUDE.md).

## Options and tradeoffs
- **(a) The brief as written.** Pay: PR code runs in analyze; `src/` and `actions/` are protected, so most chunk PRs get only a notice; a checkout appears in the privileged job.
- **(b) Analyze from a base-commit checkout, publish from a default-branch checkout.** Gain: no PR code runs, real reports, and the dogfood always runs main's code. Pay: an exception to workflow_rules rule 4 (no checkout under `workflow_run`), the only structural barrier against checking out the PR head there (THREAT_MODEL §5.2, T16); possibly a third permission (`contents: read`, not checked); a `hashFiles` skip on the C8 PR because main has no `actions/` yet; and version skew between the two halves on re-runs.
- **(c) Both halves pinned to one SHA of this repository**, exactly as in `examples/fork-safe/`. Gain: no PR code runs, no checkout anywhere, no rule change, and it tests what users copy. The pinned commit already exists, so analyze really runs on the C8 PR. Pay: a pin-bump PR (touching `.github/`, so notice only) before new PRScope code reaches the dogfood. Reverse: edit two lines.

Facts. Checked by reading the code: protected paths and the workflow-path check (`github/run.py`); the action installs from `$ACTION_PATH/../../src`. Checked in C8.6: this shape publishes with `actions: read, pull-requests: write` and no checkout. Checked at the C8 close (docs.github.com, events that trigger workflows, `workflow_run`): "This event will only trigger a workflow run if the workflow file exists on the default branch."

## Decision
(c): dogfood.yml and dogfood-publish.yml run `asparagusD/PRScope/actions/{analyze,publish}@<one SHA>`, with the default protected paths (`.github/`) and base branches.

## Because
1. Security: no PR code in either job, and still no checkout in the privileged job (rule 4 untouched).
2. Honest results: a PR that changes `src/` gets a real report, and both halves share one schema.
3. Simplicity: no rule exceptions and no bootstrap skip; it is the configuration users run.

## Second opinion
It disagreed with my first choice, (b), and proposed (c). I adopted all of the following:
- (c) itself;
- one SHA for both halves, enforced by workflow_rules 8;
- the pin must be an ancestor of HEAD (`dev.py workflows`; zizmor runs offline, so its impostor-commit audit does not run);
- the ADR-0017 and THREAT_MODEL T8 wording;
- a Closer step to bump the pin;
- recording the base-branch retarget race.

It also raised the `queue: max` mismatch between ADR-0017 and the example. That is deferred to C8.G, and the dogfood copies the example.

## Consequences
- Residual risk: publish checks the PR's base branch when it runs, not when the report was made. A fork could open against an old branch whose workflow runs PR code, then retarget to main before publish. No such branch exists. A check that the report's base matches the PR's base is a follow-up.
- After a merge that changes `src/`, `actions/` or the report schema, the Closer opens a pin bump.

## Revisit when
Pin bumps lag by more than one chunk, or GitHub lets a `pull_request` run be pinned to the default branch's workflow file.
