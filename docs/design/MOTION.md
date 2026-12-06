# Motion

The motion language of the explorer and the site. Values come from the CD1.3 storyboards (handoff §5), as amended by ADR-0048, and live in `web/src/styles/tokens.css`; the code is in `web/src/motion/`. ADR-0013, ADR-0040 and ADR-0048 settle the tools. What moves in C12, row by row, is in [MOTION_PLAN.md](MOTION_PLAN.md).

## What motion is for

Motion shows **order, cause and connection**: which module the change reaches first, that a click caused the course line, that a popover came from its trigger. It never decorates, never celebrates and never carries information alone: every state that motion leads to is also drawn when motion is off.

## Tokens

| Token | ms | Curve | Used for |
|---|---|---|---|
| `press` / `press-release` | 120 / 160 | `--ease-out` | press scale `--press-scale` (0.97) on buttons and chips |
| `hover` | 150 | `--ease-hover` (`ease`) | colour, background and border colour only |
| `tooltip` / `tooltip-exit` / `tooltip-delay` | 140 / 100 / 400 | ease-out | tooltip in after a 400 ms rest, out faster |
| `popover`, `dialog`, `panel` | 180, 220, 220 | ease-out; panel `--ease-drawer` | surfaces entering |
| `exit` | 140 | ease-out | any surface leaving |
| `toast` / `toast-exit` / `toast-hold` | 240 / 180 / 4000 | ease-out | toast in and out at the same edge; hold paused on hover, focus or a hidden page |
| `sounding-ring`, `sounding-spread` | 120, 360 (480 in all, whatever the number of rings) | ease-out | the sounding, ADR-0048 |
| `course-dim`, `course-leg`, `course-detail` (`course-cap` 500) | 160, 90 a leg, 120 | `--ease-in-out` as one stroke over the whole path, each leg timed by its length (ADR-0052); badges and rows ease-out | storyboard 2 |
| `score-segment`, `score-stagger` | 120, 50 apart | ease-out | storyboard 3 |
| `ring-focus` / `ring-release`, `filter`, `count-swap` | 180 / 120, 140, 80 | ease-out | storyboard 4 |
| `sector-open` / `sector-close` | 280 / 200 | in-out | storyboard 5 |
| `theme`, `tab`, `tab-panel`, `copy`, `sort`, `scroll-step` | 160, 180, 120, 160, 200, 280 | as listed in §5 | storyboards 6–8 |
| `reduced-fade`, `reduced-crossfade` | 100, 120 | ease-out | what replaces movement under reduced motion |

Curves: **ease-out** for anything entering, leaving or answering the user; **in-out** for something already on screen moving from A to B; **ease** for colour. Never ease-in. Exits are faster than entrances. UI motion stays under 300 ms; the toast, the 480 ms sounding (fixed for every report, ADR-0048) and the 500 ms course-line cap are the only longer ones.

## What moves

- Only **transform, opacity and stroke-dashoffset** move. Colour, background, border colour and an SVG mark's stroke colour may cross-fade on a state change (the hover token; storyboard 2's dim to ink4). `overlay` and `display` only switch (`allow-discrete`) so an exit can finish. Nothing animates layout, size, clip-path, filter or a shadow. `tests/motion-rules.test.ts` scans every stylesheet.
- A **line draws** by stroke-dashoffset over its measured length. A dashed or dotted line keeps its pattern: a solid copy of the path sits in a `<mask>`, the mask path draws, and the patterned line shows through it. The basis encoding never changes while a line draws. (The handoff said "clip reveal"; this replaces it.)
- **Hover effects apply to fine pointers only:** `@media (hover: hover) and (pointer: fine)`.

## Never animated

Anything a keyboard starts: Enter, Space, arrows, Escape, "/", and a screen reader's synthetic click. Only a `pointerdown` on the same target before its `click` animates; otherwise the end state shows at once (ADR-0048). Roving focus; the Plot · List switch; tab underlines and panels; sort reorders; filter changes; typing in search; hover over nodes and rows (colour only); scrolling the list; the theme toggle by shortcut; the Markdown comment; **any number shown as text** (nothing counts up or rolls). The number stepper is for geometry (a radius, an angle, a segment length), never for text.

## Enter and exit

- Surfaces enter from where they belong: popovers and tooltips grow from the side facing their trigger, dialogs from their centre, toasts rise by their own height from the bottom edge and leave the same way. They start at `--press-scale` and opacity 0, never from nothing.
- Exits use the `exit` (or the surface's `-exit`) token: faster than the entrance.
- A tooltip whose neighbour just closed shows at once, with no motion.

## Interruption

- **CSS transitions** retarget from where they are, so a quickly reopened popover never jumps.
- **The sequencer** is interruptible at every point: `interrupt()` holds the frame shown now; a later `play()` or `reverse()` continues from there; `skip()` jumps to the end of the current direction and completes; `reverse(2)` plays back at double speed (deselect retracts outermost first at half the time). Completion fires once per arrival, never for a run that was overtaken, and never after `destroy()`.

## Reduced motion

Under `prefers-reduced-motion: reduce` nothing moves. State changes are instant (`base.css`); surfaces marked `data-motion="fade"` keep a `reduced-fade` opacity fade without their scale; Svelte transitions become the same fade; a sequence jumps to its end state and still reports completion (asynchronously, as it does with motion), so code that waits on it behaves the same. `reducedMotion.current` is reactive.

## Which tool does which job

| Job | Tool |
|---|---|
| State changes on controls: press, hover, focus, selected, open and closed surfaces | CSS transitions, with `@starting-style` for native popovers and dialogs |
| An element entering or leaving the DOM | Svelte `in:` / `out:` with `fade`, `rise`, `grow`, `drawStroke` from `motion/transitions.ts` |
| Anything ordered across several elements | the sequencer (`motion/sequencer.ts`): the Web Animations engine in the explorer, a GSAP timeline engine on the site (ADR-0040) |
| A number between two real values (geometry) | `stepNumber` / `interpolateNumber` with Svelte's `Tween` |

Nothing else: no keyframe libraries, no JavaScript per-frame loops of our own, no scroll-jacking. All three tools read the same tokens: CSS through the custom properties, the rest through `motion/tokens.ts`, which reads those properties at run time.

## Cost

GSAP core with its timeline is 91,674 B minified (29,894 B gzip) in a Vite 8.3.8 build of gsap 3.15.1. It would take the explorer's JS from 192,606 to 284,280 B against ADR-0045's 222,000 B budget, so it stays on the site, loaded by the home page only. ScrollTrigger (+56,303 B, +18,700 B gzip) and Flip (+30,908 B, +9,267 B gzip) load nowhere (ADR-0048). The motion module is 5,552 B minified with Svelte external. Measured 2026-12-06.
