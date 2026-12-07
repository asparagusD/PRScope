# ADR-0040 Ordered motion: one sequencer, a Web Animations engine in the explorer and GSAP on the site

Status: accepted · Date: 2026-12-05 · Chunk: C9.4 · Amends ADR-0013 (the explorer's sequencer engine)

## Context
C9.4 needs a sequencer for motion ordered across several elements (course line, score assembly, sector opening), skippable, reversible, interruptible, reporting completion and jumping to its end under reduced motion. The brief asks for one that wraps a GSAP timeline. The C12 moments built on it run in the explorer, where ADR-0013 forbids GSAP: a proprietary licence inside the MIT wheel, enforced by `rules.json`, ESLint and the post-build scan in `check-explorer.mjs` (gates, which CLAUDE.md never cuts). HC6 and the C10.8 CSP also apply.

## Options and tradeoffs
- **(a) GSAP in the explorer.** Gain: one engine, the brief as written. Pay: reverses ADR-0013's licence reason and three gates; 91,772 B minified (checked: Vite 8 build of gsap 3.15.1 core with a timeline, 2026-12-05), 61 % of the 150,000 B JS budget. Reverse: remove it later from every sequence.
- **(b) One sequencer over a small engine interface; Web Animations in the explorer, a GSAP timeline on the site.** Gain: gates untouched; compositor-run transform and opacity; the same contract runs on both. Pay: two engines to keep equal. Reverse: delete an engine.
- **(c) Web Animations only.** Gain: one engine. Pay: departs from the brief; no real engine runs in jsdom, so CI would test the sequencer only against fakes.
- **(d) Svelte `Tween` on requestAnimationFrame.** Gain: no new code path. Pay: main-thread frames, no reverse or skip for free.

Facts: jsdom has no `element.animate` (checked, Vitest 5.1.1 with jsdom 31.0.1); GSAP runs under jsdom (checked, 10 contract checks pass); `Animation.pause()` takes effect on the next frame (checked in Chrome: the frame moved 63 → 76 ms after pause until the time was pinned); a page with `style-src` restricted to one hash still runs `element.animate()` and CSSOM writes with no violation (checked in Chrome).

## Decision
(b): `web/src/motion/sequencer.ts` with the Web Animations engine for the explorer, and `web/site/src/motion/gsap-engine.ts` for the site, both held to `web/src/motion/contract.ts`.

## Because
1. Security and licensing: GSAP stays out of the wheel and every gate holds.
2. Honest results: the contract runs on real engines, GSAP in Vitest and Web Animations in Chrome, not only on fakes.
3. Simplicity: the sequencer owns reduced motion, completion, interruption and clean-up once; each engine is under 100 lines.

## Second opinion
Agree with changes. The reviewer preferred (c) with the interface kept only as a test seam: rejected, because the brief asks for GSAP on the site and GSAP gives the sequencer a real engine in CI. Adopted: `updatePlaybackRate` and completion per generation, ignoring stale or cancelled runs; asynchronous completion under reduced motion; a contract run in a real browser (the lab's motion sheet; C9.5 automates it in `shots`); a CSP check. Changed on its point that dashoffset breaks dashed legs: legs draw through a solid mask path, so the dash pattern never changes and stroke-dashoffset stays the only moving property.

## Consequences
- The explorer animates only through CSS, Svelte transitions and this engine. ADR-0013's "the explorer uses Svelte motion" now reads "Svelte motion and the Web Animations engine".
- Any new engine must pass `runContract`.
- C9.5 adds the lab contract run to `shots`; C10.8 checks the engine under the real CSP.

## Revisit when
GSAP's licence becomes MIT-compatible, or a sequence needs something the Web Animations API cannot do (a spring with velocity carried across an interruption).
