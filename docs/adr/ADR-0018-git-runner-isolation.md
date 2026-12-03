# ADR-0018 Isolate the git runner from PR attributes and local configuration

Status: accepted · Date: 2026-12-03 · Chunk: C3.2

## Context
How does `git/runner.py` stop PR files, the user's configuration and the environment from changing what git prints, and which git does it need? ADR-0002 left the attribute mechanism to C3 (HC1, HC2, HC4, HC5; THREAT_MODEL T3; static-only 5). Checked by experiment, git 2.54.0.windows.1: a checkout whose `.gitattributes` says `*.py -diff` makes `diff --numstat` print `-` for `a.py`; so does `$HOME/.config/git/attributes`, even with `GIT_CONFIG_GLOBAL=/dev/null`.

## Options and tradeoffs
- **(a) `--attr-source=<empty tree>` for the repository's object format, plus a scrub.** Gain: one documented option that fails loudly (a SHA-1 id in a SHA-256 repository gives "fatal: bad --attr-source"). Pay: one `rev-parse --show-object-format` per repository and a version floor. Checked: git-scm `git` 2.56, "Read gitattributes from <tree-ish> instead of the worktree"; RelNotes 2.41.0 added it; RelNotes 2.43.0 fixed a segfault "when the --attr-source option is used".
- **(b) `-c attr.tree=<empty tree>`.** Gain: no format lookup. Pay: silent failure. git-config promises "an empty tree is used instead" for an unresolvable value, but by experiment a SHA-1 id in a SHA-256 repository fell back to the work-tree attributes. Needs 2.43 (RelNotes 2.43.0).
- **(c) A temporary bare copy of the objects.** Pay: copying every object; and git 2.43–2.45.2 read a bare repository's attributes from HEAD, the PR head, reverted in 2.45.3 (RelNotes, checked by the reviewer), which brings the attack back.
- **(d) No isolation; `--no-textconv --no-ext-diff` only.** Gain: no floor. Pay: a PR can blank every line count, against ADR-0002's Decision.
- Reversing any of them changes `runner.py` only.

## Decision
(a): `--attr-source=<empty tree>` with the scrub below, and git 2.43.0 or newer, checked once from `git version`.

## Because
1. Security: the PR cannot steer git, and a missing guard fails closed.
2. Determinism: pinned diff settings keep a user's configuration out of the output (HC4).
3. Simplicity: one module, one floor.

## The scrub
- **Binary:** found once in absolute PATH entries only (never the current directory), run by absolute path with an explicit `--git-dir`.
- **Environment:** from scratch. Passed on: `PATH`, `SYSTEMROOT`, which cli.py reads and hands over with `runner.set_host` (static-only keeps environment reads in cli.py). HOME is an empty temporary directory. Set: `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_SYSTEM` and `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_ATTR_NOSYSTEM=1`, no prompt, pager `cat`, no optional locks, no replace objects, C locale.
- **Pins:** `--no-pager --no-replace-objects --no-optional-locks`; `-c core.attributesFile=/dev/null core.bigFileThreshold=512m core.fsmonitor=false core.quotePath=false color.ui=false diff.algorithm=myers diff.relative=false`. Diff calls add `--no-ext-diff --no-textconv --no-abbrev --no-relative -M50% -l1000` (C3.3).
- **Errors and names:** stderr becomes a printable excerpt (`git_error_excerpt_chars`) in a typed error. A revision name starting with `-`, holding a space or control character, or over `max_revision_length` is refused before git runs.

## Second opinion
Agree with changes. Adopted: the absolute binary and `--git-dir`; the diff pins; an empty HOME; `safe.directory` only after a dubious-ownership refusal, for this one path, never `*` (as the owner's C3.2 brief also says); keeping `numstat-unknown`; the bare-HEAD finding against (c). Recorded, not changed: `$GIT_DIR/info/attributes`, `.git/config` and `info/grafts` belong to whoever made the clone, not to the PR, and a test shows `info/attributes` still applies. Not verified: the dubious-ownership retry, which this machine cannot reproduce.

## Consequences
- An older git (for example Ubuntu 22.04's 2.34, version not verified) gets a clear `GitTooOld`.
- CI and the composite actions need git 2.43 or newer.

## Revisit when
The floor shuts out a supported runner image, or git documents a way to turn off `info/attributes`.
