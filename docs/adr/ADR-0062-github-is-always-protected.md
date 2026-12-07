# ADR-0062 `.github/` is always protected; protected-paths only adds

Status: accepted · Date: 2026-12-07 · Chunk: C13.3 · Supersedes the default clause of ADR-0017 decision 3

## Context
ADR-0017 decision 3 made `protected_paths` an input of the publish action, "default `.github/`", and the CLI used the input in place of that default (`cli.py`: `args.protected_path or (".github/",)`). The protected-path check is the only gate between a fork that edits its analyze workflow (and so forges its artifact) and a rendered report from that artifact (THREAT_MODEL T8). The C13.3 second opinion showed that following ADR-0017's own sentence, "PRScope's own dogfood adds `actions/` and `src/`", by writing `protected-paths: "actions/ src/"` removes `.github/` silently and reopens T8. Checked: the dogfood and the examples set no `protected-paths`, so they get `.github/` today; every analyze run recorded so far reports a `path` under `.github/workflows/` (TEST_REPORT "C8.6 sandbox evidence"), where GitHub reads workflow files.

## Options and tradeoffs
- **(A) Replace, as today.** Gain: one rule, full control. Pay: a one-line slip removes the gate, with no error. Reverse: trivial.
- **(B) `.github/` always, the input adds prefixes.** Gain: the gate cannot be configured away; nothing changes for anyone who set nothing. Pay: no way to stop protecting `.github/` (no legitimate reason found), and pull requests that bump action pins always get the notice (correct: their analyze run used a changed workflow). Reverse: a one-line change, but weakening a default later is a security regression.
- **(C) Replace, but refuse a list without `.github/`.** Gain: explicit. Pay: the refusal surfaces only on the first pull request, as a failed run of a default-branch workflow nobody watches, and that pull request gets no comment.

## Decision
(B): the effective list is `.github/` plus every `--protected-path`, de-duplicated and sorted, and publish-run prints it; `--analyze-path` must be under `.github/workflows/`.

## Because
1. Security: the T8 gate no longer depends on configuration.
2. Honest results: no forged report can follow from a documented configuration.
3. Simplicity: additive prefixes need no error path.

## Second opinion
Agree with changes, all adopted: build the set as `.github/` plus the inputs, print the effective list (trusted text from the default branch), reword the input's description and the T8 row, mark ADR-0017 decision 3's dogfood sentence as superseded, test that `--protected-path src/` alone still protects `.github/workflows/x.yml`, and refuse an analyze path outside `.github/workflows/`.

## Consequences
- `actions/publish/action.yml`'s input says it adds to `.github/`; SECURITY.md and THREAT_MODEL §5.6 say a local action outside `.github/` must be added.
- An analyze path outside `.github/workflows/` is a usage error (exit 2) instead of a silent "nothing".

## Revisit when
GitHub lets a repository pin the workflow file that a `pull_request` run may use (ADR-0017's own trigger), or a user shows a legitimate need to leave `.github/` unprotected.
