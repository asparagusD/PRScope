// The plot in the browser (jsdom): marks keep their identity across a filter, and the drawing
// anchors stay inside the sheet on real samples.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import { anchorsFor } from '$web/plot/anchors';
import { layoutPlot, type Layout } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');

function viewOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return buildView(result.report);
}

const props = (layout: Layout) => ({ layout, notAnalysed: 0, changedCount: 1 });

describe('Plot in the browser', () => {
  it('keeps each mark element when other marks are filtered out (keyed by path)', async () => {
    const layout = layoutPlot(viewOf('fan-in.json'), { size: 720, includeTests: true });
    const { container, rerender } = render(Plot, props(layout));
    const before = container.querySelector('[data-path="src/users.py"]');
    expect(before).not.toBeNull();
    const fewer = { ...layout, marks: layout.marks.filter((m) => !m.path.startsWith('tests/')) };
    await rerender(props(fewer));
    expect(container.querySelector('[data-path="src/users.py"]')).toBe(before);
    expect(container.querySelectorAll('g.mark')).toHaveLength(fewer.marks.length);
  });
});

describe.each(['prscope-c8.json', 'large-synthetic-2000.json', 'fan-in.json'])(
  'anchors of %s',
  (name) => {
    const layout = layoutPlot(viewOf(name), { size: 720, includeTests: true });
    const anchors = anchorsFor(layout);

    it('places one tick at every sector boundary', () => {
      expect(anchors.ticks).toHaveLength(layout.sectors.length + 1);
    });

    it('keeps sector labels inside the inner neatline, at distinct places', () => {
      const { inner } = anchors.frame;
      for (const label of anchors.sectorLabels) {
        expect(label.x).toBeGreaterThanOrEqual(inner.x);
        expect(label.x).toBeLessThanOrEqual(inner.x + inner.width);
        expect(label.y).toBeGreaterThanOrEqual(inner.y);
        expect(label.y).toBeLessThanOrEqual(inner.y + inner.height);
      }
      const places = new Set(anchors.sectorLabels.map((l) => `${l.x},${l.y}`));
      expect(places.size).toBe(anchors.sectorLabels.length);
    });

    it('draws one bar per aggregate off the centre, longest for the largest count', () => {
      const outer = layout.aggregates.filter((a) => a.ring > 0);
      expect(anchors.bars).toHaveLength(outer.length);
      const lengths = anchors.bars.map((b) => Math.hypot(b.x2 - b.x1, b.y2 - b.y1));
      const largest = outer.reduce((m, a) => Math.max(m, a.count), 0);
      outer.forEach((a, i) => {
        if (a.count === largest) {
          expect(lengths[i]).toBeGreaterThanOrEqual(Math.max(...lengths) - 1.5);
        }
      });
    });
  },
);
