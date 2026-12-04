# ADR-0041 Screenshots: playwright-core driving the installed Chrome

Status: accepted · Date: 2026-12-05 · Chunk: C9.5

## Context
`python tools/dev.py shots` captures each lab page (later each explorer and site screen) at 1440, 1024 and 390 px in Day and Night with reduced motion on. It must fail on a console error, a network request or a sideways scroll, and it must show hover, active and focus-visible in still images. It is a development tool that nothing ships. HC8 asks that a new development dependency be maintained, at least two weeks old and have its licence recorded. ADR-0039 keeps the supply chain small. ADR-0037 commits to Playwright keyboard checks on three engines in C10.

## Options and tradeoffs
- **(a) Node `playwright-core` 1.65.1 in web/devDependencies, on the installed Google Chrome (`channel: 'chrome'`).** Gain: no browser download; console, request and screenshot hooks; a CDP session for forcing states. Pay: Chrome's version follows the machine. Reverse: delete one script.
- **(b) The same, on Playwright's own pinned Chromium.** Gain: one engine build everywhere, and later Firefox and WebKit. Pay: about 150 MB from a CDN, not hash-pinned (not checked).
- **(c) Python `playwright`.** Pay: the same Node driver, plus greenlet and pyee.
- **(d) Our own CDP client.** Pay: a few hundred lines to maintain, no network hooks.

Facts:
- **playwright-core 1.65.1** (checked: npm registry 2026-12-05). Apache-2.0, published 2026-11-13, no dependencies, no install script. 1.65.2 is 4 days old, so excluded.
- **puppeteer-core** (checked: same registry). The newest release older than two weeks is 25.18.1.
- **This machine's Chrome** (checked): 158.0.8127.89.
- **`CSS.forcePseudoState`** is in Chrome's DevTools protocol (checked: it works on that build). Whether the domain is marked experimental is not checked.

## Decision
(a): `web/scripts/shots.mjs` on `playwright-core` 1.65.1, exact pin, against the installed Chrome. The lab is built in development mode and served by its own static server.

## Because
1. Security: no download outside npm's lockfile integrity, no install script, no dependencies.
2. Honest evidence: every shot records the Chrome version that made it, and the harness fails on console output, requests, sideways scroll and a state forcing that changed nothing.
3. Simplicity: one script beside the lab, already type-checked and linted with the workspace.

## Second opinion
Agree with changes. Its strongest alternative was (b), on determinism. Adopted:
- The Chrome version goes in the contact sheet and in `manifest.json`. Goldens that compare pixels (C13) must use one engine build; they choose (b) or refuse a mismatched major version then.
- The lab is built in development mode, so Svelte's dev warnings reach the console check.
- The motion contract runs both with and without reduced motion.
- State forcing sits in one function with a check that fails when forcing changes nothing.

Answered: ADR-0037's keyboard checks on three engines are a separate test suite in C10, which will add the engines with (b) and its own ADR. Shots stay on Chrome.

## Consequences
- `design/shots/` is git-ignored; shots are evidence for a review, not committed.
- CI does not run shots yet. A CI job needs Chrome on the runner (believed preinstalled on ubuntu-latest, not checked).
- Any new lab page appears in shots automatically through `window.__labPages`.

## Revisit when
Pixel goldens arrive (C13), CI runs shots, or Chrome removes `CSS.forcePseudoState`.
