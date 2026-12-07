# ADR-0063 The publish queue stays the default; the pull request read before the write must not have changed

Status: accepted · Date: 2026-12-07 · Chunk: C13.3 · Supersedes ADR-0017 decision 8's `queue: max`; extends ADR-0060

## Context
Two findings from the C13.3 review. (1) ADR-0017 decision 8 and THREAT_MODEL §5.1 say the publish group `prscope-publish-<head_repository.id>-<head_sha>` uses `queue: max`; the dogfood and the examples ship the group without `queue`, so the default `single` applies (open since C8.G). Under `single` a newer pending run in a group cancels an older pending one. The author of a pull request can use that: a second pull request from the same fork at the same commit (another branch, or the same branch to another base, re-opened at will) queues publish runs in the same group and can cancel the reviewed pull request's pending publish, so its older head's comment stays on show (second opinion; HC3). (2) `decide()` reads `GET /pulls/{n}` (head A), then `GET /pulls/{n}/files`, which reflects whatever head is current, and `still_head` re-checks only the head SHA. A head moved A → B → A during the files read passes every check, so a forged artifact from A, which edited the analyze workflow, is rendered: an ABA race on the T8 gate.

Checked (docs.github.com workflow syntax, 2026-12-07): `queue` exists (`single` default, at most one pending; `max`, up to 100), group names are case-insensitive, and "ordering is not guaranteed". Checked: actionlint 1.7.12, the newest release, rejects `queue` ("unexpected key \"queue\" for \"concurrency\" section"), and actions-security 9 forbids silencing it. Checked (REST compare page): a comparison lists at most 300 files; no permission is named. Checked in the sandbox (PR 15, 2026-12-07): a push moved `updated_at` from 10:45:49Z to 17:33:46Z, a force-push back to the old head to 17:33:57Z, and an issue comment to 17:34:03Z.

## Options and tradeoffs
- **Queue (a) `queue: max`.** Pay: fails actionlint; order not guaranteed. Rejected.
- **Queue (b) one group per analyze run.** Gain: nothing is cancelled. Pay: one pull request's runs at one commit lose their order (a cancelled run's "no analysis" notice can land after the report) and first comments can duplicate; each needs another guard.
- **Queue (c) add the head branch to the key.** Pay: the same suppression still works through a second base branch; group names fold case and the length limit for a group is not documented (not checked), so a long branch name might stop the run. Rejected.
- **Queue (d) keep the shipped key and the default queue**, correct the documents, record the residual. Reverse: a workflow edit.
- **ABA (e) compare `{base}...{head}` by SHA.** Closes it, but probably needs `contents: read` (not checked) and caps at 300 files. Deferred to an issue.
- **ABA (f) bind to `updated_at`.** `decide()` keeps the pull request's `updated_at`; the pre-write read requires the same head, and if `updated_at` moved, the files are read again (protected means no write) and a third read must show the same head and the same `updated_at`. No new permission.

## Decision
(d) and (f).

## Because
1. Security: the T8 gate is bound to one state of the pull request, with no new permission and no lint exception.
2. Honest results: the residual of (d) can only keep an older head's comment on show, and that comment names its head on its first line; no option without an unverified behaviour removes it.
3. Simplicity: no change to the workflows users copy.

## Second opinion
Disagreed with `single` as first argued (the newest pending run is not always the same pull request's newest attempt): adopted, the residual is now stated as author-triggerable. Agreed with changes to per-run groups, then to the branch key, naming their costs (lost same-commit order, duplicate first comments; suppression via a second base, case folding, an undocumented length limit); those costs decided (d). D3: agreed with (f) with one re-verify instead of a skip (adopted); `updated_at` has one-second resolution, which matters only if the decided value was set in the same second as an A → B → A, implausible beside a minute-long analyze run; the compare-API fix becomes an issue; the residual must say plainly that a won race posts a forged score and a footer telling reviewers to open the attacker's `explorer.html` (adopted in THREAT_MODEL T8 and T13). The explorer-footer cut was rejected; the reviewer accepted that on the wording condition.

## Consequences
- ADR-0017 decision 8's `queue: max` and THREAT_MODEL §5.1's copy are corrected; the workflows do not change.
- A pull request whose `updated_at` moves twice during the write gets nothing from that run; the job exits 0 with "superseded", as in ADR-0060.
- Residuals: the author-triggered suppression above; the write follows the last read by one round trip (ADR-0060).

## Revisit when
actionlint accepts `queue`; GitHub stops moving `updated_at` on a push; GitHub documents the compare API's permission; or a stale comment is seen.
