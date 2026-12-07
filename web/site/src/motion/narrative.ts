// The home page's narrative (C12.5, ADR-0051, MOTION_PLAN row 12, storyboard 8). The three
// numbered steps keep their static plots, which Astro rendered; this module only enhances them.
// A stage, cloned from the static drawings of step 2 (the rings) and step 3 (the course line),
// sticks at the viewport's centre beside the steps, and a paused GSAP timeline is set from the
// scroll position: step 1 shows the change only, step 2's rings fill in hop by hop, step 3's
// course line draws leg by leg. Nothing plays on its own and the scroll is never taken over.
//
// Progress is 0 when step 1's plot is centred in the viewport, 0.5 at step 2's and 1 at step 3's,
// and each state holds near its step (HOLD), so a centred step shows exactly its static plot. The
// stage starts and ends where plots 1 and 3 are drawn, so the pin's start and end move nothing.
import { gsap } from 'gsap';
import { place, strokeLength, type Step } from '$web/motion/sequencer';
import { timelineOf } from './gsap-engine';
import { SCRUB_MEDIA } from './scrub-media';

/** Share of the way between two steps' centres over which nothing changes, at each end. */
export const HOLD = 0.2;
/** The class that hides the static drawings under the stage (index.astro). */
export const SCRUBBING = 'scrubbing';
/** Space kept above and below the pinned stage; less viewport than that and the page stays static. */
const MARGIN = 16;

/** Progress at a viewport centre `y`, from the three plots' centres, all in page coordinates. */
export function progressAt(y: number, centres: readonly [number, number, number]): number {
  const [a, b, c] = centres;
  if (y <= a) return 0;
  if (y >= c) return 1;
  return y < b ? (0.5 * (y - a)) / (b - a) : 0.5 + (0.5 * (y - b)) / (c - b);
}

/** Timeline time for a progress: the rings play between steps 1 and 2 (to `split`), the course
 *  between steps 2 and 3 (to `total`), each over the middle of its stretch. */
export function timeAt(progress: number, split: number, total: number): number {
  const ease = (u: number) => Math.min(1, Math.max(0, (u - HOLD) / (1 - 2 * HOLD)));
  return progress <= 0.5
    ? ease(progress / 0.5) * split
    : split + ease((progress - 0.5) / 0.5) * (total - split);
}

/** The layers of ring k that the static step 1 hides (PlotFigure's `centre`): its band and rule,
 *  its label and count, its marks and their names (not ring 0's, the change), its aggregates, and with
 *  the last ring the sector ticks and labels and the "Not analysed" place. The disc, the caption
 *  and the neatline stay (S01). */
export function ringLayers(root: ParentNode, ring: number): Element[] {
  const at = `[data-sound="${ring}"]`;
  const selectors = [
    `.bands > .band${at}`,
    `.bands > g${at}`,
    `.sectors${at}`,
    `.aggregates > g${at}`,
    `.ring-labels ${at}`,
    ...(ring > 0 ? [`.marks > g${at}`, `.mark-names > g${at}`, `.bands > .rule${at}`] : []),
    // The sector labels carry the last ring's number; the place comes in with them.
    ...(root.querySelector(`.sectors${at}`) ? ['.place'] : []),
  ];
  return [...root.querySelectorAll(selectors.join(', '))];
}

/** Every ring that appears, in hop order (the engine's breadth-first order). */
export function ringsOf(root: ParentNode): number[] {
  const rings = new Set<number>();
  for (const el of root.querySelectorAll('.bands > .band[data-sound]')) {
    rings.add(Number(el.getAttribute('data-sound')));
  }
  return [0, ...[...rings].filter((r) => r > 0).sort((a, b) => a - b)];
}

/** The course line's legs from the change outward: each leg's mask lines (both drawing sizes)
 *  and its badge and label. */
export function legsOf(root: ParentNode): { reveals: Element[]; details: Element[] }[] {
  const order: string[] = [];
  for (const el of root.querySelectorAll('[data-leg-reveal]')) {
    const leg = el.getAttribute('data-leg-reveal') ?? '';
    if (!order.includes(leg)) order.push(leg);
  }
  const all = (attribute: string, leg: string) =>
    [...root.querySelectorAll(`[${attribute}]`)].filter((el) => el.getAttribute(attribute) === leg);
  return order.map((leg) => ({
    reveals: all('data-leg-reveal', leg),
    details: all('data-leg-detail', leg),
  }));
}

/** A plot's top-level layers, split into those that differ between the rings and the course
 *  states (the marks and aggregates, dimmed by the selection) and those that are the same. */
function layers(root: ParentNode): { differ: Element[]; same: Element[] } {
  const top = [...root.querySelectorAll('svg.plot > :not(title, desc, defs)')];
  const differs = (el: Element) =>
    el.classList.contains('marks') || el.classList.contains('aggregates');
  return { differ: top.filter(differs), same: top.filter((el) => !differs(el)) };
}

export interface Narrative {
  timeline: gsap.core.Timeline;
  /** Where the rings end and the course begins, and the whole length, in seconds. */
  split: number;
  total: number;
}

/** The timeline over two stage layers: `rings` (step 2's drawings) and `course` (step 3's). */
export function buildNarrative(rings: ParentNode, course: ParentNode): Narrative {
  const groups = ringsOf(rings)
    .map((ring) => ringLayers(rings, ring))
    .filter((g) => g.length > 0);
  const legs = legsOf(course);
  const selection = [...course.querySelectorAll('[aria-pressed="true"] .select-ring')];
  const ringSteps: Step[] = [
    {
      targets: groups,
      from: { opacity: 0 },
      to: { opacity: 1 },
      duration: 'scroll-step',
      easing: 'out',
      stagger: 'scroll-step',
    },
  ];
  const ringsLength = place(ringSteps).total;
  const a = layers(rings);
  const b = layers(course);
  // The course: the selection's dimming cross-fades (step 3's marks over step 2's), then each
  // leg draws with its badge and label, the selection ring with the first. Curves as MOTION.md
  // and the explorer: the rings enter on ease-out, the path is one in-out stroke (ADR-0052), and
  // each badge and label fades in on ease-out with its leg.
  const dim: Step = {
    targets: [b.differ],
    from: { opacity: 0 },
    to: { opacity: 1 },
    duration: 'course-dim',
    easing: 'in-out',
  };
  const courseSteps: Step[] = [
    dim,
    {
      targets: legs.map((leg) => leg.reveals),
      from: { draw: 0 },
      to: { draw: 1 },
      duration: 'course-leg',
      easing: 'in-out',
      stagger: 'course-leg',
      // One stroke, legs timed by length, as the explorer draws it (ADR-0052).
      stroke: legs.map((leg) => (leg.reveals[0] ? strokeLength(leg.reveals[0]) : 0)),
    },
    {
      targets: legs.map((leg, i) => (i === 0 ? [...leg.details, ...selection] : leg.details)),
      from: { opacity: 0 },
      to: { opacity: 1 },
      duration: 'course-leg',
      easing: 'out',
      stagger: 'course-leg',
      with: true,
      alongStroke: true,
    },
  ];
  const coursePlaced = place(courseSteps);
  const placed = [
    ...place(ringSteps).placed,
    ...coursePlaced.placed.map((p) => ({ ...p, start: p.start + ringsLength })),
  ];
  const totalMs = ringsLength + coursePlaced.total;
  // Step 3's identical layers start hidden and replace step 2's at the split, which shows no
  // change; step 2's marks go once step 3's cover them.
  gsap.set(b.same, { opacity: 0 });
  const timeline = timelineOf(placed, totalMs);
  const split = ringsLength / 1000;
  // Just past the split, so 50 % is step 2's own layers.
  const swap = split + 0.001;
  timeline.set(b.same, { opacity: 1 }, swap);
  timeline.set(a.same, { opacity: 0 }, swap);
  timeline.set(a.differ, { opacity: 0 }, (ringsLength + place([dim]).total) / 1000);
  return { timeline, split, total: totalMs / 1000 };
}

/** A drawing's copy for the stage: ids get a suffix and every reference follows, so the copy's
 *  masks and patterns are its own. */
export function cloneDrawing(drawing: Element, suffix: string): Element {
  const copy = drawing.cloneNode(true) as Element;
  const ids = new Set<string>();
  for (const el of copy.querySelectorAll('[id]')) {
    ids.add(el.id);
    el.id = `${el.id}${suffix}`;
  }
  const refs = ['mask', 'fill', 'stroke', 'clip-path', 'aria-labelledby', 'aria-describedby'];
  for (const el of copy.querySelectorAll('*')) {
    for (const name of refs) {
      const value = el.getAttribute(name);
      if (value === null) continue;
      const next = value
        .replace(/url\(#([^)]+)\)/g, (m, id: string) => (ids.has(id) ? `url(#${id}${suffix})` : m))
        .split(' ')
        .map((token) => (ids.has(token) ? `${token}${suffix}` : token))
        .join(' ');
      el.setAttribute(name, next);
    }
  }
  return copy;
}

/** What the effect needs from the browser and the reader; otherwise the page stays static. */
export function canScrub(win: Window): boolean {
  // Read off the window by name: an old browser may lack either, which the types cannot say.
  const css = Reflect.get(win, 'CSS') as typeof CSS | undefined;
  const supports = css?.supports?.('position', 'sticky') ?? false;
  const measures = typeof Reflect.get(win, 'SVGGeometryElement') === 'function';
  return (
    supports &&
    measures &&
    typeof win.requestAnimationFrame === 'function' &&
    win.matchMedia(SCRUB_MEDIA).matches
  );
}

/** The visible drawing of a figure (PlotFigure shows one of two by a container query). */
function shown(figure: Element): Element | undefined {
  return [...figure.querySelectorAll(':scope > .drawing')].find(
    (d) => d.getBoundingClientRect().height > 0,
  );
}

/** Starts the narrative on `root` (the element around the three steps); returns its clean-up. */
export function startNarrative(root: HTMLElement, track: HTMLElement): () => void {
  const win = root.ownerDocument.defaultView;
  const stage = track.querySelector<HTMLElement>('.stage');
  const figures = [...root.querySelectorAll('.step .plot-figure')];
  if (!win || !stage || figures.length !== 3) return () => {};
  const [, ringsFigure, courseFigure] = figures as [Element, Element, Element];
  let narrative: Narrative | undefined;
  let frame = 0;
  let ended = false;
  const idle = typeof win.requestIdleCallback === 'function';
  let ready = !idle;

  const layer = (figure: Element, name: string) => {
    const el = root.ownerDocument.createElement('div');
    el.className = `layer ${name}`;
    for (const d of figure.querySelectorAll(':scope > .drawing'))
      el.append(cloneDrawing(d, `-${name}`));
    return el;
  };

  // Copying the plots and placing every tween ran as one 96 ms task at 4x CPU slowdown (C12.7
  // trace), so each runs in its own idle period after hydration: the copies in the first, the
  // timeline in the second. A scroll frame before the second shows the static page.
  let copies: { rings: Element; course: Element } | undefined;
  const copy = () => {
    if (!copies) {
      copies = { rings: layer(ringsFigure, 'rings'), course: layer(courseFigure, 'course') };
      stage.replaceChildren(copies.rings, copies.course);
    }
    return copies;
  };
  const build = (): Narrative => {
    const { rings, course } = copy();
    return buildNarrative(rings, course);
  };

  const stop = () => {
    root.classList.remove(SCRUBBING);
    track.removeAttribute('style');
    track.removeAttribute('data-progress');
    narrative?.timeline.kill();
    narrative = undefined;
    copies = undefined;
    stage.replaceChildren();
    stage.removeAttribute('style');
  };

  // Measured inside the frame, never cached: a web font or a reflow above moves the plots.
  const update = () => {
    frame = 0;
    // Until the idle build, the page stays as Astro rendered it.
    if (ended || (!narrative && !ready)) return;
    const rects = figures.flatMap((f) => shown(f)?.getBoundingClientRect() ?? []);
    const height = rects[0]?.height ?? 0;
    if (rects.length !== 3 || !canScrub(win) || win.innerHeight < height + 2 * MARGIN) {
      stop();
      return;
    }
    narrative ??= build();
    const box = root.getBoundingClientRect();
    const figure = ringsFigure.getBoundingClientRect();
    const [first, second, third] = rects as [DOMRect, DOMRect, DOMRect];
    Object.assign(track.style, {
      top: `${first.top - box.top}px`,
      height: `${third.bottom - first.top}px`,
      left: `${figure.left - box.left}px`,
      width: `${figure.width}px`,
    });
    stage.style.top = `${(win.innerHeight - height) / 2}px`;
    const mid = (r: DOMRect) => r.top + r.height / 2;
    const p = progressAt(win.innerHeight / 2, [mid(first), mid(second), mid(third)]);
    const { timeline, split, total } = narrative;
    timeline.progress(total > 0 ? timeAt(p, split, total) / total : 1, true);
    track.dataset['progress'] = p.toFixed(3);
    // Hidden only once the stage shows the same state, and only while it does.
    root.classList.add(SCRUBBING);
  };

  const schedule = () => {
    if (!frame) frame = win.requestAnimationFrame(update);
  };
  const media = win.matchMedia(SCRUB_MEDIA);
  const resize = new win.ResizeObserver(schedule);
  resize.observe(root);
  win.addEventListener('scroll', schedule, { passive: true });
  win.addEventListener('resize', schedule);
  media.addEventListener('change', schedule);
  void root.ownerDocument.fonts?.ready.then(schedule);
  const placeTimeline = () => {
    ready = true;
    if (!ended && canScrub(win)) narrative ??= build();
    schedule();
  };
  let waiting = 0;
  const prepare = () => {
    if (ended) return;
    if (!canScrub(win)) {
      placeTimeline();
      return;
    }
    copy();
    waiting = win.requestIdleCallback(placeTimeline, { timeout: 500 });
  };
  if (idle) waiting = win.requestIdleCallback(prepare, { timeout: 500 });
  else schedule();

  return () => {
    ended = true;
    if (idle) win.cancelIdleCallback(waiting);
    if (frame) win.cancelAnimationFrame(frame);
    frame = 0;
    resize.disconnect();
    win.removeEventListener('scroll', schedule);
    win.removeEventListener('resize', schedule);
    media.removeEventListener('change', schedule);
    stop();
  };
}
