// The home plot draws each changed file at the centre, as S01 does (G7), at the layout's
// 18 px centre pitch, the same as the explorer's.
import { describe, expect, it } from 'vitest';
import { anchorsFor } from '$web/plot/anchors';
import { layoutPlot } from '$web/plot/layout';
import { home } from './home';
import { sample } from './sample';

describe('the home plot centre (G7)', () => {
  const wide = home.plots.hero.wide.layout;
  const changed = home.changedPython;

  it('draws one mark per changed file at 600, no counted aggregate', () => {
    expect(changed).toBe(12);
    expect(wide.marks.filter((m) => m.ring === 0)).toHaveLength(changed);
    expect(wide.aggregates.filter((a) => a.ring === 0)).toHaveLength(0);
    expect(anchorsFor(wide).caption).not.toBeNull();
  });

  it('keeps the changed marks inside the disc and 18 px apart or more', () => {
    const centre = wide.marks.filter((m) => m.ring === 0);
    for (const m of centre)
      expect(Math.hypot(m.x - wide.centre, m.y - wide.centre)).toBeLessThan(wide.r0);
    for (const a of centre)
      for (const b of centre)
        if (a !== b) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(18);
  });

  it("draws one mark per changed file at 358 too, on E10f's 58 px disc", () => {
    const narrow = home.plots.hero.narrow.layout;
    expect(narrow.r0).toBe(58);
    expect(narrow.marks.filter((m) => m.ring === 0)).toHaveLength(changed);
    expect(narrow.aggregates.filter((a) => a.ring === 0)).toHaveLength(0);
  });

  it('is the layout the explorer draws at the same size', () => {
    const explorer = layoutPlot(sample.view, { size: 600 });
    expect(explorer.marks.filter((m) => m.ring === 0)).toHaveLength(12);
  });
});
