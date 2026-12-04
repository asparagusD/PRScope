# ADR-0031 Workflow lint tools: zizmor locked, actionlint pinned by checksum

Status: accepted · Date: 2026-12-04 · Chunk: C8.5

## Context
actions-security 9 says every workflow change is linted by actionlint and zizmor in the standard checks, and findings are fixed, never silenced. HC8 says new dev dependencies must be maintained, at least two weeks old, with their licence recorded. C2.5 ran both once with `uvx`, which is not locked. `verify` runs locally on Windows and in CI on Linux and Windows.

## Options and tradeoffs
- **(a) Both in the uv dev group.** Gain: uv.lock hashes, the two-week rule is automatic. Pay: actionlint-py ships only a 12 KB sdist, a third-party wrapper that downloads the actionlint binary when it is built (PyPI, checked by the second opinion). The lock would hash the wrapper, never the program that runs; an offline build fails; the two-week rule ages the wrapper, not the binary.
- **(b) zizmor in the dev group; actionlint from rhysd's own GitHub release,** pinned by version and SHA-256, downloaded by a small dev tool that verifies before extracting. Gain: what runs is what was pinned. Pay: about 80 lines, and checksums updated by hand.
- **(c) Their GitHub Actions in CI only.** Pay: local `verify` loses the check.
- **(d) `uvx` runs.** Pay: nothing is locked.

Facts checked (2026-12-04):
- zizmor 1.32.0 is MIT, published by its authors, released 2026-11-02; its wheels are hashed in uv.lock. 1.33.x is under two weeks old, so uv resolves 1.32.0.
- Without a token zizmor runs offline; `GH_TOKEN`, `GITHUB_TOKEN` or `ZIZMOR_GITHUB_TOKEN` turn online audits on (docs.zizmor.sh, second opinion). `--offline` "disables all online audit rules" (`zizmor --help`).
- actionlint 1.7.12 is MIT, released 2026-03-30. The SHA-256 values come from the release's `actionlint_1.7.12_checksums.txt`.

## Decision
(b): zizmor in the dev group, always run with `--offline` and with no token in its environment. actionlint 1.7.12 is fetched by `tools/actionlint.py` for linux and darwin (amd64 and arm64) and windows amd64, verified by SHA-256, and cached in `.cache/`. `python tools/dev.py workflows` runs the workflow rules, actionlint and zizmor, and `verify` runs it.

## Because
1. Supply chain: the binaries that run are the ones that were pinned.
2. Determinism: the same audits run locally and in CI, with no network-dependent rule.
3. Simplicity: the tools are pinned, verified and run in one place.

## Second opinion
It agreed with changes:
- actionlint from the release with checksums. Adopted.
- zizmor `--offline`, with no token passed to either tool. Adopted.
- Licence and release date recorded. Adopted.
- Run on the Windows leg. Adopted, since CI runs `verify` there.

## Consequences
- The first `verify` on a machine downloads actionlint once.
- An actionlint upgrade edits the version and the checksums.

## Revisit when
actionlint publishes a locked distribution channel, or zizmor's offline audits stop covering what actions-security needs.
