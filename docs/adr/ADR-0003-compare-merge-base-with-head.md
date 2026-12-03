# ADR-0003 Compare the merge-base with the head, with explicit rename settings

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D3 asks which two commits define "the change". SPEC §5 F1 uses the three-dot diff, which A1 makes explicit. Results must be deterministic (HC4) and honest about blind spots (HC3).

## Options and tradeoffs
- **(a) merge-base(base, head)…head with `-M50%`.** Gain: matches what GitHub shows. Pay: importers added to the base branch after the branch point are invisible.
- **(b) base.sha..head (two-dot).** Pay: shows other people's changes as this PR's. Checked (GitHub docs, "About comparing branches"): PRs "show a three-dot diff", and a two-dot diff "changes when the base branch is updated".
- **(c) The REST "list PR files" endpoint.** Pay: the analyze job would need the network (HC7), and the endpoint is capped.
- **(d) A test-merge snapshot (`refs/pull/N/merge`) for dependents.** Gain: sees importers on the current base. Pay: the ref may be missing or stale, it adds a third parse, and the result moves with the base.

Facts (checked, git-diff 2.56):
- "`git diff --merge-base A B` is equivalent to `git diff $(git merge-base A B) B`";
- `-M<n>` is a similarity threshold;
- `-l` limits exhaustive rename detection, and `diff.renameLimit` "default value is currently 1000".

Not checked: which base `A...B` uses when there are several.

## Decision
(a), made explicit and config-proof:
- The merge-base is computed with `git merge-base --all`. With more than one result, pick the lexicographically smallest oid and record `multiple-merge-bases`.
- Diffs pass `-M50%` and `-l<rename_limit>` from policy (default 1000), with user and system git config neutralised (ADR-0002). A rename-limit warning becomes the `rename-limit-hit` diagnostic.
- Limitations always say that importers added to the base branch after the merge-base are not seen. When the head is N > 0 commits behind `base.sha`, the report adds "N commits behind the base branch".
- Rename pairs are worded as "git paired these files by similarity".

## Because
1. Honest results: (a) is what reviewers see, and its blind spot is printed.
2. Determinism: no dependence on user config or a moving merge ref.
3. Simplicity: two snapshots, not three.

## Second opinion
The reviewer agreed with changes. Adopted: explicit `-l`, neutralised config, `--all` with a diagnostic, the behind-base limitation, and the rename wording. Deferred: (d) is recorded as a future option (revisit below).

## Consequences
- C3.3 implements and tests these, including a 1,200-file rename fixture and a criss-cross merge fixture.
- New policy value `rename_limit`.
- New diagnostics: `multiple-merge-bases`, `rename-limit-hit`.

## Revisit when
Users report missed dependents on long-lived branches, which would make the test-merge snapshot (d) worth its cost.
