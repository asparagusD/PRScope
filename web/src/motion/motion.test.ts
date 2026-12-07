// The motion language's shared parts: tokens read from CSS, the number stepper, the sequencer's
// own rules on a recording engine, and the Svelte transitions. The sequencer contract on real
// engines: site/src/motion/gsap-engine.test.ts (jsdom) and the lab's motion sheet (browser).
import { render } from '@testing-library/svelte';
import { flushSync } from 'svelte';
import { Tween } from 'svelte/motion';
import { afterEach, beforeEach, describe, expect, test } from 'vitest';
import SequencedRows from '../../tests/fixtures/SequencedRows.svelte';
import { recordAnimations } from '../../tests/support/animations';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { measureOrder } from '../../tests/support/measure-order';
import { loadMotionTokens } from '../../tests/support/motion-tokens';
import { interpolateNumber, stepNumber } from './number';
import { isReduced } from './reduced';
import { createSequencer, place, waapi, type Engine, type Step } from './sequencer';
import { DURATIONS, EASINGS, cubicBezier, duration, easing, easingFunction } from './tokens';
import { drawStroke, fade, grow, rise } from './transitions';

let unload: () => void;
beforeEach(() => (unload = loadMotionTokens()));
afterEach(() => {
  unload();
  setMedia(REDUCED, false);
});

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

/** An engine that records what it is told and never moves anything by itself. */
function recorder() {
  const calls: string[] = [];
  let release: ((arrived: boolean) => void) | undefined;
  const engine: Engine = (placed, total) => {
    calls.push(`build ${placed.length} ${total}`);
    return {
      run: (rate) => {
        calls.push(`run ${rate}`);
        return new Promise((resolve) => (release = resolve));
      },
      seek: (end) => void calls.push(`seek ${end}`),
      pause: () => void calls.push('pause'),
      kill: () => void calls.push('kill'),
    };
  };
  return { engine, calls, arrive: () => release?.(true) };
}

const steps = (n = 2): Step[] => [
  {
    targets: Array.from({ length: n }, () => document.createElement('div')),
    from: { opacity: 0, y: 8 },
    to: { opacity: 1, y: 0 },
    duration: 'score-segment',
    easing: 'out',
    stagger: 'score-stagger',
  },
  {
    targets: [document.createElement('div')],
    from: { draw: 0 },
    to: { draw: 1 },
    duration: 'course-leg',
    easing: 'in-out',
    with: true,
  },
];

describe('tokens', () => {
  test('the duration and easing lists match tokens.css exactly', () => {
    const style = document.documentElement.style;
    const names = Array.from({ length: style.length }, (_, i) => style.item(i));
    const durations = names.filter((n) => n.startsWith('--duration-')).map((n) => n.slice(11));
    const easings = names.filter((n) => n.startsWith('--ease-')).map((n) => n.slice(7));
    expect([...durations].sort()).toEqual([...DURATIONS].sort());
    expect([...easings].sort()).toEqual([...EASINGS].sort());
  });

  test('values are read from CSS, var() references followed', () => {
    expect(duration('course-leg')).toBe(90);
    expect(duration('toast-hold')).toBe(4000);
    expect(easing('out').css).toBe('cubic-bezier(0.23, 1, 0.32, 1)');
    expect(easing('hover').css).toBe('ease');
    document.documentElement.style.setProperty('--duration-panel', 'var(--duration-dialog)');
    expect(duration('panel')).toBe(220);
  });

  test('without a stylesheet: zero duration and a linear curve, never a guess', () => {
    unload();
    expect(duration('course-leg')).toBe(0);
    expect(easing('out').css).toBe('linear');
    unload = loadMotionTokens();
  });

  test('curves are exact at both ends and follow CSS', () => {
    const out = easingFunction('cubic-bezier(0.23, 1, 0.32, 1)');
    expect([out(0), out(1)]).toEqual([0, 1]);
    expect(out(0.5)).toBeGreaterThan(0.9); // a strong ease-out
    expect(cubicBezier(0.42, 0, 0.58, 1)(0.5)).toBeCloseTo(0.5, 6); // symmetric: half at half
    expect(easingFunction('ease')(0.25)).toBeCloseTo(0.4085, 3); // CSS 'ease' at 25 %
    expect(easingFunction('linear')(0.3)).toBe(0.3);
  });
});

describe('number stepper', () => {
  test('ends on the exact target where float arithmetic would not', () => {
    expect(0.7 + (0.1 - 0.7) * 1).not.toBe(0.1);
    expect(stepNumber(0.7, 0.1, 1)).toBe(0.1);
    expect(stepNumber(0.7, 0.1, 0)).toBe(0.7);
    expect(stepNumber(0.7, 0.1, 1.2)).toBe(0.1); // an overshooting curve still lands
    expect(stepNumber(64, 32, 0.5)).toBe(48);
  });

  test('a Svelte Tween using it lands on the exact target', async () => {
    const t = new Tween(1.1, { duration: duration('sector-open'), interpolate: interpolateNumber });
    await t.set(0.2);
    expect(t.current).toBe(0.2);
  });
});

describe('sequencer', () => {
  test('places steps in order: stagger, then the next step after the last target', () => {
    const { placed, total } = place(steps(3));
    expect(placed.map((p) => [p.start, p.duration])).toEqual([
      [0, 120],
      [50, 120],
      [100, 120],
      [0, 90], // `with`: starts with the step before
    ]);
    expect(total).toBe(220);
  });

  test('one stroke in parts: legs timed by length, one curve over the whole path (C12.7 review)', () => {
    const legs = [0, 1, 2].map(() => document.createElement('div'));
    const rows = [0, 1, 2].map(() => document.createElement('div'));
    const { placed, total } = place([
      {
        targets: legs,
        from: { draw: 0 },
        to: { draw: 1 },
        duration: 'course-leg',
        easing: 'in-out',
        stagger: 'course-leg',
        cap: 'course-cap',
        stroke: [10, 30, 10],
      },
      {
        targets: rows,
        from: { opacity: 0 },
        to: { opacity: 1 },
        duration: 'course-leg',
        easing: 'out',
        stagger: 'course-leg',
        cap: 'course-cap',
        with: true,
        alongStroke: true,
      },
    ]);
    // The same length as three chained legs: 3 x 90 ms.
    expect(total).toBe(270);
    const [a, b, c] = placed.slice(0, 3);
    if (!a || !b || !c) throw new Error('three legs');
    expect(a.start).toBe(0);
    expect(b.start).toBeCloseTo(a.start + a.duration, 9);
    expect(c.start).toBeCloseTo(b.start + b.duration, 9);
    expect(c.start + c.duration).toBeCloseTo(270, 9);
    // One in-out over the whole path: where a leg ends, the path is that leg's share of the length.
    const whole = easing('in-out').fn;
    expect(whole(b.start / 270)).toBeCloseTo(10 / 50, 3);
    expect(whole(c.start / 270)).toBeCloseTo(40 / 50, 3);
    // No stall at a joint: the pen's speed just before and just after a joint is the same.
    const speed = (p: typeof a, t: number, share: number) =>
      ((p.easing.fn(t + 1e-4) - p.easing.fn(t)) / 1e-4) * (share / p.duration);
    expect(speed(a, 1 - 1e-4, 10)).toBeCloseTo(speed(b, 0, 30), 2);
    for (const p of [a, b, c]) {
      expect(p.easing.fn(0)).toBeCloseTo(0, 9);
      expect(p.easing.fn(1)).toBeCloseTo(1, 9);
      expect(p.easing.css).toMatch(/^linear\(/);
    }
    // Each row starts with its leg.
    expect(placed.slice(3).map((p) => p.start)).toEqual([a.start, b.start, c.start]);
  });

  test('spreads groups over a span: a group starts together, the span is fixed', () => {
    const group = () => [document.createElement('div'), document.createElement('div')];
    const spread = (n: number) =>
      place([
        {
          targets: Array.from({ length: n }, group),
          from: { opacity: 0 },
          to: { opacity: 1 },
          duration: 'sounding-ring',
          easing: 'out',
          spread: 'sounding-spread',
        },
      ]);
    const three = spread(3);
    expect(three.placed.map((p) => p.start)).toEqual([0, 0, 180, 180, 360, 360]);
    expect(three.total).toBe(480);
    // However many groups, the last starts at the end of the span: the length never grows.
    expect(spread(9).total).toBe(480);
    expect(spread(1).placed.map((p) => p.start)).toEqual([0, 0]);
  });

  test('a cap shortens a long staggered step to its token; a short one keeps its pace', () => {
    const legs = (n: number) =>
      place([
        {
          targets: Array.from({ length: n }, () => document.createElement('div')),
          from: { draw: 0 },
          to: { draw: 1 },
          duration: 'course-leg',
          easing: 'in-out',
          stagger: 'course-leg',
          cap: 'course-cap',
        },
      ]);
    expect(legs(3).total).toBe(270); // 90 a leg
    expect(legs(8).total).toBe(500); // 720 at 90 a leg, held to the cap
    expect(legs(8).placed.map((p) => p.start)).toEqual(
      [0, 1, 2, 3, 4, 5, 6, 7].map((i) => i * 62.5),
    );
  });

  test('a target may start from its own frame (a selection that takes over mid-draw)', () => {
    const [a, b] = [document.createElement('div'), document.createElement('div')];
    const { placed } = place([
      {
        targets: [a, b],
        from: { draw: 0 },
        fromOf: (t) => (t === a ? { draw: 0.4 } : undefined),
        to: { draw: 1 },
        duration: 'course-leg',
        easing: 'in-out',
      },
    ]);
    expect(placed.map((p) => p.from)).toEqual([{ draw: 0.4 }, { draw: 0 }]);
  });

  test('the Web Animations engine writes only opacity, transform and stroke-dashoffset', () => {
    const written: string[] = [];
    const target = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    Object.defineProperty(target, 'animate', {
      value: (frames: Keyframe[]) => {
        for (const f of frames) written.push(...Object.keys(f));
        return { pause() {}, cancel() {}, currentTime: 0 };
      },
    });
    const every = { opacity: 0, x: 1, y: 1, scale: 0.9, draw: 0 };
    waapi([{ target, from: every, to: {}, start: 0, duration: 10, easing: easing('out') }], 10);
    expect(new Set(written)).toEqual(new Set(['opacity', 'transform', 'strokeDashoffset']));
  });

  test('with reduced motion it jumps to the end and still completes', async () => {
    setMedia(REDUCED, true);
    expect(isReduced()).toBe(true);
    const rec = recorder();
    const done: string[] = [];
    const seq = createSequencer(steps(), { engine: rec.engine, oncomplete: (d) => done.push(d) });
    const playing = seq.play();
    expect(done).toEqual([]); // completion is asynchronous, as it is with motion
    expect(await playing).toBe(true);
    await flush();
    expect(done).toEqual(['forward']);
    expect(rec.calls).toEqual(['build 3 170', 'seek end']);
  });

  test('skipping mid-sequence seeks to the end and completes once', async () => {
    const rec = recorder();
    const done: string[] = [];
    const seq = createSequencer(steps(), {
      engine: rec.engine,
      reduced: () => false,
      oncomplete: (d) => done.push(d),
    });
    const playing = seq.play();
    seq.skip();
    rec.arrive(); // the engine reports arrival late: it must not complete again
    expect(await playing).toBe(false);
    await flush();
    expect(done).toEqual(['forward']);
    expect(rec.calls).toEqual(['build 3 170', 'run 1', 'seek end']);
  });

  test('reverse runs back at the given speed; interrupt pauses without completing', async () => {
    const rec = recorder();
    const done: string[] = [];
    const seq = createSequencer(steps(), {
      engine: rec.engine,
      reduced: () => false,
      oncomplete: (d) => done.push(d),
    });
    const back = seq.reverse(2);
    rec.arrive();
    expect(await back).toBe(true);
    void seq.play();
    seq.interrupt();
    rec.arrive();
    await flush();
    expect(done).toEqual(['reverse']);
    expect(rec.calls.slice(1)).toEqual(['run -2', 'run 1', 'pause']);
  });

  test('jump moves to an end without completing, so a reverse can play it back', async () => {
    const rec = recorder();
    const done: string[] = [];
    const seq = createSequencer(steps(), {
      engine: rec.engine,
      reduced: () => false,
      oncomplete: (d) => done.push(d),
    });
    seq.jump('end');
    await flush();
    expect(done).toEqual([]);
    const back = seq.reverse(2);
    rec.arrive();
    expect(await back).toBe(true);
    await flush();
    expect(done).toEqual(['reverse']);
    expect(rec.calls.slice(1)).toEqual(['seek end', 'run -2']);
  });

  test('is destroyed with its component, and never completes afterwards', () => {
    const rec = recorder();
    const view = render(SequencedRows, { engine: rec.engine });
    expect(rec.calls).toEqual(['build 1 220', 'run 1']);
    view.unmount();
    flushSync();
    expect(rec.calls.at(-1)).toBe('kill');
  });
});

describe('the Web Animations engine', () => {
  test('measures every stroke before it writes any dash (C12.7)', () => {
    const restore = recordAnimations();
    const log = measureOrder(waapi, document.body);
    restore();
    expect(log.slice(0, 3)).toEqual(['read 0', 'read 1', 'read 2']);
    expect(log.slice(3, 6)).toEqual(['write 0', 'write 1', 'write 2']);
  });
});

describe('transitions', () => {
  const css = (config: { css?: (t: number, u: number) => string }, t: number) =>
    config.css?.(t, 1 - t) ?? '';

  test('enter with the token, ease-out, moving only transform and opacity', () => {
    const node = document.createElement('div');
    const r = rise(node, { duration: 'toast' });
    expect(r.duration).toBe(240);
    expect(r.easing?.(0.5)).toBeCloseTo(easing('out').fn(0.5), 9);
    expect(css(r, 0)).toBe('opacity: 0; transform: translateY(100%)');
    expect(css(r, 1)).toBe('opacity: 1; transform: translateY(0%)');
    expect(css(grow(node, { duration: 'dialog' }), 0)).toBe('opacity: 0; transform: scale(0.97)');
    expect(css(fade(node, { duration: 'count-swap' }), 0.5)).toBe('opacity: 0.5');
  });

  test('draw moves stroke-dashoffset only', () => {
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    Object.assign(path, { getTotalLength: () => 39.2 });
    expect(css(drawStroke(path as SVGGeometryElement, { duration: 'course-leg' }), 0.25)).toBe(
      'stroke-dasharray: 40 40; stroke-dashoffset: 30',
    );
  });

  test('under reduced motion every one is a short fade with no movement', () => {
    setMedia(REDUCED, true);
    const node = document.createElement('div');
    for (const make of [rise, grow, fade]) {
      const config = make(node, { duration: 'toast', delay: 'tooltip-delay' });
      expect(config.duration).toBe(duration('reduced-fade'));
      expect(config.delay).toBe(0);
      expect(css(config, 0.5)).toBe('opacity: 0.5');
    }
  });
});
