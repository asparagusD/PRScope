# ADR-0012 Publishing: two workflows, two composite actions, no pip

Status: accepted, extended by ADR-0017 · Date: 2026-12-03 · Chunk: C1.6

## Context
D12 asks how reports reach the PR and how PRScope is installed in each job. HC5 requires least privilege, SHA pins and no `pull_request_target`. A2, A9, A13, A20 and A22 apply, and THREAT_MODEL §5 drafts the model. This ADR also settles comment identity (the old D7 in PROGRESS).

## Options and tradeoffs
- **(a) Two workflows, two SHA-pinned composite actions.** Analyze on `pull_request` with `contents: read`. Publish on `workflow_run` with `actions: read` and `pull-requests: write`, rendering from validated JSON with our pinned code. Gain: no job holds PR data and a write token; forks get comments. Pay: two files; comments start only once publish is on the default branch.
- **(b) SPEC §7 single workflow.** Pay: no fork comments, and same-repository PRs combine hostile data with a write token.
- **(c) Reusable workflows.** Gain: we fix permissions and steps. Pay: no `action_path`, so our code must be fetched; users can't add setup steps.
- **(d) A GitHub App.** Pay: a server (HC6).

Facts checked (docs.github.com 2026-12-03): the fork token is read-only; `workflow_run` "is able to access secrets and write tokens" and runs from the default branch; "For privilege separation between workflows, `workflow_run` is a better trigger"; issue comments accept "Pull requests" write; artifacts need "Actions" read, and the download redirect "expires after 1 minute"; `permissions: {}` disables all; composite steps may use `uses:`, and `github.action_path` exists; the admin option "Send write tokens to workflows from pull requests" exists.

Not checked: whether `GET /pulls/{n}` needs Contents read; whether `-I` processes venv `.pth` files (checked in C8.5: it does); the Dependabot token in `workflow_run`.

## Decision
(a), as specified in THREAT_MODEL §5, with these changes:
- **Install without pip.** Create a venv with `--without-pip` and write a `.pth` pointing at `$GITHUB_ACTION_PATH/src`. The version comes from `__version__`. Nothing is resolved from PyPI in either job, and a gate fails on `pip install` under `actions/`.
- **Artifacts.** `report.json` is streamed with a hard cap on decompressed bytes. Only stored or deflate entries are accepted, and the zip's declared sizes are ignored.
- **Comment identity.** The body starts with the marker, the author login is `comment_author`, and the author type is `Bot`. The oldest match is updated (A22).
- **Sandbox.** Fork and permission tests run in a **public** sandbox. This changes PROGRESS's old D5 ("sandbox private"): private-repository fork settings differ.
- **Contents permission.** If `GET /pulls` needs Contents read, publish gains `contents: read`; it still never checks out. C8.6 decides from evidence.
- **Simple mode** is documented only for repositories where fork PRs cannot run, or where write tokens are not sent to them.
- **C8.6 plan** adds Dependabot PRs and approval-gated first-time-contributor PRs.
- **Who checks out.** The analyze action does its own checkout, so `persist-credentials: false` is ours.
- **PyPI** is deferred.

## Because
1. Security: privilege separation, nothing installed from the network in the privileged job, hostile zips bounded.
2. Honest results: PR verification (THREAT_MODEL §5.4) prevents posting on the wrong PR.
3. Simplicity: composite actions keep our code at the pinned SHA with no fetch.

## Second opinion
The reviewer agreed with changes, and all of them are adopted. It weighed reusable workflows as the strongest alternative and accepted composite actions because of `action_path`.

## Consequences
- C8.4–C8.6 implement and prove this.
- The sandbox must be public.
- THREAT_MODEL §5 is updated.

## Revisit when
GitHub offers per-job permission enforcement for composite actions, or reusable workflows gain an equivalent of `action_path`.
