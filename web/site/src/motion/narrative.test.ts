// The home page's narrative (C12.5, ADR-0051) on the real home sample's plots: progress follows
// the three plots' centres with holds, the rings state at 0 hides exactly what the static step 1
// hides, the states at 0, 50 and 100 % are steps 1, 2 and 3, scrolling back rewinds, and the
// island's clean-up removes everything it added.
import { readFileSync } from 'node:fs';
import { render } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Plot from '$web/plot/Plot.svelte';
import { easing } from '$web/motion/tokens';
import { setMedia } from '../../../tests/support/browser';
import { loadMotionTokens } from '../../../tests/support/motion-tokens';
import { home, type PlotState } from '../data/home';
import {
  buildNarrative,
  cloneDrawing,
  HOLD,
  legsOf,
  progressAt,
  ringLayers,
  ringsOf,
  SCRUBBING,
  startNarrative,
  timeAt,
} from './narrative';
import { SCRUB_MEDIA } from './scrub-media';

let unload: () => void;
beforeEach(() => (unload = loadMotionTokens()));
afterEach(() => {
  unload();
  document.body.replaceChildren();
});

/** One drawing per size, as PlotFigure renders them. */
function figure(state: PlotState): HTMLElement {
  const fig = document.createElement('figure');
  fig.className = 'plot-figure';
  for (const size of ['wide', 'narrow'] as const) {
    const d = document.createElement('div');
    d.className = `drawing ${size}`;
    const { layout, course, selected } = state[size];
    render(Plot, {
      target: d,
      props: { layout, course, selected, changedCount: home.changedPython, notAnalysed: 0 },
    });
    fig.append(d);
  }
  document.body.append(fig);
  return fig;
}

/** PlotFigure's `centre` rule: what the static step 1 hides. */
const CENTRE = [
  '.band',
  '.tick',
  '.sectors',
  '.aggregates',
  '.ring-labels',
  '.course-lines',
  '.course-labels',
  ".marks .mark:not([data-ring='0'])",
  // Names are their own layer (G7 round 11); step 1 shows none but the change's.
  ".mark-names > g:not([data-sound='0'])",
  // S01's step 1 is the disc alone: no ring rules beyond it, no "Not analysed" place (G7).
  ".rule:not([data-sound='0'])",
  '.place',
];

const opacity = (el: Element) => (el as HTMLElement).style.opacity;
/** Seen: no ancestor up to the layer is at opacity 0. */
function seen(el: Element, top: Element): boolean {
  for (let at: Element | null = el; at && at !== top; at = at.parentElement) {
    if (opacity(at) === '0') return false;
  }
  return true;
}
const leaves = (root: Element) =>
  [...root.querySelectorAll('svg.plot *')].filter(
    (el) =>
      el.children.length === 0 && el.tagName !== 'g' && !el.closest('defs, title, desc, mask'),
  );

describe('progress', () => {
  const centres = [100, 400, 1000] as const;

  it('is 0, 0.5 and 1 at the three centres, clamped outside, and never goes back', () => {
    expect(progressAt(0, centres)).toBe(0);
    expect(progressAt(100, centres)).toBe(0);
    expect(progressAt(400, centres)).toBe(0.5);
    expect(progressAt(1000, centres)).toBe(1);
    expect(progressAt(5000, centres)).toBe(1);
    let last = 0;
    for (let y = 0; y <= 1100; y += 7) {
      const p = progressAt(y, centres);
      expect(p).toBeGreaterThanOrEqual(last);
      last = p;
    }
  });

  it('holds each state near its step and plays the rings, then the course, between them', () => {
    const [split, total] = [1.2, 2];
    expect(timeAt(0, split, total)).toBe(0);
    expect(timeAt(HOLD / 2 - 0.01, split, total)).toBe(0);
    expect(timeAt(0.5 - HOLD / 2 + 0.01, split, total)).toBe(split);
    expect(timeAt(0.5, split, total)).toBe(split);
    expect(timeAt(0.5 + HOLD / 2 - 0.01, split, total)).toBe(split);
    expect(timeAt(1 - HOLD / 2 + 0.01, split, total)).toBe(total);
    expect(timeAt(1, split, total)).toBe(total);
  });
});

describe('the stage', () => {
  it('starts on exactly what the static step 1 shows', () => {
    const source = readFileSync('site/src/components/PlotFigure.astro', 'utf8');
    for (const selector of [...CENTRE.slice(0, 5), ...CENTRE.slice(-2)])
      expect(source).toContain(selector);
    const rings = figure(home.plots.rings);
    const course = figure(home.plots.course);
    buildNarrative(rings, course);
    for (const leaf of leaves(rings)) {
      const hiddenStatically = leaf.closest(CENTRE.join(', ')) !== null;
      expect(seen(leaf, rings), leaf.outerHTML.slice(0, 80)).toBe(!hiddenStatically);
    }
    for (const leaf of leaves(course)) expect(seen(leaf, course)).toBe(false);
  });

  it('fills the rings in hop order, then shows step 3 whole, and rewinds', () => {
    const rings = figure(home.plots.rings);
    const course = figure(home.plots.course);
    const { timeline, split, total } = buildNarrative(rings, course);
    const look = () =>
      [...leaves(rings), ...leaves(course)].map((l) => seen(l, l.closest('.plot-figure') ?? l));
    const atStart = look();
    const order = ringsOf(rings);
    expect(order).toEqual([0, ...home.byHop.map((h) => h.hops)]);
    // Halfway through the rings, an inner ring is in and the outermost is not.
    const last = order[order.length - 1] ?? 0;
    timeline.progress(split / 2 / total, true);
    expect(ringLayers(rings, 1).every((el) => Number(opacity(el)) > 0)).toBe(true);
    expect(ringLayers(rings, last).every((el) => opacity(el) === '0')).toBe(true);
    // 50 %: step 2, all of the rings plot and nothing of the course.
    timeline.progress(split / total, true);
    for (const leaf of leaves(rings)) expect(seen(leaf, rings)).toBe(true);
    for (const leaf of leaves(course)) expect(seen(leaf, course)).toBe(false);
    // 100 %: step 3 alone, every leg drawn.
    timeline.progress(1, true);
    for (const leaf of leaves(rings)) expect(seen(leaf, rings)).toBe(false);
    for (const leaf of leaves(course)) expect(seen(leaf, course)).toBe(true);
    for (const reveal of course.querySelectorAll('[data-leg-reveal]')) {
      expect(Number.parseFloat((reveal as SVGElement).style.strokeDashoffset)).toBe(0);
    }
    // Scrolling back rewinds to the same sheet.
    timeline.progress(0.4, true);
    timeline.progress(0, true);
    expect(look()).toEqual(atStart);
    timeline.kill();
  });

  it('draws the legs from the change outward, both sizes together', () => {
    const course = figure(home.plots.course);
    const legs = legsOf(course);
    expect(legs.map((l) => l.reveals.length)).toEqual(legs.map(() => 2));
    expect(legs).toHaveLength(home.selected.hops);
    expect(legs.map((l) => l.reveals[0]?.getAttribute('data-leg-reveal'))).toEqual(
      home.plots.course.wide.course.map((leg) => leg.to),
    );
  });

  it('enters the rings on ease-out and draws the course as one in-out stroke (C12.7, ADR-0052)', () => {
    const rings = figure(home.plots.rings);
    const course = figure(home.plots.course);
    const { timeline } = buildNarrative(rings, course);
    const at = (target: Element) =>
      timeline
        .getChildren(true, true, false)
        .filter((t) => (t as gsap.core.Tween).targets().includes(target))
        .map((t) => {
          const ease = (t as gsap.core.Tween).vars.ease;
          return typeof ease === 'function' ? ease(0.25) : NaN;
        });
    const ring = ringLayers(rings, 1)[0];
    const reveal = legsOf(course)[0]?.reveals[0];
    if (!ring || !reveal) throw new Error('no ring or leg');
    for (const v of at(ring)) expect(v).toBeCloseTo(easing('out').fn(0.25), 6);
    // The legs are one in-out stroke (ADR-0052): over the whole path, in time, the drawn share
    // follows easing('in-out'). The first leg's own curve is its stretch of that stroke.
    const legTweens = legsOf(course).map(
      (leg) =>
        timeline
          .getChildren(true, true, false)
          .find((t) =>
            (t as gsap.core.Tween).targets().includes(leg.reveals[0] as Element),
          ) as gsap.core.Tween,
    );
    const lengths = legsOf(course).map(
      (leg) => (leg.reveals[0] as SVGGeometryElement).getTotalLength?.() ?? 1,
    );
    const first = legTweens[0];
    const second = legTweens[1];
    if (first && second) {
      const span =
        legTweens.reduce((end, t) => Math.max(end, t.startTime() + t.duration()), 0) -
        first.startTime();
      const share = (lengths[0] ?? 0) / lengths.reduce((a, b) => a + (b ?? 0), 0);
      expect(easing('in-out').fn((second.startTime() - first.startTime()) / span)).toBeCloseTo(
        share,
        2,
      );
    }
    expect(at(ring).length).toBeGreaterThan(0);
    expect(at(reveal).length).toBeGreaterThan(0);
    expect(at(reveal).every((v) => v >= 0 && v <= 1)).toBe(true);
    timeline.kill();
  });

  it('copies a drawing with its own ids and references', () => {
    const fig = figure(home.plots.course);
    const drawing = fig.querySelector('.drawing') ?? fig;
    const copy = cloneDrawing(drawing, '-x');
    const before = new Set([...document.querySelectorAll('[id]')].map((el) => el.id));
    const ids = new Set([...copy.querySelectorAll('[id]')].map((el) => el.id));
    expect(ids.size).toBeGreaterThan(0);
    for (const id of ids) expect(before.has(id)).toBe(false);
    for (const el of copy.querySelectorAll('[mask], [fill^="url"]')) {
      const ref = /url\(#([^)]+)\)/.exec(el.getAttribute('mask') ?? el.getAttribute('fill') ?? '');
      if (ref) expect(ids.has(ref[1] ?? '')).toBe(true);
    }
  });
});

/** The three steps, the stage and a stubbed browser; the frames run when the test says. */
function island() {
  const root = document.createElement('div');
  root.className = 'narrative';
  document.body.append(root);
  for (const state of [home.plots.rings, home.plots.rings, home.plots.course]) {
    const step = document.createElement('section');
    step.className = 'step';
    step.append(figure(state));
    root.append(step);
  }
  const track = document.createElement('div');
  track.innerHTML = '<div class="stage"></div>';
  root.append(track);
  const frames: FrameRequestCallback[] = [];
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((fn) => frames.push(fn));
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal('SVGGeometryElement', function SVGGeometryElement() {});
  vi.stubGlobal('CSS', { supports: () => true });
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    const narrow = this.classList.contains('narrow');
    return {
      top: 0,
      bottom: narrow ? 0 : 600,
      left: 0,
      width: 600,
      height: narrow ? 0 : 600,
    } as DOMRect;
  });
  return { root, track, frames };
}

describe('the island', () => {
  it('builds the stage, hides the static drawings only while it shows, and cleans up', () => {
    const { root, track, frames } = island();
    const removed = vi.spyOn(window, 'removeEventListener');
    setMedia(SCRUB_MEDIA, true);
    const stop = startNarrative(root, track);
    frames.splice(0).forEach((fn) => fn(0));
    expect(root.classList.contains(SCRUBBING)).toBe(true);
    expect(track.querySelectorAll('.stage > .layer')).toHaveLength(2);
    // Reduced motion turns on: the page goes back to static.
    setMedia(SCRUB_MEDIA, false);
    frames.splice(0).forEach((fn) => fn(0));
    expect(root.classList.contains(SCRUBBING)).toBe(false);
    expect(track.querySelector('.stage')?.children).toHaveLength(0);
    setMedia(SCRUB_MEDIA, true);
    frames.splice(0).forEach((fn) => fn(0));
    expect(root.classList.contains(SCRUBBING)).toBe(true);
    stop();
    expect(root.classList.contains(SCRUBBING)).toBe(false);
    expect(track.querySelector('.stage')?.children).toHaveLength(0);
    expect(removed.mock.calls.map((c) => c[0])).toEqual(
      expect.arrayContaining(['scroll', 'resize']),
    );
    // Nothing it added is left on the page: the copies went, the static plots were never styled.
    expect(root.querySelectorAll('[style]')).toHaveLength(0);
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    setMedia(SCRUB_MEDIA, false);
  });

  it('copies the plots in one idle period and builds the timeline in the next (C12.7)', () => {
    const { root, track, frames } = island();
    const idle: IdleRequestCallback[] = [];
    vi.stubGlobal('requestIdleCallback', (fn: IdleRequestCallback) => idle.push(fn));
    vi.stubGlobal('cancelIdleCallback', () => {});
    setMedia(SCRUB_MEDIA, true);
    const stop = startNarrative(root, track);
    const deadline = { didTimeout: false, timeRemaining: () => 10 } as IdleDeadline;
    // Before any idle period a scroll frame leaves the page as Astro rendered it.
    frames.splice(0).forEach((fn) => fn(0));
    expect(track.querySelectorAll('.stage > .layer')).toHaveLength(0);
    idle.splice(0).forEach((fn) => fn(deadline));
    expect(track.querySelectorAll('.stage > .layer')).toHaveLength(2);
    // The timeline is not placed yet: GSAP has styled nothing, and no frame is asked for.
    expect(track.querySelectorAll('.stage [style]')).toHaveLength(0);
    expect(frames).toHaveLength(0);
    expect(idle).toHaveLength(1);
    idle.splice(0).forEach((fn) => fn(deadline));
    expect(track.querySelectorAll('.stage [style]').length).toBeGreaterThan(0);
    frames.splice(0).forEach((fn) => fn(0));
    expect(root.classList.contains(SCRUBBING)).toBe(true);
    stop();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    setMedia(SCRUB_MEDIA, false);
  });
});
