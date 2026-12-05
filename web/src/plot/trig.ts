// Sine and cosine of an angle in turn units (TURN per circle), the same on every engine.
// ECMAScript lets Math.sin and Math.cos differ in their last bits between engines (ADR-0014,
// "not checked"), and a layout rounded to integers can then differ by a pixel. These use only
// floor, +, - and *, which IEEE 754 rounds exactly, so the same input gives the same bits.

/** Angle units per full turn: 1/16 of a degree. Sector arithmetic stays in whole units. */
export const TURN = 5760;
const QUARTER = TURN / 4;
const RADIANS_PER_UNIT = Math.PI / (2 * QUARTER);

// Taylor coefficients to the 17th power; on [0, π/2] the error is below 1e-14.
const S = [
  1,
  -1 / 6,
  1 / 120,
  -1 / 5040,
  1 / 362880,
  -1 / 39916800,
  1 / 6227020800,
  -1 / 1307674368000,
  1 / 355687428096000,
];
const C = [
  1,
  -1 / 2,
  1 / 24,
  -1 / 720,
  1 / 40320,
  -1 / 3628800,
  1 / 479001600,
  -1 / 87178291200,
  1 / 20922789888000,
];

function poly(coefficients: readonly number[], x2: number): number {
  let sum = 0;
  for (let i = coefficients.length - 1; i >= 0; i -= 1)
    sum = sum * x2 + (coefficients[i] as number);
  return sum;
}

/** [sin, cos] of `units` turn units, measured from north and clockwise in plot use. */
export function sinCosTurn(units: number): readonly [number, number] {
  const quarter = Math.floor(units / QUARTER);
  const x = (units - quarter * QUARTER) * RADIANS_PER_UNIT;
  const x2 = x * x;
  const s = x * poly(S, x2);
  const c = poly(C, x2);
  switch (((quarter % 4) + 4) % 4) {
    case 0:
      return [s, c];
    case 1:
      return [c, -s];
    case 2:
      return [-s, -c];
    default:
      return [-c, s];
  }
}

export const sinTurn = (units: number): number => sinCosTurn(units)[0];
export const cosTurn = (units: number): number => sinCosTurn(units)[1];

/** The largest integer whose square is at most n (n a non-negative safe integer). */
export function isqrt(n: number): number {
  let r = Math.floor(Math.sqrt(n));
  while (r * r > n) r -= 1;
  while ((r + 1) * (r + 1) <= n) r += 1;
  return r;
}
