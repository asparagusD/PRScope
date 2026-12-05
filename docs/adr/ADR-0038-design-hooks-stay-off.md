# ADR-0038 Design hooks stay off; the detector runs by hand

Status: accepted · Date: 2026-12-04 · Chunk: C9.1

## Context
Should this project enable Impeccable's design-detector hook? It has three events, all running `.claude/skills/impeccable/scripts/impeccable hook`: SessionStart, PostToolUse on Edit|Write, and a Stop deep pass. The same question covers design-taste-frontend's own Stop hook. The maintainer's condition: enable a hook only if it works offline, needs no key, and only reads files and reports. Other constraints:
- the repository is public (CLAUDE.md);
- HC6: no telemetry or paid service;
- hooks run as shell commands with the session's permissions once the workspace is trusted (claude-code-docs, "Workspace trust", checked); C0 parked these in `.claude/hooks-disabled/impeccable.hooks.json`.

## Options and tradeoffs
- **(A) Enable all three Impeccable events.** Gain: findings after every UI edit, plus a deep pass on Stop. Pay: fails the condition (facts below). Reverse: delete the entries.
- **(B) PostToolUse only, with `IMPECCABLE_NO_STALENESS_CHECK=1`.** Gain: the immediate-tier findings without the Stop pass. Pay: still writes state, and the same unsandboxed binary runs after every edit. Reverse: as A.
- **(C) Hooks off; run the detector by hand.** Run `impeccable detect --json <changed files>` with `IMPECCABLE_NO_STALENESS_CHECK=1` before every UI commit (design-review step 11). Gain: the same rules, at a moment we choose, with output we triage in the commit. Pay: it relies on the skill being followed, not on automation. Reverse: enable later.

Facts (checked 2026-12-04 unless marked):
- **hooks.md says it "runs the engine unsandboxed with the agent's environment and network access".**
- **The engine (`impeccable.exe` 0.1.35, checksum matches) contains URLs** for registry.npmjs.org (the update check), api.impeccable.style, impeccable.style/api/roll, api.openai.com and fonts.googleapis.com.
- **A dry run of `impeccable hook`** on a scratch project (PostToolUse payload, 141 ms, exit 0):
  - it wrote `.impeccable/hook.cache.json` into the project and touched `~/.impeccable/hook-sessions/`;
  - its message told the agent to run `impeccable hooks ignore-value …` itself, which writes `.impeccable/config.json`.
- **With local consent, `impeccable context` rewrites hook manifests in settings files** (hooks.md).
- **design-taste-frontend's Stop hook** runs `node scripts/gate.mjs --hook claude`: up to 600 s, launches Chrome, can block stopping (its SKILL.md frontmatter).
- **Not checked:** whether a single hook run opens a socket; no network monitor was used.

## Decision
C. Neither Impeccable's hooks nor design-taste-frontend's Stop hook is enabled. The detector runs by hand in design-review, and design-taste-frontend stays `off`, read as rules only and applied to the landing page.

## Because
1. Security: an unsandboxed binary with network code would run on every edit in a public repository's sessions. The condition "only reads files and reports" is not met: the hook writes state and asks the agent to write suppressions.
2. Honest results: findings are triaged in the commit's "How verified", not silenced by self-served ignores.
3. Simplicity: one explicit detector run per UI commit, the same rules.

## Second opinion
Verdict: agree with changes. Strongest alternative: B, because automation does not depend on the agent remembering step 11. The reviewer also noted that C is not read-only either: `detect` writes under `.impeccable/`. C wins because each run is visible and its result goes in the commit.
- Adopted: `impeccable hooks off` was run, so `hook.enabled: false` is written (local `.impeccable/config.json`). design-review forbids `hooks on`, because consent there lets `impeccable context` rewire settings by itself.
- Adopted: step 11 runs `detect --json --no-config`. `.impeccable/` is git-ignored, so a local `ignore-value` would hide a finding from every reviewer. Exceptions go in the commit instead.
- Not checked: whether `IMPECCABLE_NO_STALENESS_CHECK` affects `detect` (doctor.md ties it to `context`). It stays set, and setting `stalenessCheck: false` by hand is refused by hooks.md's rule against editing the config file directly.
- Deferred, recorded in PROGRESS: Impeccable 4.13.1 was published 2026-12-02 and installed in C0, under HC8's two-week age. Reinstall it pinned with `npx impeccable@4.13.1 install --providers=claude --scope=project` on or after 2026-12-16, or pin an older release.
- Adopted: design-taste-frontend stays off for good; design-review reads its rules.

## Consequences
- `.claude/hooks-disabled/impeccable.hooks.json` stays as the record; nothing is wired in settings.
- design-review step 11 is the only detector run: `detect --json --no-config` with `IMPECCABLE_NO_STALENESS_CHECK=1`; `impeccable hooks on` is never run.
- design-taste-frontend stays `off`; its rules are read directly for the landing page (C11).

## Revisit when
Impeccable ships a hook mode that is documented as offline and read-only, or the manual detector run is skipped in practice (a UI commit without its findings line).
