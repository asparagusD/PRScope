# ADR-0010 Configuration from the merge-base, strict but never fatal

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D10 asks where configuration comes from and what happens when it is wrong. SPEC §6 reads `[tool.prscope]` "at the base commit", SPEC §10.8 ensures a PR cannot change its own scoring, and SPEC §5 F5 says invalid values are "ignored with a warning". The owner's starting position made unknown keys an error.

## Options and tradeoffs
- **(a) Diagnostic, not failure.** TOML in `pyproject.toml`, read from the merge-base; no file means defaults; unknown or invalid keys give a diagnostic and the key is ignored. Pay: a typo such as `exlude` silently changes nothing except the diagnostic.
- **(b) Unknown keys fail the run (exit 2).** Gain: loud. Pay: since configuration comes from the merge-base, one typo merged to main breaks every later PR, **including the PR that fixes it**, and none of them gets a report. Version skew (a newer key with an older pinned action) does the same.
- **(c) Read from the base branch tip.** Gain: fresher maintainer intent. Pay: it can disagree with the tree the diff uses.
- **(d) A separate `prscope.toml`.** Pay: a second file. Whether adding `pyproject.toml` changes how a `setup.py`-only project builds is not checked.

Facts:
- **Checked (reviewer, docs.python.org `tomllib`):**
  - it is added in 3.11 and reads only;
  - `TOMLDecodeError` subclasses `ValueError`;
  - TOML 1.1 support arrives in 3.15;
  - "A malicious TOML string may cause the decoder to consume considerable CPU and memory resources. Limiting the size of data to be parsed is recommended."

## Decision
(a). **This changes the starting position:** unknown keys are a prominent diagnostic, not a failure. Specifically:
- Both `pyproject.toml` reads (merge-base, and head for change detection) are size-capped (`max_config_bytes`, 256 KiB) before `tomllib`. `TOMLDecodeError`, `RecursionError` and `MemoryError` give `config-unreadable`.
- Validation is one pure function that rejects `bool` where an `int` is expected and rejects floats, with Hypothesis tests.
- `config-invalid` and `config-unreadable` are warnings, placed at the top of Limitations and in the summary line: "configuration ignored: defaults used for N keys".
- Key names in diagnostics and `changed_keys` are capped at 128 code points and escaped (A14). They are the one documented exception to the fixed-vocabulary rule for `detail`.
- Changes to roots in the PR get the ADR-0007 caveat. The README notes the TOML 1.0/1.1 skew.

## Because
1. Honest results: a broken configuration is visible in every report, and no PR goes without a report.
2. Robustness: hostile or deep TOML cannot exhaust the job.
3. Determinism: the merge-base is fixed by the two SHAs.

## Second opinion
The reviewer agreed with changes and argued (b)'s cost is decisive. Adopted: strict types, the size cap with caught errors, consistent warning severity with top placement, escaped key names, the roots caveat, and the TOML skew note.

## Consequences
- C7.5 implements this.
- New policy value `max_config_bytes`.
- DATA_MODEL's diagnostic rules are amended.

## Revisit when
Users report missed typos. The answer would then be a suggestion ("did you mean `exclude`?"), not a failure.
