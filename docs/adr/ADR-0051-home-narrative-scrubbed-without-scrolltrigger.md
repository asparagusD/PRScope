# ADR-0051 Home narrative: a GSAP timeline scrubbed by scroll position, pinned by CSS sticky, no ScrollTrigger

Status: accepted · Date: 2026-12-06 · Chunk: C12.5 · Supersedes ADR-0048's "Home narrative, option (a)"

## Context
The C12.5 brief (storyboard 8) asks for one island that drives a GSAP timeline scrubbed by ScrollTrigger. The three steps become one pinned plot. Progress follows the scroll position, so scrolling back rewinds it. Nothing plays on its own and nothing takes over the scroll. The static C11 steps stay the base for reduced motion, no JavaScript and missing features, and pinning must cause no layout shift. ADR-0048 instead chose steps started by an IntersectionObserver, which play on their own, and loaded ScrollTrigger nowhere because of the 60,000 B gzip home budget (`check-site.mjs`). CLAUDE.md: reduced motion is never cut, and dependencies stay minimal.

## Options and tradeoffs
- **(a) ScrollTrigger with `scrub` and `pin`.** Gain: the brief to the letter, plus the plugin's refresh, restoration and resize handling. Pay: +18,700 B gzip, which puts the page at about 76 KB and needs a budget raise. `pin` adds a spacer, which shifts layout unless `pinSpacing: false`, and that is the sticky approach again. Reverse: one import. Facts: the size was measured on 2026-12-06 (MOTION_PLAN, checked); `scrub`, `pin` and `pinSpacing` come from the GSAP 3.15 ScrollTrigger skill and context7 `/greensock/gsap` 3.15.0 (checked).
- **(b) A GSAP core timeline whose progress is set from the scroll position.** A passive scroll listener schedules one rAF, which measures the three plots and calls `timeline.progress()`. A sticky stage sits in an absolutely positioned track. Gain: the brief's behaviour, about 57.7 KB, and no spacer, so no layout shift by construction. Pay: about 60 lines of our own driver. Reverse: swap the driver for ScrollTrigger. Facts: `timeline.progress(value, suppressEvents)` is used by `gsap-engine.ts` (checked); Astro `client:visible={{rootMargin}}` exists since 4.1 (astro-docs, checked).
- **(c) CSS scroll-driven animations.** No GSAP at all. Not checked for Firefox support, and the narrative would leave the sequencer and its tokens.
- **(d) Keep ADR-0048.** Steps play on their own, which the brief forbids.

## Decision
Option (b): a scrubbed GSAP core timeline, pinned by `position: sticky`, with ScrollTrigger still loaded nowhere.

## Because
1. **Robustness.** The stage's start and end places are plots 1 and 3, and the static drawings keep their boxes. Pinning therefore moves nothing: layout shift was measured at 0.
2. **Honest results.** The stage is a copy of the static plots of steps 2 and 3. At 0, 50 and 100 % it matches steps 1, 2 and 3 pixel for pixel (`dev.py shots`).
3. **Simplicity.** One small driver, under budget with no ADR on budgets.
4. **Reversibility.** If the driver proves fragile, ScrollTrigger replaces it in one file.

## Second opinion
Agree with changes. All five were adopted:
1. Measure inside the rAF instead of caching, and re-measure on `fonts.ready`.
2. Copy both drawing sizes into a stage with its own container query.
3. Hide the static drawings with one class, which is removed on fallback, on reduced motion, on resize, on destroy and in print.
4. Supersede ADR-0048's line and update MOTION_PLAN row 12 and the page comment.
5. Test crossing 1280 px and crossing the height threshold mid-scroll.

It named (a) as the strongest alternative, and rejected it itself: 18.7 KB pays for a pin we would switch off.

## Consequences
- The island loads GSAP lazily, only where `SCRUB_MEDIA` matches: at least 1024 px wide and no reduced motion. The plot must also fit the viewport height. Otherwise the page stays static.
- The stage is built in an idle callback after hydration. At 4x CPU slowdown that is one 66 ms frame at load; scrolling had no frame over 50 ms.
- `check-site.mjs` now follows dynamic imports written with backticks, so the lazy chunk counts toward the budget.

## Revisit when
- The driver misbehaves on a browser or input that ScrollTrigger handles.
- The home budget grows enough to absorb ScrollTrigger.
