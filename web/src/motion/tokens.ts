// The motion tokens as values, read from the custom properties in styles/tokens.css. CSS
// transitions use the properties directly; Svelte transitions, the sequencer's engines and the
// number stepper read them here, so all three tools share one source (docs/design/MOTION.md).

/** Every `--duration-<name>` in tokens.css. tokens.test.ts keeps the two lists equal. */
export const DURATIONS = [
  'press',
  'press-release',
  'hover',
  'tooltip',
  'tooltip-exit',
  'tooltip-delay',
  'popover',
  'exit',
  'panel',
  'dialog',
  'toast',
  'toast-exit',
  'toast-hold',
  'course-dim',
  'course-leg',
  'course-cap',
  'course-detail',
  'first-paint',
  'sounding-ring',
  'sounding-spread',
  'score-segment',
  'score-stagger',
  'ring-focus',
  'ring-release',
  'filter',
  'count-swap',
  'sector-open',
  'sector-close',
  'theme',
  'tab',
  'tab-panel',
  'copy',
  'copy-hold',
  'busy',
  'sort',
  'scroll-step',
  'reduced-fade',
  'reduced-crossfade',
  'none',
  'spinner',
] as const;

/** Every `--ease-<name>` in tokens.css. */
export const EASINGS = ['out', 'in-out', 'drawer', 'hover'] as const;

export type DurationName = (typeof DURATIONS)[number];
export type EasingName = (typeof EASINGS)[number];

/** One easing in the two forms the tools need: CSS text (WAAPI, CSS) and a function. */
export interface Easing {
  css: string;
  fn: (t: number) => number;
}

const KEYWORDS: Record<string, readonly [number, number, number, number]> = {
  // The CSS Easing Functions definitions of the keywords, not design values.
  ease: [0.25, 0.1, 0.25, 1],
  'ease-in': [0.42, 0, 1, 1],
  'ease-out': [0, 0, 0.58, 1],
  'ease-in-out': [0.42, 0, 0.58, 1],
};

/** A custom property's value with `var()` references followed, or '' when it is missing. */
function read(name: string, root: Element | undefined, depth = 0): string {
  if (typeof getComputedStyle === 'undefined' || typeof document === 'undefined') return '';
  const raw = getComputedStyle(root ?? document.documentElement)
    .getPropertyValue(name)
    .trim();
  const ref = /^var\(\s*(--[a-z0-9-]+)\s*\)$/.exec(raw);
  return ref && depth < 8 ? read(ref[1] as string, root, depth + 1) : raw;
}

/** `--duration-<name>` in milliseconds; 0 where no stylesheet is present (SSR, a bare test). */
export function duration(name: DurationName, root?: Element): number {
  const raw = read(`--duration-${name}`, root);
  const value = Number.parseFloat(raw);
  if (!Number.isFinite(value)) return 0;
  return raw.endsWith('ms') ? value : raw.endsWith('s') ? value * 1000 : value;
}

/** `--ease-<name>` as CSS text and as a function of progress; linear when it is missing. */
export function easing(name: EasingName, root?: Element): Easing {
  const css = read(`--ease-${name}`, root) || 'linear';
  return { css, fn: easingFunction(css) };
}

/** Parses `linear`, the four keywords or `cubic-bezier(x1, y1, x2, y2)`. */
export function easingFunction(css: string): (t: number) => number {
  const text = css.trim();
  const keyword = KEYWORDS[text];
  if (keyword) return cubicBezier(...keyword);
  const m = /^cubic-bezier\(([^)]*)\)$/.exec(text);
  const points = m ? (m[1] as string).split(',').map(Number) : [];
  if (points.length === 4 && points.every(Number.isFinite)) {
    const [x1, y1, x2, y2] = points as [number, number, number, number];
    return cubicBezier(x1, y1, x2, y2);
  }
  return (t) => t;
}

/** The CSS cubic Bézier timing function; exact at 0 and 1. */
export function cubicBezier(x1: number, y1: number, x2: number, y2: number): (t: number) => number {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;
  const x = (s: number) => ((ax * s + bx) * s + cx) * s;
  const dx = (s: number) => (3 * ax * s + 2 * bx) * s + cx;
  const y = (s: number) => ((ay * s + by) * s + cy) * s;
  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    let s = t;
    for (let i = 0; i < 8; i++) {
      const err = x(s) - t;
      if (Math.abs(err) < 1e-7) return y(s);
      const slope = dx(s);
      if (Math.abs(slope) < 1e-6) break;
      s -= err / slope;
    }
    let lo = 0;
    let hi = 1;
    s = t;
    while (hi - lo > 1e-7) {
      if (x(s) < t) lo = s;
      else hi = s;
      s = (lo + hi) / 2;
    }
    return y(s);
  };
}
