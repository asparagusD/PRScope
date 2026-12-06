// Ordered motion across several elements (docs/design/MOTION.md, ADR-0040). A sequence is a
// list of steps placed on one time line; an engine plays it. The explorer's engine is the Web
// Animations API (below); the site's is a GSAP timeline (web/site/src/motion/gsap-engine.ts),
// which may not be imported here (ADR-0013). The sequencer owns what both share: reduced
// motion, completion, interruption and clean-up.
import { onDestroy } from 'svelte';
import { isReduced } from './reduced';
import { duration, easing, type DurationName, type Easing, type EasingName } from './tokens';

/** What a step may move: transform, opacity and stroke-dashoffset (as `draw`, 0 to 1). */
export interface Frame {
  opacity?: number;
  /** px */
  x?: number;
  /** px */
  y?: number;
  scale?: number;
  /** Along the inline axis only: a bar extending from its start (the score, C12.4a). */
  scaleX?: number;
  /** Share of the stroke drawn; the engine sets stroke-dasharray once and moves the offset. */
  draw?: number;
}

export interface Step {
  /** An element, or a group of elements that start together. */
  targets: readonly (Element | readonly Element[])[];
  from: Frame;
  to: Frame;
  duration: DurationName;
  easing: EasingName;
  /** Each target after the first starts this much later than the one before. */
  stagger?: DurationName;
  /** Instead of a stagger: the targets' starts are spread evenly over this span, so the step
   *  lasts the same however many targets it has (the sounding, ADR-0048). */
  spread?: DurationName;
  /** The longest the step may run: past it, its stagger and durations shrink together
   *  (the course line: 90 ms a leg, never more than 500 ms). */
  cap?: DurationName;
  /** The targets are one stroke in parts of these relative lengths, one per entry (the course
   *  line's legs). The step lasts as its stagger would, and its easing runs over the whole
   *  stroke: each part draws its own stretch of the one curve, so the pen keeps one speed at a
   *  joint instead of stopping at every leg (C12.7 review). */
  stroke?: readonly number[];
  /** Each entry starts with the matching part of the last `stroke` step (a leg's badge, row). */
  alongStroke?: boolean;
  /** A target's own start frame, where it differs from `from` (a line already part drawn). */
  fromOf?: (target: Element) => Frame | undefined;
  /** Starts with the previous step instead of after it. */
  with?: boolean;
}

/** One target's part of a step, in milliseconds on the sequence's time line. */
export interface Placed {
  target: Element;
  from: Frame;
  to: Frame;
  start: number;
  duration: number;
  easing: Easing;
}

/** What an engine returns for one sequence. */
export interface Track {
  /** Plays from where it is: forward at rate > 0, back at rate < 0. True when it got there. */
  run(rate: number): Promise<boolean>;
  /** Jumps to one end without animating and without completing. */
  seek(end: 'start' | 'end'): void;
  pause(): void;
  /** Stops and removes everything the engine added to the elements. */
  kill(): void;
}

export type Engine = (placed: readonly Placed[], total: number) => Track;

export type Direction = 'forward' | 'reverse';

export interface SequencerOptions {
  engine?: Engine;
  /** Defaults to the user's prefers-reduced-motion. */
  reduced?: () => boolean;
  oncomplete?: (direction: Direction) => void;
  /** Where the tokens are read; defaults to the document element. */
  root?: Element;
}

export interface Sequencer {
  /** Plays to the end; resolves true when it got there, false when interrupted. */
  play(): Promise<boolean>;
  /** Plays back to the start, `speed` times as fast (deselect is 2). */
  reverse(speed?: number): Promise<boolean>;
  /** Jumps to the end of the current direction and completes. */
  skip(): void;
  /** Stops where it is; a later play or reverse continues from there. */
  interrupt(): void;
  /** Jumps to one end without completing, so a reverse can play back a finished sequence. */
  jump(end: 'start' | 'end'): void;
  destroy(): void;
}

/** Places every step's targets on one time line; the total is the last end. */
export function place(steps: readonly Step[], root?: Element): { placed: Placed[]; total: number } {
  const placed: Placed[] = [];
  let previous = 0;
  let cursor = 0;
  let strokeStarts: number[] | null = null;
  for (const step of steps) {
    const start = step.with ? previous : cursor;
    let length = duration(step.duration, root);
    const count = step.targets.length;
    let gap = step.spread
      ? count > 1
        ? duration(step.spread, root) / (count - 1)
        : 0
      : step.stagger
        ? duration(step.stagger, root)
        : 0;
    const natural = Math.max(0, count - 1) * gap + length;
    const limit = step.cap ? duration(step.cap, root) : Infinity;
    if (natural > limit) {
      gap *= limit / natural;
      length *= limit / natural;
    }
    const ease = easing(step.easing, root);
    const parts = step.stroke
      ? strokeParts(step.stroke, count, Math.max(0, count - 1) * gap + length, ease)
      : null;
    if (parts) strokeStarts = parts.map((part) => start + part.at);
    step.targets.forEach((entry, i) => {
      const part = parts?.[i];
      const at = part
        ? start + part.at
        : step.alongStroke && strokeStarts?.[i] !== undefined
          ? strokeStarts[i]
          : start + i * gap;
      const members: readonly Element[] = entry instanceof Element ? [entry] : entry;
      for (const target of members) {
        placed.push({
          target,
          from: step.fromOf?.(target) ?? step.from,
          to: step.to,
          start: at,
          duration: part ? part.duration : length,
          easing: part ? part.easing : ease,
        });
      }
    });
    previous = start;
    cursor = Math.max(cursor, start + Math.max(0, step.targets.length - 1) * gap + length);
  }
  return { placed, total: cursor };
}

/** Samples in each part's `linear()` easing: enough that the CSS curve and `fn` agree to well
 *  under a pixel on a leg. */
const STROKE_SAMPLES = 16;

/** One stroke of `total` ms split into parts by length: where each part starts, how long it
 *  draws, and its stretch of the whole curve, rescaled to run 0 to 1 over the part. */
function strokeParts(
  lengths: readonly number[],
  count: number,
  total: number,
  whole: Easing,
): { at: number; duration: number; easing: Easing }[] {
  const weights = Array.from({ length: count }, (_, i) => Math.max(0, lengths[i] ?? 0));
  const sum = weights.reduce((a, b) => a + b, 0);
  const shares = sum > 0 ? weights.map((w) => w / sum) : weights.map(() => 1 / count);
  // The time at which the whole curve reaches a given share of the path (the curve rises).
  const timeAt = (progress: number) => {
    if (progress <= 0) return 0;
    if (progress >= 1) return 1;
    let lo = 0;
    let hi = 1;
    for (let k = 0; k < 40; k++) {
      const mid = (lo + hi) / 2;
      if (whole.fn(mid) < progress) lo = mid;
      else hi = mid;
    }
    return (lo + hi) / 2;
  };
  let reached = 0;
  return shares.map((share) => {
    const p0 = reached;
    const p1 = Math.min(1, reached + share);
    reached = p1;
    const t0 = timeAt(p0);
    const t1 = timeAt(p1);
    const fn =
      p1 > p0 && t1 > t0 ? (t: number) => (whole.fn(t0 + t * (t1 - t0)) - p0) / (p1 - p0) : () => 1;
    const stops = Array.from({ length: STROKE_SAMPLES + 1 }, (_, k) => {
      const t = k / STROKE_SAMPLES;
      return `${fn(t).toFixed(4)} ${(t * 100).toFixed(2)}%`;
    });
    return {
      at: t0 * total,
      duration: (t1 - t0) * total,
      easing: {
        css: `linear(${stops.join(', ')})`,
        fn: (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : fn(t)),
      },
    };
  });
}

/** The steps, or a function giving them on the first play, when the elements exist. */
export type Steps = readonly Step[] | (() => readonly Step[]);

export function createSequencer(steps: Steps, options: SequencerOptions = {}): Sequencer {
  const engine = options.engine ?? waapi;
  const reduced = options.reduced ?? isReduced;
  let track: Track | undefined;
  let generation = 0;
  let direction: Direction = 'forward';
  let destroyed = false;

  const ready = (): Track => {
    if (!track) {
      const { placed, total } = place(typeof steps === 'function' ? steps() : steps, options.root);
      track = engine(placed, total);
    }
    return track;
  };
  // Completion is always asynchronous, so callers see the same order with and without motion.
  const complete = (g: number, d: Direction) =>
    queueMicrotask(() => {
      if (g === generation && !destroyed) options.oncomplete?.(d);
    });

  async function go(d: Direction, rate: number): Promise<boolean> {
    if (destroyed) return false;
    const g = ++generation;
    direction = d;
    const t = ready();
    if (reduced()) {
      t.seek(d === 'forward' ? 'end' : 'start');
      complete(g, d);
      return true;
    }
    const arrived = await t.run(rate);
    if (!arrived || g !== generation) return false;
    complete(g, d);
    return true;
  }

  return {
    play: () => go('forward', 1),
    reverse: (speed = 1) => go('reverse', -Math.abs(speed)),
    skip() {
      if (destroyed) return;
      const g = ++generation;
      ready().seek(direction === 'forward' ? 'end' : 'start');
      complete(g, direction);
    },
    interrupt() {
      if (destroyed) return;
      generation++;
      track?.pause();
    },
    jump(end) {
      if (destroyed) return;
      generation++;
      direction = end === 'end' ? 'forward' : 'reverse';
      ready().seek(end);
    },
    destroy() {
      if (destroyed) return;
      destroyed = true;
      generation++;
      track?.kill();
    },
  };
}

/** createSequencer, destroyed with the component that calls it (call it during init). */
export function useSequencer(steps: Steps, options: SequencerOptions = {}): Sequencer {
  const sequencer = createSequencer(steps, options);
  onDestroy(() => sequencer.destroy());
  return sequencer;
}

/** Fills a frame's missing values with the element's resting state. */
export function full(frame: Frame): Required<Frame> {
  return { opacity: 1, x: 0, y: 0, scale: 1, scaleX: 1, draw: 1, ...frame };
}

/** Every drawn target's stroke length, all read before any engine writes a dash: a read after
 *  a write would force a style and layout flush once per leg (C12.7). */
export function drawLengths(placed: readonly Placed[]): Map<Element, number> {
  const lengths = new Map<Element, number>();
  for (const p of placed)
    if (('draw' in p.from || 'draw' in p.to) && !lengths.has(p.target))
      lengths.set(p.target, strokeLength(p.target));
  return lengths;
}

/** The stroke length to dash by, whole pixels so no hairline gap remains at the end. */
export function strokeLength(el: Element): number {
  const measure = (el as Partial<SVGGeometryElement>).getTotalLength;
  return typeof measure === 'function' ? Math.ceil(measure.call(el)) : 1;
}

function keyframe(frame: Frame, keys: Set<keyof Frame>, length: number): Keyframe {
  const f = full(frame);
  const k: Keyframe = {};
  if (keys.has('opacity')) k['opacity'] = f.opacity;
  if (keys.has('x') || keys.has('y') || keys.has('scale') || keys.has('scaleX')) {
    const along = keys.has('scaleX') ? ` scaleX(${f.scaleX})` : '';
    k['transform'] = `translate(${f.x}px, ${f.y}px) scale(${f.scale})${along}`;
  }
  if (keys.has('draw')) k['strokeDashoffset'] = `${length * (1 - f.draw)}`;
  return k;
}

/**
 * The Web Animations engine: one animation per target, all padded with delay and endDelay to
 * the same total, so one playback rate plays, reverses and finishes them together on the
 * compositor (transform and opacity).
 */
export const waapi: Engine = (placed, total) => {
  const owner = {};
  const dashed: SVGElement[] = [];
  const lengths = drawLengths(placed);
  const animations = placed.map((p) => {
    const keys = new Set([...Object.keys(p.from), ...Object.keys(p.to)] as (keyof Frame)[]);
    const length = lengths.get(p.target) ?? 0;
    if (keys.has('draw')) {
      const target = p.target as SVGElement;
      target.style.strokeDasharray = `${length} ${length}`;
      dashOwner.set(target, owner);
      dashed.push(target);
    }
    const animation = p.target.animate(
      [keyframe(p.from, keys, length), keyframe(p.to, keys, length)],
      {
        duration: p.duration,
        delay: p.start,
        endDelay: total - p.start - p.duration,
        easing: p.easing.css,
        fill: 'both',
      },
    );
    animation.pause();
    return animation;
  });
  const at = () => Number(animations[0]?.currentTime ?? 0);
  return {
    async run(rate) {
      // play() rewinds an animation that is already at the end it is asked to play towards.
      if (total <= 0) this.seek(rate > 0 ? 'end' : 'start');
      if (total <= 0 || (rate > 0 ? at() >= total : at() <= 0)) return true;
      for (const a of animations) {
        a.updatePlaybackRate(rate);
        a.play();
      }
      try {
        await Promise.all(animations.map((a) => a.finished));
        return true;
      } catch {
        return false; // cancelled by kill()
      }
    },
    seek(end) {
      for (const a of animations) {
        a.pause();
        a.currentTime = end === 'end' ? total : 0;
      }
    },
    pause() {
      // pause() takes effect on the next frame and the animation moves until then; setting the
      // time holds it on the frame shown now (found by the lab's contract run in Chrome).
      const now = at();
      for (const a of animations) {
        a.pause();
        a.currentTime = now;
      }
    },
    kill() {
      for (const a of animations) a.cancel();
      // The dash goes with the sequence that set it, unless a newer one has set its own since
      // (a selection that takes over mid-draw): a stale dash would cut a leg short once the
      // plot is laid out again at another size (C12.7).
      for (const target of dashed) {
        if (dashOwner.get(target) !== owner) continue;
        target.style.removeProperty('stroke-dasharray');
        dashOwner.delete(target);
      }
    },
  };
};

/** Which sequence last dashed an element for drawing. */
const dashOwner = new WeakMap<Element, object>();
