# ADR-0046 The explorer's CSP by post-build hashes, and a byte drift check

Status: accepted · Date: 2026-12-05 · Chunk: C10.8 · Supersedes ADR-0013's "two-level drift check"

## Context
The explorer is one HTML file a reviewer opens locally from a workflow artifact, offline, with an untrusted report embedded (THREAT_MODEL T12, B5). ADR-0013 asks for a CSP with hashed script and style, `default-src 'none'`, and a committed copy in the Python package bound to its sources: an input hash on every OS, a byte compare on Linux. HC2 (escape every output), HC4 (determinism), HC6 (no network). The C10.8 brief adds: no connect, frame, form action or base; data: fonts and images only; `npm run verify` rebuilds and fails on any difference.

## Options and tradeoffs
- **(a) A post-build script.** After `vite build`, `scripts/build-explorer.mjs` replaces a placeholder meta (first in `<head>`) with the policy, hashing each executable inline `<script>` and each `<style>` (the JSON data block is never run, so it is not hashed), checks it (`check-explorer.mjs`), and copies it to `src/prscope/reporting/assets/explorer.html`. Gain: one place, plain code, testable. Pay: a regex scan of our own output, not the browser's parse; the Chrome test is the real proof. Reverse: delete a script.
- **(b) The same inside a Vite hook** after vite-plugin-singlefile inlines. Pay: the hook order with singlefile 2.3.4 on Vite 8 is not checked. Reverse: easy.
- **(c) Nonces.** Not possible: a static file cannot carry an unpredictable per-response nonce.
- **(d) `'unsafe-inline'`.** Defeats T12.
- **Drift: (i) byte compare wherever verify runs** (Windows locally, Linux in the CI web job), or **(ii) ADR-0013's two levels.** (i) is one mechanism and its CI run is the two-OS reproducibility test TEST_REPORT lists as untested; (ii) keeps a green local verify if the OSes differ, at the cost of a second mechanism that proves only that inputs did not change.

Facts: checked (MDN, context7 `/mdn/content`): hash sources are `sha256|384|512-<base64>` of `<script>`/`<style>` contents; `sandbox` and `report-to` do not work in a meta tag. Checked in the built JS: Svelte 5.58 sets dynamic styles with `element.style.cssText` (CSSOM, which CSP allows), and the build has no static `style=` or `on*=` attributes. Checked: two Windows builds are byte-identical; the Chrome test fails when the CSP is removed (mutation run). Not checked: Linux and Windows byte identity (the C10.8 CI run answers it).

## Decision
(a) with (i): a hash-only CSP (`default-src 'none'; script-src <hashes>; style-src <hashes>; font-src data:; img-src data:; connect-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'`) written after the build, the packaged copy committed with `-text`, and a byte compare in every `npm run build`, with the Linux CI build as the authority.

## Because
1. Security: no inline code runs unless it is ours, byte for byte, and nothing can be fetched, framed or posted.
2. Determinism: the committed file is bound to its sources by bytes, and git never rewrites them (`-text`).
3. Simplicity: one script and one check, each tested.

## Second opinion
Agree with changes. (1) Linux is the authority, and CI uploads its build (`explorer-build`) when the check fails, so the canonical bytes can be committed from any OS: adopted. (2) Compare Buffers, not decoded strings: adopted. (3) A Python test on every matrix leg recomputes the hashes against the CSP and checks the one empty data block: adopted (`tests/unit/reporting/test_explorer_template.py`). (4) Supersede ADR-0013's drift line in a new ADR and claim two-OS identity only after CI passes on a Windows-built file: adopted (this ADR; PROGRESS records the CI result). (5) Record Trusted Types as rejected: adopted below.

## Consequences
- `npm --prefix web run build:explorer` writes the packaged copy; `npm run build` (and so `verify`) fails on any byte difference.
- `python tools/dev.py explorer-browser` opens the packaged file in Chrome: no request, no violation, and an injected inline script and event handler do not run. It runs in verify and in the CI web job.
- Rejected: `require-trusted-types-for 'script'`; Svelte builds its templates through `innerHTML`, so the page would not mount.
- A static `style=` or `on*=` attribute now fails the build (the CSP would block it).

## Revisit when
The Linux and Windows builds differ, a browser stops honouring hash sources in a meta CSP, or the explorer needs a second inline script.
