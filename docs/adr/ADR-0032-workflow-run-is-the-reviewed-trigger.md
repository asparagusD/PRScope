# ADR-0032 workflow_run is the reviewed trigger: one scoped zizmor ignore

Status: accepted · Date: 2026-12-04 · Chunk: C8.5 · Narrows actions-security 9

## Context
zizmor 1.32.0 reports `dangerous-triggers` (high) on the `workflow_run:` trigger of the fork-safe publish workflow. Its docs say the audit "Detects fundamentally dangerous GitHub Actions workflow triggers", give the remedy "Replace `workflow_run` triggers with `workflow_call`", and say that keeping the trigger "requires case-by-case consideration". actions-security 9 says findings are fixed, never silenced. ADR-0012 and ADR-0017 chose `workflow_run` deliberately, after GitHub's own advice: "For privilege separation between workflows, `workflow_run` is a better trigger" (THREAT_MODEL §5.3). CLAUDE.md lists the two-workflow publisher among the things never cut. Running the publish example's file by path also showed that zizmor, given a directory, had not audited examples/ at all.

## Options and tradeoffs
- **(a) One inline ignore** on that trigger, allowed only in its reviewed shape and enforced by a test. Gain: keeps ADR-0012; the finding is still counted ("1 ignored"). Pay: a user who copies the file and adds steps keeps the ignore without the review.
- **(b) `workflow_call`.** A reusable workflow called from `pull_request` runs with the caller's token, which is read-only for forks, so forks lose their comment, the property ADR-0012 exists for.
- **(c) Stop auditing examples/.** This silences more than the one finding.
- **(d) Accept exactly one expected finding by parsing zizmor's JSON.** Gain: nothing is suppressed in the file. Pay: depends on zizmor's output format, and it is a loosened check in all but name.

## Decision
(a). `# zizmor: ignore[dangerous-triggers] <this ADR's URL>` is allowed only on the `workflow_run:` line of a workflow with these properties, all checked by `tools/workflow_rules.py`:
- one job, gated on `workflow_run.event == 'pull_request'` and `types: [completed]`;
- one step: `asparagusD/PRScope/actions/publish@<40-hex>`;
- job permissions exactly `actions: read` and `pull-requests: write`, top-level `permissions: {}`;
- no `run:` and no other `uses:`;
- no `${{` outside the concurrency group;
- no `GITHUB_ENV` or `GITHUB_PATH`, in the workflow or in actions/publish.

Every other zizmor directive is a finding. There is no zizmor configuration file and no severity flag. `dev.py workflows` passes every file by path and fails unless zizmor audited all of them.

## Because
1. Security: the trigger keeps fork comments without `pull_request_target`, and its one risk (a hostile artifact) is what `prscope publish-run` verifies (THREAT_MODEL §5.4, ADR-0017).
2. Honesty: the ignore names its review by URL, and zizmor still counts it.
3. Simplicity: one rule, tested.

## Second opinion
It agreed with changes, all adopted:
- the full URL in the reason;
- the action pinned to this repository, not any `actions/publish`;
- exactly one job, with its `if:` and `types:`;
- no `${{` in `with:`;
- no GITHUB_ENV or GITHUB_PATH in the action itself;
- no config file or severity flags;
- zizmor's audited count checked;
- point 9 reworded rather than given a pointer.

Its alternative was (d).

## Consequences
- actions-security 9 now names this one exception. The C8.7 dogfood publish workflow uses the same shape.

## Revisit when
GitHub offers a privilege-separated trigger that zizmor accepts, or zizmor gains a way to audit `workflow_run` consumers for artifact validation.
