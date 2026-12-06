# ADR-0050 The home page's review demo ships as a filmed loop with a still, not a React island

Status: accepted · Date: 2026-12-06 · Chunk: C12.6 · Settles ADR-0049's open tour-page budget

## Context
C12.6 asks for a looping demo in the home page's install section, built with Stageshow, a vendored React kit: a pull request, a commit, PRScope's comment, then the explorer drawing a course line. React may be imported only under `web/site/src/demos/` (lint rule, ADR-0013). The demo must:
- use synthetic content and load nothing remote (HC6);
- pause off screen and in a hidden tab;
- show a still under reduced motion;
- never delay the first screen;
- ship a compact design at 358 px.

The home page carries 57,713 of 60,000 B gzip of JavaScript, measured with lazy chunks counted (`check-site.mjs`). ADR-0049 had planned a separate `demo/tour/` page allowed to carry React, with a budget left to this ADR.

## Options and tradeoffs
- **(1) A live React island on home** (`client:visible`). Gain: sharp at any DPR, follows the theme live, rebuilt from source. Pay: React 19 plus react-dom is roughly 55–60 KB gzip (not measured), which takes home to about 115 KB and needs a doubled budget. Reverse: medium.
- **(2) Filmed with Stageshow's virtual clock, shipped as VP9 WebM with a JPEG still per theme and width.** Gain: no runtime and no React in any bundle; a script of about 0.8 KB gzip. Pay: about 1.75 MB of binaries in history per film; the film can go stale; WebM is not played everywhere. Reverse: easy (the scene source stays).
- **(3) The island on `demo/tour/`, with a still on home linking to it.** Gain: always current. Pay: misses "in the install section" and needs a click; React still ships.
- **(4) An animated image.** No APNG, WebP or GIF encoder is available here (checked); GIF would be heavy and banded.

Facts:
- Playwright's own ffmpeg (`ms-playwright/ffmpeg-1013`) encodes only libvpx-vp9 from piped MJPEG (checked).
- `kit/clock.ts` installVirtualClock steps timers, rAF and CSS animations; it needs `flushLayout()` while `layoutPending` (checked in the playground's driver).
- React 19.3.1 and react-dom 19.3.1 (MIT, 2026-10-14), @types/react and @types/react-dom 19.3.0 (MIT, 2026-09-09) are at least two weeks old (npm registry, checked). They are dev dependencies, used only to film.
- Stageshow is MIT; the vendored kit subset keeps its LICENSE.

## Decision
Option (2): a filmed loop and a still per theme and width, with the scene and its recorder kept as development sources under `web/site/src/demos/`.

## Because
1. **Least runtime.** No React and no demo code reach any page or the explorer, and `check-site` and `check-explorer` now refuse both.
2. **Honest and current.** The film is drawn from the renderer's words and the explorer's mark grammar, labelled made-up. A manifest records the source hash, and `check-site` fails when the film is older than its sources.
3. **Budget.** Home goes to 58,519 B. The media have their own budgets: 450 KB per film, 150 KB per still, 2 MB in all.

## Second opinion
Agree with changes. All six were adopted:
- the source-hash manifest;
- `canPlayType` before inserting, with the still kept until `playing`;
- media budgets and a check that every file the script can pick exists;
- the compact pair filmed at 3x;
- an aria-hidden video plus a caption;
- the tour rule removed.

It named (3) as the strongest alternative, rejected for missing the install section and for still shipping React.

## Consequences
- `TOUR_PAGE` is gone; React is refused on every page.
- A scene or token change needs `node site/src/demos/film-review.mjs`, which takes about 2 minutes.
- Browsers without VP9 WebM keep the still (not checked per Safari version).

## Revisit when
- The home budget can absorb React.
- The film is re-made often enough that its history weight matters.
