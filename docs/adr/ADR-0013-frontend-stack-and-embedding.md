# ADR-0013 Frontend: Svelte 5 + Vite + Astro; GSAP on the site only

Status: accepted, amended by ADR-0040 (the explorer's sequencer engine); size budgets superseded by ADR-0045; the two-level drift check superseded by ADR-0046 · Date: 2026-12-03 · Chunk: C1.6

## Context
D13 asks what builds the explorer and the site, and how the explorer ships. The owner's position: Svelte 5 + TS via Vite; Astro static with Svelte islands; GSAP for sequenced and scroll motion; React only in one Stageshow island or not at all; a single-file explorer with inlined subsetted fonts and a strict CSP, committed in the package with a drift check. Applicable constraints: HC6 (no network), HC8 (dependency age and licence), rules.json rules 6–8. This also settles explorer delivery (the old D14 in PROGRESS).

## Options and tradeoffs
- **(a) The owner's stack.** Gain: small compiled output, built-in springs and SVG `draw`, content pages without JavaScript. Pay: two toolchains (Vite, Astro) in one workspace.
- **(b) React everywhere.** Gain: most skill examples, and Stageshow needs it. Pay: a larger runtime inside the explorer budget.
- **(c) Build the explorer at release time only.** Pay: an action pinned at an arbitrary SHA would have no explorer (A13).

Facts (checked 2026-12-03, npm registry JSON and docs):
- **Versions:** svelte 5.58.0, vite 8.3.8, astro 7.4.13, @astrojs/svelte 9.1.6, vite-plugin-singlefile 2.3.4 and gsap 3.15.1 are the newest at least two weeks old. All are MIT except gsap.
- **TypeScript:** @astrojs/svelte's peer range is `typescript ^5.3.3 || ^6.0.0`, so TypeScript 7 is excluded.
- **Astro:** it "pre-render[s] at build time as static pages" by default, and supports Svelte 5.
- **Svelte motion:** Svelte 5 has `Spring`, `Tween` and `draw`.
- **GSAP:** its licence is proprietary ("remain the exclusive property of Webflow", revocable, prohibits no-code animation builders); gsap.min.js is 73,357 bytes, or 28,435 gzipped.
- **vite-plugin-singlefile:** it also peers on `rollup ^4.59`, while Vite 8 bundles with Rolldown.

Not checked: Vite byte reproducibility across operating systems; GSAP redistribution inside an MIT wheel.

## Decision
(a), confirmed, with these changes:
- **GSAP only under `web/site/**`.** A `gsap` ban for everything else is added to rules.json in C9.1 (its own commit), and a post-build scan fails if `explorer.html` contains GSAP. The explorer uses Svelte motion. GSAP is recorded as proprietary. The scroll narrative is the only GSAP-dependent feature, and it is safe-to-cut item 2.
- **TypeScript 6.x.** Node major and the lockfile are pinned exactly.
- **CSP:** `default-src 'none'; font-src data:; img-src data:; connect-src 'none'`, with hashed script and style. Playwright fails on any `securitypolicyviolation`, and static `style=` attributes are linted out.
- **Size budgets.** Explorer JS ≤ 150 KB minified, CSS ≤ 30 KB, fonts ≤ 100 KB **as inlined base64**, and the shell without data ≤ 350 KB. The data budget and hard cap are computed from the report caps in C10.1 (ADR-0011).
- **Two-level drift check.** On every OS, a hash of the build inputs is compared with the one recorded with the build. On Linux CI, the explorer is rebuilt and compared byte for byte.
- **Spike first.** vite-plugin-singlefile is spiked on Vite 8 in C9.1. The fallback is our own inlining script.
- **React** is allowed only in `web/site/src/demos/`. C12.6 picks a live island or a filmed loop by measured weight.
- **Delivery.** The explorer is pruned to the affected subgraph, uploaded as an artifact and produced by `prscope render --html`. It is never in the comment.

## Because
1. Security and licensing: no proprietary code ships in the MIT wheel, and the browser blocks every request.
2. Determinism: the drift check binds the committed file to its sources.
3. Polish within budget: Svelte motion covers the explorer.

## Second opinion
The reviewer agreed with changes, and all of them are adopted. It preferred no GSAP at all. We keep GSAP for the site's scroll narrative only, because that feature can be cut without loss.

## Consequences
- C9.1 sets up the workspace, adds the rule, runs the spike and records licences.
- C10.8 builds the single file, the CSP and the drift check.

## Revisit when
GSAP's licence changes, or the singlefile spike fails.
