# ADR-0060 No comment write after the head moves

Status: accepted · Date: 2026-12-07 · Chunk: C13.2 · Extends ADR-0017 decision 8 (concurrency), does not supersede it · Extended by ADR-0063 (`updated_at` binding)

## Context
C13.2's drill "two pushes within seconds": the older run must not overwrite the newer run's comment. The analyze workflow's concurrency (one group per PR, cancel-in-progress) usually cancels the older analyze, and its publish then posts nothing because the PR's head is no longer the run's (THREAT_MODEL §5.4 check 2). A race remains when the older analyze had already finished. Its publish passes `decide()`, then lists the PR's files (up to 30 pages) and its comments before writing. The two publish runs share no concurrency group, since ADR-0017 keys the group by head SHA. If the newer run's analyze and publish both complete inside that gap, the older write lands last. The client also retried a failed write by itself: twice, after up to 60 s for a rate limit, so the gap could reach minutes (second opinion). THREAT_MODEL T17 said "a run for an older head gets nothing posted", which was not true in that race. CLAUDE.md HC3: a comment for an old head shown as current is a false report.

## Options and tradeoffs
- **(a) Read the PR again right before every write attempt, and never write late.** Gain: the window shrinks to one round trip plus the write, and a long wait gives up. Pay: one GET per attempt, and a run that gives up exits 1. Reverse: trivial.
- **(b) Serialize publish per head branch** (`…-<head_repository.id>-<head_branch>`, `queue: max`). Gain: closes the race. Pay: changes the workflows users copy, and the FIFO order of `queue: max` is not checked. Reverse: a workflow edit in every user repository.
- **(c) Compare-and-set on the comment.** Not checked: the issue-comment PATCH documents no conditional (If-Match) update.
- **(d) Accept last-writer-wins.** The head SHA on the comment's first line shows staleness, but nothing repairs it until the next push.

## Decision
(a): `publish-run` re-applies checks 0, 2 and 3 to a fresh `GET /pulls/{n}` before each write attempt and writes nothing when one fails ("superseded"); the write is retried only by the publisher, never by the client, and a retry that would wait more than `max_write_wait_seconds` (10) gives up instead of writing late.

## Because
1. Honest results: an older head's report is not written after a newer head exists, except inside one request's round trip; the newer run's analyze alone takes 8-12 s (BENCHMARKS, sandbox).
2. No change to the workflows users copy, and no unchecked GitHub behaviour relied on.
3. Simplicity: one GET, in one place.

## Second opinion
Agree with changes, all adopted. The client's blind retries of the write after a 60 s rate-limit wait reopened the window: the write is now single-attempt in the client, and the publisher retries it, checking the head before each try, with a 10 s cap. Tests cover a rate limit and a 5xx on the write with the head moving during the wait: no second PATCH is sent. Branch-keyed serialization (b) is recorded as rejected for now (unchecked queue order, a change to every user's workflow) with the revisit below. T17's wording is corrected.

## Consequences
- A publish run that would write late exits 1 with "nothing is written late". The job summary still has the report (A9).
- Residual: a newer run that completes its whole publish inside one request's round trip could still be overwritten. Recorded in THREAT_MODEL T17.

## Revisit when
A stale comment is seen in the sandbox or the dogfood, or GitHub documents a conditional comment update or the order of `queue: max`.
