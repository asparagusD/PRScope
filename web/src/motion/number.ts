// Stepping a number between two real values: a ring radius, a sector angle, a segment length.
// Never a number shown as text: no number ever counts up or rolls (handoff §5).

/** The value at progress t (0 to 1, already eased): exactly `from` at 0 and exactly `to` at 1. */
export function stepNumber(from: number, to: number, t: number): number {
  if (t <= 0) return from;
  if (t >= 1) return to;
  return from + (to - from) * t;
}

/** The same, in the form Svelte's Tween takes as `interpolate`. */
export const interpolateNumber =
  (from: number, to: number) =>
  (t: number): number =>
    stepNumber(from, to, t);
