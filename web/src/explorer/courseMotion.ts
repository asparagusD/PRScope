// The course line drawing itself (C12.3, storyboard 2 as ADR-0048 amends it). The plot marks
// each leg's solid mask line (data-leg-reveal) and its badge and label (data-leg-detail); the
// inspector marks each step (data-leg-row), all by the leg's importer path. Legs draw from the
// change outward at course-leg a leg, never past course-cap; a leg's badge, label and inspector
// row arrive with it; the selection ring with the first leg. Only opacity, the mask's
// stroke-dashoffset and the rows' 4 px rise move, so a dashed leg is dashed from its first pixel
// and nothing on the plot leaves the place its data gives it.
import { strokeLength, type Frame, type Step } from '$web/motion/sequencer';

export interface CourseParts {
  /** The legs' mask lines, from the change outward. */
  readonly reveals: readonly Element[];
  /** For each leg in the same order: its badge and label, and its inspector row. */
  readonly details: readonly (readonly Element[])[];
  readonly ring: Element | null;
}

export function courseParts(root: ParentNode): CourseParts {
  const reveals = [...root.querySelectorAll('svg.plot [data-leg-reveal]')];
  const byLeg = (attribute: string) =>
    new Map(
      [...root.querySelectorAll(`[${attribute}]`)].map((el) => [el.getAttribute(attribute), el]),
    );
  const badges = byLeg('data-leg-detail');
  const rows = byLeg('data-leg-row');
  const details = reveals.map((reveal) => {
    const leg = reveal.getAttribute('data-leg-reveal');
    return [badges.get(leg), rows.get(leg)].filter((el): el is Element => el !== undefined);
  });
  const ring = root.querySelector('svg.plot [aria-pressed="true"] .select-ring');
  return { reveals, details, ring };
}

const LEG_ATTRIBUTES = ['data-leg-reveal', 'data-leg-detail', 'data-leg-row'] as const;

/** A part's identity across renders: which leg, and which kind of part. Elements can be reused
 *  for another leg (the inspector's rows are keyed by position), so frames are keyed by this. */
function partKey(el: Element): string | null {
  for (const name of LEG_ATTRIBUTES) {
    const leg = el.getAttribute(name);
    if (leg !== null) return `${name}=${leg}`;
  }
  return null;
}

/** Where each part is now, so a selection that takes over mid-draw continues from there. */
export function framesOf(parts: CourseParts): Map<string, Frame> {
  const frames = new Map<string, Frame>();
  for (const reveal of parts.reveals) {
    const key = partKey(reveal);
    const style = getComputedStyle(reveal);
    const length = Number.parseFloat(style.strokeDasharray);
    const offset = Number.parseFloat(style.strokeDashoffset);
    if (!key) continue;
    // No dash set: the leg was drawn without motion and is whole.
    if (style.strokeDasharray === 'none') frames.set(key, { draw: 1 });
    else if (length > 0 && Number.isFinite(offset)) frames.set(key, { draw: 1 - offset / length });
  }
  for (const el of parts.details.flat()) {
    const key = partKey(el);
    const style = getComputedStyle(el);
    const opacity = Number.parseFloat(style.opacity);
    if (!key || !Number.isFinite(opacity)) continue;
    // A row also carries its rise: the matrix's vertical offset (none once it has landed).
    const y = isRow(el) ? riseOf(style.transform) : undefined;
    frames.set(key, y === undefined ? { opacity } : { opacity, y });
  }
  return frames;
}

const isRow = (el: Element) => el.hasAttribute('data-leg-row');

/** The vertical offset of a computed 2D transform ("matrix(a, b, c, d, e, f)"); 0 for none. */
function riseOf(transform: string): number {
  const values = /^matrix\((.+)\)$/.exec(transform)?.[1]?.split(',').map(Number);
  const f = values?.[5];
  return f !== undefined && Number.isFinite(f) ? f : 0;
}
/** How far an inspector row rises as it arrives (px); the plot's badges never move. */
const ROW_RISE = 4;

export function courseSteps(parts: CourseParts, from: ReadonlyMap<string, Frame>): Step[] {
  const fromOf = (target: Element) => {
    const key = partKey(target);
    return key === null ? undefined : from.get(key);
  };
  const steps: Step[] = [
    {
      targets: parts.reveals,
      from: { draw: 0 },
      fromOf,
      to: { draw: 1 },
      duration: 'course-leg',
      easing: 'in-out',
      stagger: 'course-leg',
      cap: 'course-cap',
      // One stroke from the change outward, each leg timed by its length (ADR-0052).
      stroke: parts.reveals.map(strokeLength),
    },
    {
      targets: parts.details.map((group) => group.filter((el) => !isRow(el))),
      from: { opacity: 0 },
      fromOf,
      to: { opacity: 1 },
      duration: 'course-leg',
      easing: 'out',
      stagger: 'course-leg',
      cap: 'course-cap',
      with: true,
      alongStroke: true,
    },
    {
      // The inspector's rows enter as list rows do: a short rise with the fade (C12.7 review).
      targets: parts.details.map((group) => group.filter(isRow)),
      from: { opacity: 0, y: ROW_RISE },
      fromOf,
      to: { opacity: 1, y: 0 },
      duration: 'course-leg',
      easing: 'out',
      stagger: 'course-leg',
      cap: 'course-cap',
      with: true,
      alongStroke: true,
    },
  ];
  if (parts.ring) {
    steps.push({
      targets: [parts.ring],
      from: { opacity: 0 },
      to: { opacity: 1 },
      duration: 'course-detail',
      easing: 'out',
      with: true,
    });
  }
  return steps;
}
