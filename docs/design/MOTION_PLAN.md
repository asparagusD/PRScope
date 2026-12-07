# Motion plan (C12)

What moves in C12, what never does, and which subchunk builds each. The rules are [MOTION.md](MOTION.md); the decisions are [ADR-0048](../adr/ADR-0048-c12-motion-plan.md). Sources: find-animation-opportunities swept `web/src` and `web/site/src` on 2026-12-06; the storyboards are design/HANDOFF_SUMMARY.md §5 (D02), as amended by ADR-0048.

## Rules every row keeps
- **Tokens only.** The values come from `web/src/styles/tokens.css`. New tokens are marked *new* and are added by the subchunk that uses them.
- **Properties.** Only transform, opacity and stroke-dashoffset move. Colour may cross-fade on a state change.
- **Who triggers it.** Only a pointer action animates.
  - "Pointer" means a `pointerdown` on the same target before its `click`.
  - A click without one gives the end state at once: Enter, Space, or a screen reader's synthetic click.
  - Arrows, Escape and "/" never animate.
  - Hover effects apply to fine pointers only.
- **Interruption.** A new trigger takes over from the frame on screen. Any pointer, key or wheel input skips a signature moment to its end.
- **Reduced motion.** It is a complete design. Each end state is also drawn without motion, so motion never carries information on its own.
- **Real data only.**
  - Order and counts come from the report.
  - A count appears with the marks it counts, never over an empty band.
  - No number counts up, rolls or is held back.
  - A duration never grows with the size of the result, so it cannot read as work in progress.

## Tools and their cost

| Tool | Job | Where it loads | Cost (Vite 8.3.8, gsap 3.15.1, measured 2026-12-06) |
|---|---|---|---|
| CSS transitions, `@starting-style` | control states, native popover and dialog | everywhere | 0 |
| Svelte `in:`/`out:` (`motion/transitions.ts`) | entering and leaving the DOM | explorer, site islands | in the 5,552 B motion module |
| Sequencer + Web Animations engine | ordered moments in the explorer | explorer | in the motion module |
| Sequencer + GSAP timeline engine (`gsap-engine.ts`) | the home page's narrative | home page only | core with a timeline 91,674 B min / 29,894 B gzip |
| GSAP ScrollTrigger | none | **nowhere** | +56,303 B min / +18,700 B gzip |
| GSAP Flip | none | **nowhere** | +30,908 B min / +9,267 B gzip |

- **No GSAP in the explorer.** The explorer's JS is 192,606 of 222,000 B (ADR-0045 budget, `build:explorer` on 2026-12-06).
  - GSAP core alone would take it to 284,280 B, 28 % over budget.
  - ADR-0013 and ADR-0040 also keep GSAP's proprietary licence out of the MIT wheel.
  - The cut is GSAP itself, not any motion: the Web Animations engine runs every explorer row.
- **No ScrollTrigger on the home page.** The home page loads 23,949 of 60,000 B gzip of JavaScript (`build:site` on 2026-12-06).
  - GSAP core takes it to about 54 KB; core with ScrollTrigger to about 72.5 KB, which is over budget.
  - ADR-0051 (C12.5) supersedes the IntersectionObserver steps. The narrative is a GSAP core timeline scrubbed by scroll position, pinned by CSS `position: sticky`, with no ScrollTrigger. Home is 57,708 B gzip with the lazy GSAP chunk counted.
- **No Flip.** No measured reorder passed the gate (sort and filter, below), so nothing loads it.

## What moves

Verify column:
- **contract**: a sequence check in Chrome, both with and without reduced motion.
- **frames**: deterministic frame captures (pinned animation time, C12.2 harness).
- **trace**: a chrome-devtools trace with no task over 50 ms on the 150-module and the 2,000-module samples (ADR-0061 replaced the never-built `hub-900`).
- **css**: the stylesheet rules test.

| # | Element | Trigger | Job | How often | Animate? | Tool | Tokens | Interruption | Reduced motion | Verify | Sub |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Plot first paint: the sounding | report opens, once per page load | order: marks appear ring by ring in hop order, the engine's own order. Within a ring they appear together; the report has no order inside a ring | once per report | yes (signature) | sequencer, WAAPI; one group per ring holds its marks, rule, label and count | `sounding-ring` 120 a ring, `sounding-spread` 360 shared by the rings' starts: 480 for every report; ease-out | any input skips to the end; input is never blocked; not replayed on filter, theme or view switch | none: the plot is complete at once | contract, frames, trace | C12.2 |
| 2 | Course line | pointer selection of a module | cause and connection | tens per session | yes (signature) | sequencer, WAAPI | `course-dim` 160 (ease), `course-leg` 90 a leg, `course-cap` 500, `course-detail` 120, `easing-course` over the whole path as one stroke, legs timed by length (ADR-0052) | a new selection takes over from the frame shown; deselect `reverse(2)`, outermost leg first | legs at once, `reduced-fade` 100 | contract, frames, trace | C12.3 |
| 3 | Inspector rows, leg badges and labels, selection ring | part of 2 | cause | as 2 | yes | same sequence | rows, badges and labels `course-leg` with their leg (one cap, so they stay in step); badges, labels and the ring (`course-detail` 120) by opacity only, as the plot's marks stay where their data puts them; inspector rows also rise 4 px (C12.7 review) | as 2 | `reduced-fade` 100 | as 2 | C12.3 |
| 4 | Score assembly | first paint; score dialog opened by pointer | order: segments in order of contribution | once per report; occasional | yes, with the total, level cells and word shown from frame 0 | sequencer, WAAPI (scaleX from the segment's start) | `score-segment` 120, `score-stagger` 50; ease-out | input skips; closing the dialog destroys the sequence | final state | contract, frames | C12.4 |
| 5 | Ring focus band | pointer on a ring label | connection | occasional | yes | CSS transition (opacity) on each band, now an annulus | `ring-focus` 180, `ring-release` 120 | transitions retarget | instant | css, frames | C12.4 |
| 6 | Inspector drawer (below 1024; at 1024 the inspector takes the side column, E02, G7) | pointer selection | spatial: comes in from its edge | tens per session | yes | one Web Animation on mount (ADR-0049) | `panel` 220, `ease-drawer`; leaves at once | transitions retarget | `reduced-fade` | frames | C12.4 |
| 7 | Press scale | pointer press on buttons, chips, segments, tabs, sort headers, rows | feedback | tens per session | yes (exists; audit) | CSS `:active` | `press` 120, `press-release` 160, `press-scale` 0.97 | CSS retargets | colour only | css | C12.4 |
| 8 | Hover | fine pointer | feedback | tens per session | colour only (exists) | CSS | `hover` 150 | CSS | same | css | C12.7 |
| 9 | Tooltip, popover, dialog, toast | open and close | spatial | occasional | yes (exists; audit) | CSS `@starting-style`, Svelte `rise` | `tooltip`, `popover`, `dialog`, `toast`, `exit` | CSS retargets; a neighbour tooltip shows at once | `reduced-fade` without scale | css, frames | C12.7 |
| 10 | Copy confirmation | click on Copy (explorer, site) | feedback | occasional | yes | CSS opacity crossfade, no blur | `copy` 160, `copy-hold` 1600 | a second click restarts the hold | colour only | css | C12.4 |
| 11 | Theme change | pointer on Day · Night | prevents a jarring change | rare | yes, where `document.startViewTransition` exists; never in the demo embed | view transition (opacity) | `theme` 160 | a second click ends the first | instant | frames | C12.4 |
| 12 | Home: scroll narrative | the scroll position; progress is 0, 50 and 100 % with step 1, 2 or 3's plot centred | order, then cause | while scrolling | yes, at 1024 px and wider when the plot fits the viewport height | GSAP core timeline (`site/src/motion/narrative.ts`) set from scroll position; sticky stage copied from the static plots of steps 2 and 3; layers read by `data-sound` and `data-leg-*` (ADR-0051) | `scroll-step` per ring, `course-dim`, `course-leg`, in-out and out; each state holds over the 20 % nearest its step | none needed: the stage follows the position, so a jump, an anchor, a restored scroll or scrolling back shows that position's state | the static sections, unchanged (also without JS, under 1024 px, in a short viewport and in print) | frames (pixel-exact against steps 1–3), trace | C12.5 |
| 13 | Home: review demo | the figure is on screen | explanation | while on screen | yes; a filmed loop, not code (ADR-0050) | Stageshow scene (`site/src/demos/review`, React, dev only) filmed by `film-review.mjs` into VP9 WebM; `scripts/review-film.ts` inserts it | the scene's own timing, filmed at 30 fps | pauses off screen and in a hidden tab; follows the theme and width | the still (the scene's poster); the film is never inserted | frames (film gate), shots | C12.6 |
| 14 | Spinner | loading | state | rare | yes (exists) | CSS, linear | `spinner` 720 | n/a | a slower turn, `spinner` × 2.5 = 1800 (C12.7 review) | css | n/a |

**Stageshow content:** each demo is labelled a demo. Its content comes from a real report of a generated fixture repository, the way the C11 samples are made (honest-impact 12). Nothing in it is invented.

**Evidence before judging:**
- C12.2 adds the frame harness and the C10 shots follow-up: a selection with its course line, ring focus, the Key, and the page states.
- Shots run with reduced motion on, so the animated rows are judged from frames and traces, not from shots.

## What each animated order and number comes from (C12.7)

Every animation that shows an order or a number reads it from report.json; none computes one of its own.

| # | Animation | Order or number it shows | Report field |
|---|---|---|---|
| 1 | Sounding | the order the rings appear: hop count, ring 0 first | `affected[].hops`; ring 0 is the Python files in `changed[]` |
| 1 | Sounding | each ring's count, shown with its marks | the number of `affected[]` records with that `hops` (ring 0: `changed[]` Python files); aggregated sectors count the same records by package (`graph.nodes[]`) |
| 2 | Course line | the legs and their order, from the change outward | `affected[].why` (the why-path, importer to imported); a test's `tests[].why` |
| 2 | Course line | each leg's line style | the basis of the leg's edge in `graph.edges` (the tuple's fourth item; the strongest when there are several), found by importer and imported through `graph.nodes[].path`; the inspector's path basis is `affected[].why_basis` |
| 3 | Leg badges and rows | the hop number on each leg, file:line | the leg's position in `affected[].why`; the first import line of that `graph.edges` tuple (its sixth item) |
| 4 | Score assembly | the order the segments fill: largest contribution first, ties in RISK_MODEL order | `risk.factors[].points` (zero-point factors draw no segment) |
| 4 | Score assembly | each segment's length, the marker and the floor's lift | `risk.factors[].points`, `risk.score`; the lift from their sum to `risk.score` when a floor applies (`risk.floors[]`, `risk.pre_floor`) |
| 5 | Ring focus | which band comes forward | the ring's hop count (`affected[].hops`); counts do not change |
| 12 | Home narrative | ring order, then the course | the home page's sample report: `affected[].hops`, then `affected[].why` of the first module by path at the greatest `hops` (site/src/data/home.ts) |
| 13 | Review film | the comment's numbers and the path drawn | a real report of a generated fixture repository, filmed (ADR-0050); labelled a demo with made-up content |

The other rows (drawer, presses, hover, tooltip, popover, dialog, toast, copy, theme, spinner) show no number and no order.

## We will not animate

| Element | Why not |
|---|---|
| Roving focus; arrow keys on the plot, list and tabs | keyboard, high frequency |
| Enter or Space selection, ring focus by Enter, Escape, a screen reader's click | keyboard action (ADR-0048): the same end state, at once |
| Tab underline and tab panel crossfade | navigation activated by arrows (APG); tens per session |
| Plot · List switch | storyboard rule: a view switch is navigation |
| Filter chips (marks fading, count swap) | the plot is laid out again, so marks would jump while others fade; counts are numbers as text |
| Sort reorder (FLIP) | people are reading the table, and moving rows delay reading; windowed rows make the measurement partial |
| Opening an aggregated sector | cut at C10 (PROGRESS Cuts) |
| Search typing and its dimming | every keystroke |
| Hover on nodes and rows beyond colour | tens per minute, on data being read |
| List scrolling, window refill | high frequency, data |
| Any number shown as text (score, counts, hops) | nothing counts up, rolls or is held back |
| Findings "show all", test groups, banners, page states | reading content; nothing moves under the pointer |
| Site hero, docs pages, docs navigation | reading; first screen |
| The Markdown comment, print | static by nature |
| README animation | cut at C7 |
