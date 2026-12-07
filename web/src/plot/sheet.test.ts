// The sheet's frame (ADR-0014): deterministic trigonometry, ring bands and sector spans in
// whole pixels and whole turn units, checked as properties over generated inputs.
import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { MIN_SECTOR, NORTH_GAP, apportion, ringBands, sectorSpans, sheetRadii } from './sheet';
import { cosTurn, isqrt, sinTurn, TURN } from './trig';

const SEED = 20261205; // fixed, so a failure reproduces
const settings = { seed: SEED, numRuns: 300 };
const weightsArb = fc.array(fc.integer({ min: 0, max: 2000 }), { maxLength: 150 });

describe('trig', () => {
  it('agrees with Math.sin and Math.cos to 1e-12 over three turns', () => {
    for (let u = -TURN; u <= 2 * TURN; u += 7.25) {
      const radians = (u / TURN) * 2 * Math.PI;
      expect(Math.abs(sinTurn(u) - Math.sin(radians))).toBeLessThan(1e-12);
      expect(Math.abs(cosTurn(u) - Math.cos(radians))).toBeLessThan(1e-12);
    }
  });

  it('gives exact values at the quarters', () => {
    expect([sinTurn(0), cosTurn(0), sinTurn(TURN / 4), cosTurn(TURN / 2)]).toEqual([0, 1, 1, -1]);
  });

  it('takes the integer square root exactly', () => {
    fc.assert(
      fc.property(fc.integer({ min: 0, max: 2 ** 40 }), (n) => {
        const r = isqrt(n);
        expect(r * r <= n && (r + 1) * (r + 1) > n).toBe(true);
      }),
      settings,
    );
  });
});

describe('apportion', () => {
  it('hands out exactly the total, never below the floor of a proportional share', () => {
    fc.assert(
      fc.property(fc.integer({ min: 0, max: 6000 }), weightsArb, (total, weights) => {
        const shares = apportion(total, weights);
        expect(shares).toHaveLength(weights.length);
        if (!weights.length) return;
        expect(shares.reduce((a, b) => a + b, 0)).toBe(total);
        const sum = weights.reduce((a, b) => a + b, 0) || weights.length;
        weights.forEach((w, i) => {
          const exact = (total * (sum === weights.length && !weights.some(Boolean) ? 1 : w)) / sum;
          expect(shares[i]).toBeGreaterThanOrEqual(Math.floor(exact));
          expect(shares[i]).toBeLessThanOrEqual(Math.ceil(exact));
        });
      }),
      settings,
    );
  });
});

describe('sectorSpans', () => {
  it('tiles the sheet from the end of the north gap to its start, in the given order', () => {
    fc.assert(
      fc.property(weightsArb, (weights) => {
        const spans = sectorSpans(weights);
        let at: number = NORTH_GAP.end;
        for (const span of spans) {
          expect(span.start).toBe(at);
          expect(Number.isInteger(span.end)).toBe(true);
          at = span.end;
        }
        if (spans.length) expect(at).toBe(NORTH_GAP.start);
      }),
      settings,
    );
  });

  it('gives every sector at least 3°, or an equal share when there are too many', () => {
    fc.assert(
      fc.property(weightsArb, (weights) => {
        const usable = NORTH_GAP.start - NORTH_GAP.end;
        const least = Math.min(MIN_SECTOR, Math.floor(usable / Math.max(1, weights.length)));
        for (const span of sectorSpans(weights))
          expect(span.end - span.start).toBeGreaterThanOrEqual(least);
      }),
      settings,
    );
  });

  it('gives a heavier sector at least as much angle as a lighter one', () => {
    fc.assert(
      fc.property(weightsArb, (weights) => {
        const spans = sectorSpans(weights).map((s) => s.end - s.start);
        weights.forEach((a, i) =>
          weights.forEach((b, j) => {
            if (a > b) expect(spans[i]).toBeGreaterThanOrEqual((spans[j] as number) - 1);
          }),
        );
      }),
      settings,
    );
  });
});

describe('sheetRadii', () => {
  it("matches every artboard's disc: 0.105 of the sheet, never under E10f's 58 px for several changes", () => {
    expect(sheetRadii(720, 12)).toMatchObject({ r0: 76, rH: 296 }); // E01 75.6, 296
    expect(sheetRadii(560, 12).r0).toBe(59); // E01 1024, 58.8
    expect(sheetRadii(358, 12)).toMatchObject({ r0: 58, rH: 142 }); // E10f 58, 142.2
    expect(sheetRadii(358, 1).r0).toBe(38); // one change keeps the rings their room
  });
});

describe('ringBands', () => {
  const countsArb = fc.array(fc.integer({ min: 0, max: 900 }), { minLength: 1, maxLength: 8 });

  it('runs from r0 to rH in whole pixels, each band at least the spacing wide', () => {
    fc.assert(
      fc.property(countsArb, fc.integer({ min: 480, max: 1400 }), (counts, size) => {
        const { r0, rH } = sheetRadii(size);
        const bands = ringBands(counts, r0, rH, 26);
        expect(bands[0]?.inner).toBe(r0);
        expect(bands.at(-1)?.outer).toBe(rH);
        bands.forEach((band, k) => {
          expect(Number.isInteger(band.inner) && Number.isInteger(band.outer)).toBe(true);
          expect(band.outer - band.inner).toBeGreaterThanOrEqual(
            Math.min(26, Math.floor((rH - r0) / counts.length)),
          );
          if (k > 0) expect(band.inner).toBe(bands[k - 1]?.outer);
        });
      }),
      settings,
    );
  });

  it('follows the handoff √ rule when every ring holds the same number of modules', () => {
    const { r0, rH } = sheetRadii(720);
    const bands = ringBands([5, 5, 5, 5], r0, rH, 26);
    const offsets = bands.map((band) => band.outer - r0);
    // rk = r0 + (rH − r0)·√(k/H), to the pixel: no band is below the least width here.
    offsets.forEach((offset, k) =>
      expect(Math.abs(offset - (rH - r0) * Math.sqrt((k + 1) / 4))).toBeLessThanOrEqual(12),
    );
  });

  it("is the handoff's √ rule where every ring's modules fit (E01, E10f; ADR-0055)", () => {
    const outers = (bands: { outer: number }[]) => bands.map((b) => b.outer);
    expect(outers(ringBands([29, 5, 3], 76, 296, 14))).toEqual([203, 255, 296]); // E01
    expect(outers(ringBands([29, 5, 3], 59, 228, 14))).toEqual([156, 196, 228]); // E01 1024
    expect(outers(ringBands([29, 5, 3], 58, 142, 14))).toEqual([106, 126, 142]); // E10f
  });

  it('widens a ring whose modules would not fit, and only that far', () => {
    const plain = ringBands([3, 8, 40, 30, 12], 59, 228, 14);
    const heavy = ringBands([3, 8, 40, 300, 12], 59, 228, 14);
    const width = (b: { inner: number; outer: number } | undefined) =>
      (b?.outer ?? 0) - (b?.inner ?? 0);
    expect(width(heavy[3])).toBeGreaterThan(width(plain[3]));
    expect(width(heavy[0])).toBeLessThan(width(plain[0]));
  });

  it('widens a more populated ring', () => {
    const { r0, rH } = sheetRadii(720);
    const [a, b] = ringBands([200, 10], r0, rH, 26);
    const [c, d] = ringBands([10, 200], r0, rH, 26);
    expect((a?.outer ?? 0) - (a?.inner ?? 0)).toBeGreaterThan((c?.outer ?? 0) - (c?.inner ?? 0));
    expect((d?.outer ?? 0) - (d?.inner ?? 0)).toBeGreaterThan((b?.outer ?? 0) - (b?.inner ?? 0));
  });
});
