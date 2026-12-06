// The plotting sheet's frame (ADR-0014, handoff §1 "Node and ring geometry"): the centre disc,
// the ring bands and the sectors, as whole pixels and whole turn units. Pure and deterministic.
import { TURN, isqrt } from './trig';

/** 14° kept free at north for the ring labels; sectors run clockwise from `end` to `start`. */
export const NORTH_GAP = { start: TURN - 112, end: 112 } as const;
/** No sector is narrower than 3° unless there are too many sectors for that. */
export const MIN_SECTOR = 48;

/** The centre disc (r0, where the change sits) and the outer ring's radius (rH) on a sheet of
 * `size` px: r0 = 0.105 × size, at least 58 for several changed marks; rH = size/2 − 10 − 0.075 × size (handoff §1). */
export function sheetRadii(
  size: number,
  /** Changed marks at the centre: several need E10f's 58 px disc on a small sheet. */
  changed = 1,
): {
  readonly centre: number;
  readonly r0: number;
  readonly rH: number;
} {
  return {
    centre: Math.floor(size / 2),
    // E10f's phone disc is 58 px where 0.105 of 358 is 38: room for a ring of twelve changed
    // marks around the 34 px count. Every larger artboard is 0.105 of its sheet, and a single
    // change keeps the rings their room (G7).
    r0: Math.max(changed > 1 ? 58 : 0, Math.round(size * 0.105)),
    rH: Math.round(size / 2 - 10 - size * 0.075),
  };
}

/** Whole shares of `total`, proportional to `weights`; largest remainders first, ties by index. */
export function apportion(total: number, weights: readonly number[]): number[] {
  if (weights.length === 0) return [];
  const sum = weights.reduce((a, b) => a + b, 0);
  if (sum === 0)
    return apportion(
      total,
      weights.map(() => 1),
    );
  const shares = weights.map((w) => Math.floor((total * w) / sum));
  const left = total - shares.reduce((a, b) => a + b, 0);
  const order = weights
    .map((w, i) => ({ i, rem: (total * w) % sum }))
    .sort((a, b) => b.rem - a.rem || a.i - b.i);
  for (let k = 0; k < left; k += 1) {
    const i = (order[k] as { i: number }).i;
    shares[i] = (shares[i] as number) + 1;
  }
  return shares;
}

/** Ring bands: every band at least the spacing wide, the rest shared by the √ rule of the
 * handoff, weighted by each ring's population (ADR-0014). Integer radii throughout. */
export function ringBands(
  counts: readonly number[],
  r0: number,
  rH: number,
  d: number,
): { inner: number; outer: number }[] {
  const h = counts.length;
  if (h === 0) return [];
  const span = rH - r0;
  const total = counts.reduce((a, b) => a + b, 0);
  const weights = counts.map((n) => (total === 0 ? 1 : total + h * n));
  const all = weights.reduce((a, b) => a + b, 0);
  let cumulative = 0;
  let previous = 0;
  const ideal = weights.map((w) => {
    cumulative += w;
    const offset = isqrt(Math.floor((span * span * cumulative) / all));
    const width = offset - previous;
    previous = offset;
    return width;
  });
  // Keep the √ widths; a band below the least width is lifted to it, and the others share
  // what is left in proportion to their √ widths. Repeat until no free band falls short.
  const least = Math.min(d, Math.floor(span / h));
  const widths: number[] = ideal.map(() => least);
  const lifted = new Set<number>();
  for (let round = 0; round <= h; round += 1) {
    const free = ideal.map((_, k) => k).filter((k) => !lifted.has(k));
    const shares = apportion(
      span - lifted.size * least,
      free.map((k) => ideal[k] as number),
    );
    const short = free.filter((_, j) => (shares[j] as number) < least);
    if (short.length === 0 || short.length === free.length) {
      free.forEach((k, j) => (widths[k] = Math.max(least, shares[j] as number)));
      break;
    }
    for (const k of short) lifted.add(k);
  }
  // The shares sum to the span; only when every band is lifted is there a remainder, and it
  // goes to the widest band.
  const over = widths.reduce((a, b) => a + b, 0) - span;
  const widest = widths.indexOf(Math.max(...widths));
  widths[widest] = (widths[widest] as number) - over;
  let inner = r0;
  return widths.map((width) => {
    const band = { inner, outer: inner + width };
    inner = band.outer;
    return band;
  });
}

/** Sector spans in turn units, in the order given: each at least MIN_SECTOR (or an equal share
 * when that cannot fit), the rest proportional to `weights` (apportion's shares sum exactly,
 * so the spans tile the sheet outside the north gap). */
export function sectorSpans(
  weights: readonly number[],
): { readonly start: number; readonly end: number }[] {
  const usable = NORTH_GAP.start - NORTH_GAP.end;
  const least = Math.min(MIN_SECTOR, Math.floor(usable / Math.max(1, weights.length)));
  const extra = apportion(usable - weights.length * least, weights);
  let at: number = NORTH_GAP.end;
  return extra.map((e) => {
    const start = at;
    at += least + e;
    return { start, end: at };
  });
}
