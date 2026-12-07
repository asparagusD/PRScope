# ADR-0045 Explorer size budgets, measured on the built explorer

Status: accepted · Date: 2026-12-05 · Chunk: C10.7 · Supersedes ADR-0013's size budgets · CSS figure amended by ADR-0056 (73,000 B)

## Context
ADR-0013 set the one-file explorer's budgets in C1.6, before any explorer code existed: JS ≤ 150 KB minified, CSS ≤ 30 KB, fonts ≤ 100 KB as base64, shell without data ≤ 350 KB. Until C10.7 the built page mounted a stub (25 KB, C9.1), so the gate never measured the real UI. When C10.7 wired the real page (App, Explorer and every panel the handoff draws), `check-explorer` failed: JS 195,486 B, CSS 67,134 B, file 354,818 B. The explorer is opened locally from the workflow artifact (HC6, no network), so parse and style cost follow raw bytes. CLAUDE.md: never cut a gate; debug-protocol: never loosen a limit to make a failure go away. A budget set on an estimate is rebased only by a recorded decision on measurements, which this is.

## Options and tradeoffs
- **(a) Keep 150/30/350 and cut the UI to fit.** Gain: the smallest file. Pay: CSS must lose about 55%, which means dropping handoff panels and states (Key page, print, score dialog, forced-colours rules). Reverse: rebuild what was cut. Checked: the built CSS is minified (one line); tokens 10.7 KB, @media 8.1 KB, the rest component styles (measured, C10.7).
- **(b) Measured ceilings with fixed headroom, still enforced.** Gain: the gate measures real code and still stops growth. Pay: a larger file. Reverse: change four numbers.
- **(c) Gzip budgets.** Gain: tracks the download, since artifacts are zipped (not checked). Pay: parse and style cost follow raw bytes; gzip hides repetitive growth. Reverse: easy.
- **(d) Optimise first, then (b).** Measured savings: shorter scoped-class hashes ("s" + 5 base-36) save 2,963 B JS and 4,262 B CSS (checked: built both ways). Not removable cheaply: svelte's `custom-element.js` (a class defined at module top level, so not tree-shaken; checked in node_modules/svelte 5.58.0) and `errors.js` (its DEV branches are already stripped); the report schema as data (17.8 KB rendered) validates every report (ADR-0011).

## Decision
Optimise as in (d), then set the budgets at the optimised build plus about 15%: JS ≤ 222,000 B minified, CSS ≤ 72,500 B without fonts, fonts ≤ 100,000 B base64 (unchanged), shell without report data ≤ 400,000 B, enforced by `check-explorer` from now on, with gzip sizes printed for information only.

## Because
1. Honest results: the gate now measures what ships, and keeps every state and safeguard the handoff and the honest-impact rules ask for.
2. Robustness: the shell budget is enforced now (the file already passed 350 KB), not left for C10.8.
3. Simplicity: four numbers in one script; the build fails over any of them.

## Second opinion
Agree with changes. (1) B alone sets limits where the build landed and locks in unmeasured waste: adopted, (d) first and each saving recorded above. (2) Headroom of +45/+18/+95 KB would let a library like melt (+86 KB, rejected in ADR-0037 against 150 KB) through unremarked: adopted, about 15%. (3) Reject gzip as the gate, print it: adopted. (4) Update every place that cites 150/30/350: adopted (ARCHITECTURE, TEST_STRATEGY, ADR-0013 status; PROGRESS history and ADR-0037 keep the numbers they were decided against). (5) C13.2 records parse and first render on a throttled CPU: adopted as a follow-up.

## Consequences
- Measured at decision: shell 347,593 B, JS 192,523 B, CSS 62,872 B, fonts 91,484 B; gzip file 146,838 B, JS 64,761 B.
- Any growth past a budget needs a new ADR; a new dependency is still weighed against what is left (about 29 KB JS).
- The explorer build alone uses the short class hashes; the lab, the tests and the site keep Svelte's default.
- C10.8 adds the report data; the shell budget excludes the `prscope-report` block, whose size is bounded by ADR-0011 and ADR-0029.

## Revisit when
C13.2's throttled-CPU trace shows parse or first render over its target, or a feature needs more than the headroom left.
