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

/** The least width, in whole rows of `d`, that holds `n` marks from `inner` outward with a
 *  third to spare (sectors share a ring unevenly): each row holds about 0.96 of its
 *  circumference, since the north gap is 14° of 360. A band that cannot hold its modules
 *  across the whole span aggregates anyway, so it asks only the spacing (ADR-0057 B). */
function widthFor(n: number, inner: number, d: number, most: number): number {
  let width = 0;
  let held = 0;
  for (; width < most && held * 3 < n * 4; width += d)
    held += Math.floor(((2 * (inner + width) + d) * 302) / (100 * d));
  return held * 3 < n * 4 ? d : Math.max(d, Math.min(width, most));
}

/** Ring bands by the handoff's √ rule, rk = r0 + (rH − r0)·√(k/H) (ADR-0055). With `floor`,
 *  a band whose modules would not fit at the spacing `d` is widened to hold them, and every
 *  other band shares what is left in proportion to its √ width; no band is under `d`. Without
 *  it, the pure √ rule (E09, ADR-0057). Integer radii. */
export function ringBands(
  counts: readonly number[],
  r0: number,
  rH: number,
  d: number,
  floor = true,
): { inner: number; outer: number }[] {
  const h = counts.length;
  if (h === 0) return [];
  const span = rH - r0;
  let previous = 0;
  const ideal = counts.map((_, k) => {
    const offset = isqrt(Math.floor((span * span * (k + 1)) / h));
    const width = offset - previous;
    previous = offset;
    return width;
  });
  // Each band's floor: the width its modules need where the √ rule puts it, never under the
  // spacing (widthFor's least), which is never under `base`.
  const base = Math.min(d, Math.floor(span / h));
  let inner = r0;
  const wanted = counts.map((n, k) => {
    const need = floor ? widthFor(n, inner, d, span) : base;
    inner += ideal[k] as number;
    return need;
  });
  // Floors that cannot all fit: every band keeps the spacing, and what is left is shared by
  // how much more each one wanted.
  const sum = wanted.reduce((a, b) => a + b, 0);
  const floors =
    sum > span
      ? apportion(
          span - h * base,
          wanted.map((w) => w - base),
        ).map((extra) => base + extra)
      : wanted;
  const widths: number[] = [...floors];
  const lifted = new Set<number>();
  for (let round = 0; round <= h; round += 1) {
    const free = ideal.map((_, k) => k).filter((k) => !lifted.has(k));
    const room = span - [...lifted].reduce((a, k) => a + (floors[k] as number), 0);
    const shares = apportion(
      room,
      free.map((k) => ideal[k] as number),
    );
    const short = free.filter((k, j) => (shares[j] as number) < (floors[k] as number));
    if (short.length === 0 || short.length === free.length) {
      free.forEach((k, j) => (widths[k] = Math.max(floors[k] as number, shares[j] as number)));
      break;
    }
    for (const k of short) lifted.add(k);
  }
  // The shares sum to the span; only when every band is lifted is there a remainder, and it
  // goes to the widest band.
  const over = widths.reduce((a, b) => a + b, 0) - span;
  const widest = widths.indexOf(Math.max(...widths));
  widths[widest] = (widths[widest] as number) - over;
  let at = r0;
  return widths.map((width) => {
    const band = { inner: at, outer: at + width };
    at = band.outer;
    return band;
  });
}

/** An opened sector's span: 64° of the turn (E09 widens pkg7 to 26.9°-91°). */
export const OPEN_SECTOR = 1024;

/** Sector spans in turn units, in the order given: each at least MIN_SECTOR (or an equal share
 * when that cannot fit), the rest proportional to `weights` (apportion's shares sum exactly,
 * so the spans tile the sheet outside the north gap). The sector at `open` takes OPEN_SECTOR,
 * or all of it when alone, and the others share the rest (E09). */
export function sectorSpans(
  weights: readonly number[],
  open = -1,
): { readonly start: number; readonly end: number }[] {
  const usable = NORTH_GAP.start - NORTH_GAP.end;
  const others = weights.filter((_, i) => i !== open);
  const held = open < 0 ? 0 : others.length ? OPEN_SECTOR : usable;
  const least = Math.min(MIN_SECTOR, Math.floor((usable - held) / Math.max(1, others.length)));
  const extra = apportion(usable - held - others.length * least, others);
  let at: number = NORTH_GAP.end;
  let k = 0;
  return weights.map((_, i) => {
    const start = at;
    at += i === open ? held : least + (extra[k++] as number);
    return { start, end: at };
  });
}
