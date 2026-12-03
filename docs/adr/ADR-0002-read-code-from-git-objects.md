# ADR-0002 Read analysed code from git objects only

Status: accepted; its `subprocess.run(input=…)` batch rule is superseded by ADR-0019 · Date: 2026-12-03 · Chunk: C1.6

## Context
D2 asks how PRScope obtains file contents at the merge-base and the head. Inputs are hostile (HC2): symlinks, odd bytes in names, size bombs. Outputs must be byte-identical (HC4). A6 needs both snapshots. SPEC §4 parses a head checkout. THREAT_MODEL T5–T7 apply.

## Options and tradeoffs
- **(a) Git objects.** `ls-tree -r -l -z --full-tree` gives mode, oid, size and path, and `cat-file --batch` gives the bytes. Gain: immutable input; symlinks and submodules visible by mode before any read; sizes known before reading; no filesystem attack surface; free rename and case handling. Pay: a batch-protocol reader and a NUL tree parser in `git/`.
- **(b) Two `git worktree` checkouts plus a walk.** Gain: familiar code. Pay: symlink TOCTOU; line-ending and smudge filters change bytes per machine; case folding collapses `Auth.py` and `auth.py`; twice the disk writes.
- **(c) One head checkout (SPEC §4).** Pay: cannot see importers removed in the PR (SPEC §9 limit), which defeats A6.

Facts (checked, git-scm 2.56):
- `--batch` prints `<oid> SP <type> SP <size> LF <contents> LF`, and `<object> SP missing LF` for an unknown name;
- `ls-tree -z` gives "\0 line termination on output and do not quote filenames";
- `--end-of-options` separates options from revisions (gitcli).

Not checked: whether `actions/checkout` needs `fetch-depth: 0` for `merge-base` (SPEC §4 asserts it; verified in C8.6).

## Decision
(a). Every analysis read comes from git objects, with these rules (static-only 3–8):
- `cat-file` requests are validated hex oids only; each response must echo the requested oid, and `missing` is handled.
- The batch is driven through `subprocess.run(input=…)`, so it cannot deadlock.
- Paths are decoded as **strict UTF-8**; anything else is `path-rejected`.
- If the merge-base or the base object cannot be found, the report is `incomplete` with a reason. It is not a usage error.
- Partial clones (`filter: blob:none`) are unsupported and detected with a diagnostic.
- **PR-controlled files must not steer git.** The checkout exists only as an object store, so `.gitattributes` in the PR could change `git diff` output. Git runs with system and global config neutralised, with `--no-ext-diff --no-textconv`, and with attributes isolated from the PR's tree. A numstat `-` is parsed as "counts unknown" plus a diagnostic, never an error. C3 chooses the isolation mechanism (a no-checkout object store, or an empty attributes source) and proves it with a hostile fixture holding `*.py -diff` and `*.py diff=x`.

## Because
1. Security: no filesystem resolution, and git cannot be steered by the PR.
2. Determinism: object bytes never depend on the machine.
3. Robustness: sizes and modes are known before reading.

## Second opinion
The reviewer agreed with changes. Every change above is adopted: attribute isolation, hex-only batch requests with echo checks, strict UTF-8, `incomplete` on a missing base, and partial clones unsupported. ARCHITECTURE §7 and A18 no longer say git never touches a working tree.

## Consequences
- C3.2: the runner implements the environment scrub and attribute isolation.
- C3.4: snapshots and the hostile fixtures.
- Line counts become informational only (A31 already gives them no points).

## Revisit when
Git offers a documented, verified `--attr-source` that we can rely on; or the batch reader becomes a measured bottleneck.
