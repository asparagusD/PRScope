// The plot in the browser (jsdom): marks keep their identity across a filter, and the drawing
// anchors stay inside the sheet on real samples.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { anchorsFor } from '$web/plot/anchors';
import { courseOf } from '$web/plot/course';
import { layoutPlot, overlaps, textBox, type Layout } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import { courseFor } from './inspect';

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

describe('the keyboard path on fan-in (the plot is one tab stop)', () => {
  const layout = () => layoutPlot(viewOf('fan-in.json'), { size: 720, includeTests: true });
  const focused = () => document.activeElement?.getAttribute('data-stop') ?? null;

  it('has exactly one stop in the tab order', () => {
    const { container } = render(Plot, props(layout()));
    expect(container.querySelectorAll('[tabindex="0"]')).toHaveLength(1);
    expect(container.querySelector('[tabindex="0"]')?.getAttribute('data-stop')).toBe(
      'm:src/auth.py',
    );
  });

  it.each([
    [['Tab'], 'm:src/auth.py'],
    [['Tab', 'ArrowUp'], 'r:1'],
    [['Tab', 'ArrowUp', 'ArrowRight'], 'm:src/admin.py'],
    [['Tab', 'ArrowUp', 'ArrowRight', 'ArrowRight'], 'm:src/payments.py'],
    [['Tab', 'ArrowUp', 'ArrowRight', 'ArrowRight', 'ArrowUp'], 'm:src/main.py'],
    [['Tab', 'ArrowUp', 'ArrowRight', 'ArrowRight', 'ArrowUp', 'ArrowDown'], 'm:src/payments.py'],
    [['Tab', 'ArrowUp', 'ArrowLeft'], 'm:tests/test_auth.py'],
    [['Tab', 'ArrowUp', 'ArrowRight', 'Home'], 'm:src/auth.py'],
  ])('%j focuses %s', async (keys, stop) => {
    const user = userEvent.setup();
    render(Plot, props(layout()));
    for (const key of keys) await user.keyboard(key === 'Tab' ? '{Tab}' : `{${key}}`);
    expect(focused()).toBe(stop);
  });

  it('selects with Enter, keeps focus and selection apart, and clears with Escape', async () => {
    const user = userEvent.setup();
    const { container } = render(Plot, props(layout()));
    await user.keyboard('{Tab}{ArrowUp}{ArrowRight}{Enter}');
    const admin = container.querySelector('[data-stop="m:src/admin.py"]');
    expect(admin?.getAttribute('aria-pressed')).toBe('true');
    await user.keyboard('{ArrowRight}');
    expect(focused()).toBe('m:src/payments.py');
    expect(admin?.getAttribute('aria-pressed')).toBe('true');
    expect(
      container.querySelector('[data-stop="m:src/payments.py"]')?.getAttribute('aria-pressed'),
    ).toBe('false');
    await user.keyboard('{Escape}');
    expect(admin?.getAttribute('aria-pressed')).toBe('false');
  });

  it('emphasises a ring from its label, and Enter pins it until Escape', async () => {
    const user = userEvent.setup();
    const { container } = render(Plot, props(layout()));
    const svg = container.querySelector('svg.plot');
    await user.keyboard('{Tab}{ArrowUp}');
    expect(svg?.getAttribute('data-emphasis')).toBe('1');
    await user.keyboard('{Enter}{ArrowRight}');
    expect(svg?.getAttribute('data-emphasis')).toBe('1');
    expect(container.querySelector('[data-stop="r:1"]')?.getAttribute('aria-pressed')).toBe('true');
    await user.keyboard('{Escape}');
    expect(svg?.getAttribute('data-emphasis')).toBeNull();
  });

  it('selects with a click, and moves the roving focus there', async () => {
    const user = userEvent.setup();
    const { container } = render(Plot, props(layout()));
    const users = container.querySelector('[data-stop="m:src/users.py"]') as Element;
    await user.click(users);
    expect(users.getAttribute('aria-pressed')).toBe('true');
    expect(users.getAttribute('tabindex')).toBe('0');
  });
});

describe('accessible names and the summary', () => {
  it('names every stop, and describes the plot in words', () => {
    const { container } = render(
      Plot,
      props(layoutPlot(viewOf('fan-in.json'), { size: 720, includeTests: true })),
    );
    const name = (stop: string) =>
      container.querySelector(`[data-stop="${stop}"]`)?.getAttribute('aria-label');
    expect(name('m:src/users.py')).toBe('src/users.py, source module, 1 hop, confirmed');
    expect(name('m:tests/test_users.py')).toBe(
      'tests/test_users.py, test module, 2 hops, confirmed',
    );
    expect(name('m:src/auth.py')).toBe('src/auth.py, source module, changed in this pull request');
    expect(name('r:2')).toBe('Ring 2 hops: 3 modules');
    for (const stop of container.querySelectorAll('[data-stop]'))
      expect(stop.getAttribute('aria-label')).toBeTruthy();
    const svg = container.querySelector('svg.plot');
    const desc = container.querySelector(`#${svg?.getAttribute('aria-describedby')}`);
    expect(desc?.textContent).toBe(
      'The change, 1 changed file, is at the centre. 7 files sit on 2 rings by hops: 4 at 1 hop, 3 at 2 hops: 4 potentially affected modules and 3 related tests.',
    );
  });

  it('names an aggregate by its place, count and weakest basis', () => {
    const { container } = render(
      Plot,
      props(layoutPlot(viewOf('large-synthetic-2000.json'), { size: 720 })),
    );
    const aggregate = container.querySelector('[data-stop^="a:4:"]');
    expect(aggregate?.getAttribute('aria-label')).toMatch(
      /^pkg\d+, 4 hops: \d+ modules?, \d+ confirmed; weakest confirmed$/,
    );
  });
});

describe.each(['prscope-c8.json', 'large-synthetic-2000.json', 'fan-in.json'])(
  'anchors of %s',
  (name) => {
    const layout = layoutPlot(viewOf(name), { size: 720, includeTests: true });
    const anchors = anchorsFor(layout);

    it('places a tick only at the boundaries of labelled sectors (CRITIQUE-2 #8)', () => {
      const labelled = new Set(anchors.sectorLabels.map((l) => l.key));
      const units = new Set(
        layout.sectors.flatMap((s) => (labelled.has(s.key) ? [s.start, s.end] : [])),
      );
      expect(anchors.ticks).toHaveLength(units.size);
      expect(anchors.ticks.length).toBeLessThanOrEqual(layout.sectors.length + 1);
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

    it('draws one bar per group of two or more off the centre, longest for the largest', () => {
      const outer = layout.aggregates.filter((a) => a.ring > 0 && a.count > 1);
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

describe('a sector label at the phone width (break-ui, C10.7)', () => {
  it('fits both of its lines, the name and "n changed", inside the inner neatline', () => {
    const layout = layoutPlot(viewOf('hostile-paths.json'), { size: 358 });
    const anchors = anchorsFor(layout);
    const { inner } = anchors.frame;
    const advance = 6.5; // anchors.ts LETTER_ADVANCE, the estimate it places by
    for (const label of anchors.sectorLabels) {
      const lines = [label.text, ...(label.changed > 0 ? [`${label.changed} changed`] : [])];
      const width = Math.max(...lines.map((l) => [...l].length * advance));
      const left =
        label.anchor === 'start'
          ? label.x
          : label.anchor === 'end'
            ? label.x - width
            : label.x - width / 2;
      expect(left).toBeGreaterThanOrEqual(inner.x);
      expect(left + width).toBeLessThanOrEqual(inner.x + inner.width + 1);
    }
  });
});

describe('labels keep clear of counts and the frame (CRITIQUE-2 #2)', () => {
  it.each(['prscope-pr11.json', 'prscope-3541022.json', 'chain.json', 'hostile-paths.json'])(
    '%s: no module label touches a sector label or comes within 11 px of the sheet edge',
    (name) => {
      for (const size of [720, 600, 358]) {
        const layout = layoutPlot(viewOf(name), { size, includeTests: true });
        const anchors = anchorsFor(layout);
        const advance = 6.5; // anchors.ts LETTER_ADVANCE
        const sectorBoxes = anchors.sectorLabels.map((l) => {
          const lines = [l.text, ...(l.changed > 0 ? [`${l.changed} changed`] : [])];
          const width = Math.max(...lines.map((t) => [...t].length * advance));
          const left =
            l.anchor === 'start' ? l.x : l.anchor === 'end' ? l.x - width : l.x - width / 2;
          return { left, right: left + width, top: l.y - 8, bottom: l.y - 8 + 16 * lines.length };
        });
        for (const m of layout.marks) {
          if (!m.label || anchors.shed.has(m.path)) continue;
          const b = m.label.box;
          expect(b.left).toBeGreaterThanOrEqual(11);
          expect(b.right).toBeLessThanOrEqual(size - 11);
          for (const s of sectorBoxes) {
            const apart =
              b.right + 4 <= s.left ||
              s.right <= b.left - 4 ||
              b.bottom + 4 <= s.top ||
              s.bottom <= b.top - 4;
            expect(apart, `${m.path} against a sector label at ${size}`).toBe(true);
          }
        }
      }
    },
  );
});

describe('the change caption has a box for its knockout (CRITIQUE-2 #3)', () => {
  it('gives the caption of a many-file change the box it is knocked out by', () => {
    const anchors = anchorsFor(layoutPlot(viewOf('prscope-pr11.json'), { size: 720 }));
    const caption = anchors.caption;
    expect(caption).not.toBeNull();
    if (!caption) return;
    expect(caption.box.x).toBeLessThan(caption.x);
    expect(caption.box.x + caption.box.width).toBeGreaterThan(caption.x);
    expect(caption.box.y).toBeLessThan(caption.y);
    expect(caption.box.height).toBe(46); // the 34 px count and "changed" under it
  });
});

describe('the change is labelled at every size of report (CRITIQUE-2 #7)', () => {
  it.each([720, 600, 358])('a 2,000-module report labels its one change at %i', (size) => {
    const layout = layoutPlot(viewOf('large-synthetic-2000.json'), { size, includeTests: true });
    const anchors = anchorsFor(layout);
    expect(layout.marks.filter((m) => m.ring === 0)).toHaveLength(1);
    expect(anchors.caption).not.toBeNull();
    const changedSectors = layout.sectors.filter((s) => s.changed > 0).map((s) => s.key);
    for (const key of changedSectors) expect(anchors.sectorLabels.map((l) => l.key)).toContain(key);
  });
});

describe('an aggregated change always keeps its caption (G7)', () => {
  const samples = readdirSync(SAMPLES)
    .filter((n) => n.endsWith('.json'))
    .sort();
  it.each([720, 600, 358, 342, 300])('every sample at %i', (size) => {
    for (const name of samples) {
      for (const includeTests of [false, true]) {
        const layout = layoutPlot(viewOf(name), { size, includeTests });
        if (!layout.aggregates.some((a) => a.ring === 0)) continue;
        const caption = anchorsFor(layout).caption;
        expect(caption, `${name} at ${size}, tests ${includeTests}`).not.toBeNull();
        if (!caption) continue;
        const box = caption.box;
        for (const m of layout.marks) {
          const clear =
            m.x + 4.5 <= box.x ||
            box.x + box.width <= m.x - 4.5 ||
            m.y + 4.5 <= box.y ||
            box.y + box.height <= m.y - 4.5;
          expect(clear, `${name} at ${size}: ${m.path} under the caption`).toBe(true);
        }
      }
    }
  });
});

describe('hit circles and the pitch (ADR-0053)', () => {
  const samples = readdirSync(SAMPLES)
    .filter((n) => n.endsWith('.json'))
    .sort();
  it.each([720, 358])(
    'no two hit circles overlap, and marks keep a 12 px pitch (%i)',
    (size) => {
      for (const name of samples) {
        const layout = layoutPlot(viewOf(name), { size, includeTests: true });
        const anchors = anchorsFor(layout);
        const stops = [
          ...layout.marks.map((m) => ({ key: m.path, x: m.x, y: m.y, mark: true })),
          ...anchors.aggregateFocus.map((f) => ({ key: f.key, x: f.x, y: f.y, mark: false })),
        ];
        for (const [i, a] of stops.entries()) {
          const ra = anchors.hits.get(a.key) ?? 0;
          expect(ra, `${name} ${a.key}`).toBeGreaterThan(0);
          expect(ra).toBeLessThanOrEqual(12);
          for (const b of stops.slice(i + 1)) {
            const gap = Math.hypot(a.x - b.x, a.y - b.y);
            expect(
              ra + (anchors.hits.get(b.key) ?? 0),
              `${name}: ${a.key} and ${b.key}`,
            ).toBeLessThanOrEqual(gap);
            // The largest glyph is 12 px (D01) and is an aggregated change, alone at the centre;
            // two module nodes (8 px) keep at least 4 px between them.
            if (a.mark && b.mark)
              expect(gap, `${name}: ${a.key} and ${b.key}`).toBeGreaterThanOrEqual(12);
          }
        }
      }
    },
    30_000,
  );
});

describe('the north gutter holds only the ring labels (E01-E05, G7)', () => {
  const samples = readdirSync(SAMPLES)
    .filter((n) => n.endsWith('.json'))
    .sort();
  it.each([720, 358])(
    'no mark lies under a ring label (%i)',
    (size) => {
      for (const name of samples) {
        for (const includeTests of [false, true]) {
          const layout = layoutPlot(viewOf(name), { size, includeTests });
          for (const label of anchorsFor(layout).ringLabels) {
            const b = label.box;
            for (const m of layout.marks) {
              const under =
                m.x + 4 > b.x &&
                m.x - 4 < b.x + b.width &&
                m.y + 4 > b.y &&
                m.y - 4 < b.y + b.height;
              expect(under, `${name} at ${size}: ${m.path} under ring ${label.ring}`).toBe(false);
            }
          }
        }
      }
    },
    30_000,
  );
});

describe('no radar costume (CRITIQUE-2 #8)', () => {
  it.each([720, 358])('a group of one module is never drawn as a bar (%i)', (size) => {
    for (const name of ['prscope-3541022.json', 'large-synthetic-2000.json', 'prscope-c8.json']) {
      const layout = layoutPlot(viewOf(name), { size, includeTests: true });
      const anchors = anchorsFor(layout);
      const single = new Set(
        layout.aggregates
          .filter((a) => a.ring > 0 && a.count === 1)
          .map((a) => `${a.ring}:${a.sector}`),
      );
      for (const bar of anchors.bars) expect(single.has(bar.key), `${name} ${bar.key}`).toBe(false);
    }
  });

  it('the 2,000-module plot names about ten of its 100 sectors and ticks only those', () => {
    const layout = layoutPlot(viewOf('large-synthetic-2000.json'), {
      size: 720,
      includeTests: true,
    });
    expect(layout.sectors.length).toBeGreaterThan(90);
    const anchors = anchorsFor(layout);
    expect(anchors.ticks.length).toBeLessThanOrEqual(2 * 11);
    // E09: about ten sectors named, evenly spread, and the changed one.
    expect(anchors.sectorLabels.length).toBeLessThanOrEqual(11);
    expect(anchors.sectorLabels.length).toBeGreaterThanOrEqual(5);
  });
});

describe('a group of one never hides under a ring label (CRITIQUE-2 #8)', () => {
  it.each([720, 600, 358])(
    '2,000 modules at %i: a one-module node is clear wherever its cell allows',
    (size) => {
      const layout = layoutPlot(viewOf('large-synthetic-2000.json'), { size, includeTests: true });
      const anchors = anchorsFor(layout);
      const focus = new Map(anchors.aggregateFocus.map((f) => [f.key, f]));
      const under = (p: { x: number; y: number }) =>
        anchors.ringLabels.some(
          ({ box }) =>
            p.x + 6 > box.x &&
            box.x + box.width > p.x - 6 &&
            p.y + 6 > box.y &&
            box.y + box.height > p.y - 6,
        );
      for (const a of layout.aggregates.filter((g) => g.ring > 0 && g.count === 1)) {
        const p = focus.get(`${a.ring}:${a.sector}`);
        if (!p || !under(p)) continue;
        // Still under a label only when its whole cell is in the ring labels' column at north.
        const label = anchors.ringLabels.find((l) => l.ring === a.ring);
        expect(label, `${a.sector} ring ${a.ring} at ${size}`).toBeDefined();
        if (!label) continue;
        expect(Math.abs(a.x - layout.centre)).toBeLessThan(label.box.width / 2 + 6);
        expect(a.y).toBeLessThan(layout.centre);
      }
    },
  );
});

describe('source sector labels (E01)', () => {
  it('names a split sector by its last package, as E01 prints "analysis 13"', () => {
    const layout = layoutPlot(viewOf('prscope-3541022.json'), { size: 720 });
    const source = layout.sectors.filter((s) => s.group === 'source');
    expect(source.map((s) => s.label)).toEqual([
      'prscope',
      'analysis',
      'git',
      'github',
      'model',
      'reporting',
      'tools',
    ]);
    // The full package path stays the sector's name, for the list's search and the panel.
    expect(source.find((s) => s.label === 'analysis')?.name).toBe('prscope/analysis');
  });

  it('keeps the full path when two source sectors would share a label', () => {
    const modules = ['a/x/m.py', 'b/x/n.py', 'a/y/o.py'].map((path, i) => ({
      path,
      hops: i === 0 ? 0 : 1,
      changed: i === 0,
      basis: i === 0 ? null : ('confirmed' as const),
      status: 'parsed' as const,
      role: 'source' as const,
      sector: path.split('/').slice(0, 2).join('/'),
    }));
    const layout = layoutPlot(
      { rings: [{ modules }], tests: { importsChanged: [], importsAffected: [], nameMatch: [] } },
      { size: 720 },
    );
    expect(layout.sectors.map((s) => s.label)).toEqual(['a/x', 'y', 'b/x']);
  });
});

describe('an opened sector is named on the plot (E09)', () => {
  const layout = layoutPlot(viewOf('large-synthetic-2000.json'), { size: 720 });
  const key = 'source:pkg7';

  it('is not among the sampled labels when closed', () => {
    expect(anchorsFor(layout).sectorLabels.some((l) => l.key === key)).toBe(false);
  });

  it('gets its label, marked open, and the ticks that bound it', () => {
    const anchors = anchorsFor(layout, key);
    const label = anchors.sectorLabels.find((l) => l.key === key);
    expect(label?.text).toBe('pkg7 20 (open)');
    expect(label?.open).toBe(true);
    expect(anchors.sectorLabels.filter((l) => l.open)).toHaveLength(1);
    const sector = layout.sectors.find((s) => s.key === key);
    expect(anchors.ticks.length).toBeGreaterThan(anchorsFor(layout).ticks.length);
    expect(sector).toBeDefined();
  });

  it('draws the label in the plot when the sector is opened', () => {
    const { container } = render(Plot, { ...props(layout), openSector: key });
    const open = container.querySelector('.sector-label.open');
    expect(open?.textContent?.trim()).toBe('pkg7 20 (open)');
  });
});

describe('a two-line sector label at north (G7 round 9, "8 hops 6" beside "1 changed")', () => {
  it.each([720, 600])('at %i its "n changed" line stays above the outer ring', (size) => {
    const layout = layoutPlot(viewOf('large-synthetic-2000.json'), { size });
    const top = layout.centre - (layout.rings.at(-1)?.outer ?? 0);
    const north = anchorsFor(layout).sectorLabels.filter(
      (l) => l.changed > 0 && l.anchor === 'middle' && l.y < layout.centre,
    );
    expect(north.map((l) => l.key)).toEqual(['source:pkg0']);
    for (const label of north) expect(label.box.bottom).toBeLessThanOrEqual(top);
  });
});

describe('the 2,000-module plot on a phone (G7 round 11)', () => {
  const big = viewOf('large-synthetic-2000.json');
  const cases = [
    [358, undefined],
    [358, 'source:pkg7'],
    [720, 'source:pkg7'],
  ] as const;

  it.each(cases)('at %i (open: %s) the centre caption stays inside the disc', (size, open) => {
    const layout = layoutPlot(big, { size, open });
    const box = anchorsFor(layout, open ?? null).caption?.box;
    expect(box).toBeDefined();
    if (box) expect(box.y + box.height).toBeLessThanOrEqual(layout.centre + layout.r0);
  });

  it.each(cases)('at %i (open: %s) no sector label lies on a one-module node', (size, open) => {
    const layout = layoutPlot(big, { size, open });
    const anchors = anchorsFor(layout, open ?? null);
    const singles = layout.aggregates.filter((a) => a.ring > 0 && a.count === 1);
    expect(singles.length).toBeGreaterThan(0);
    for (const a of singles) {
      const at = anchors.aggregateFocus.find((f) => f.key === `${a.ring}:${a.sector}`);
      expect(at).toBeDefined();
      if (!at) continue;
      for (const label of anchors.sectorLabels)
        expect(
          at.x + 4 <= label.box.left ||
            at.x - 4 >= label.box.right ||
            at.y + 4 <= label.box.top ||
            at.y - 4 >= label.box.bottom,
          `${label.key} over ${a.sector} ring ${a.ring}`,
        ).toBe(true);
    }
  });
});

describe('a kept centre count and the names round it (G7 round 13 sweep)', () => {
  it.each([358, 576, 720])('worked-example at %i: no drawn name touches "2 changed"', (size) => {
    const layout = layoutPlot(viewOf('worked-example.json'), { size });
    const anchors = anchorsFor(layout);
    const box = anchors.caption?.box;
    expect(box).toBeDefined();
    if (!box) return;
    for (const m of layout.marks) {
      if (!m.label || anchors.shed.has(m.path)) continue;
      const b = m.label.box;
      expect(
        b.right <= box.x ||
          b.left >= box.x + box.width ||
          b.bottom <= box.y ||
          b.top >= box.y + box.height,
        m.path,
      ).toBe(true);
    }
  });
});

describe('a course label keeps off the ring labels (G7 round 13)', () => {
  it.each([
    ['prscope-3541022.json', 720],
    ['prscope-3541022.json', 576],
    ['large-synthetic-150.json', 576],
    ['conditional-imports.json', 720],
  ] as const)('%s at %i: every selection in turn', (name, size) => {
    const view = viewOf(name);
    const layout = layoutPlot(view, { size });
    const anchors = anchorsFor(layout);
    const rings = anchors.ringLabels.map(({ box }) => ({
      left: box.x,
      top: box.y,
      right: box.x + box.width,
      bottom: box.y + box.height,
    }));
    let labels = 0;
    for (const mark of layout.marks) {
      const legs = courseOf(courseFor(view, layout, `m:${mark.path}`), anchors.fixed, size);
      for (const leg of legs) {
        if (!leg.label) continue;
        labels += 1;
        const box = textBox(leg.label.x, leg.label.y, leg.label.text, leg.label.anchor);
        for (const ring of rings)
          expect(overlaps(box, ring), `${mark.path}: ${leg.label.text}`).toBe(false);
      }
    }
    expect(labels).toBeGreaterThan(0);
  });
});

describe('one-module nodes keep clear of each other (G7 round 14)', () => {
  const pairs = (name: string, size: number, open?: string) => {
    const layout = layoutPlot(viewOf(name), { size, open });
    const anchors = anchorsFor(layout, open ?? null);
    const single = new Set(
      layout.aggregates
        .filter((a) => a.ring > 0 && a.count === 1)
        .map((a) => `${a.ring}:${a.sector}`),
    );
    const nodes = [
      ...layout.marks.map((m) => ({ x: m.x, y: m.y })),
      ...anchors.aggregateFocus.filter((f) => single.has(f.key)),
    ];
    let close = 0;
    for (const [i, a] of nodes.entries())
      // A node is 8 px with a 1.5 px outline; under 9 px two outlines cross.
      for (const b of nodes.slice(i + 1)) if (Math.hypot(a.x - b.x, a.y - b.y) < 9) close += 1;
    return close;
  };

  it.each([
    ['large-synthetic-2000.json', 720, undefined],
    ['large-synthetic-2000.json', 720, 'source:pkg7'],
    ['large-synthetic-2000.json', 576, undefined],
    ['large-synthetic-2600.json', 720, undefined],
    ['large-synthetic-2600.json', 576, undefined],
    ['large-synthetic-2600.json', 720, 'source:pkg1'],
  ] as const)('%s at %i (open: %s): no two 8 px nodes overlap', (name, size, open) => {
    expect(pairs(name, size, open)).toBe(0);
  });

  it('130 sectors at 576 with one open: 2.2° each, so a pair on a 14 px band may touch', () => {
    // Ring 6 is 14 px wide there: two neighbours have 7.6 px of arc and 4 px of band between them.
    expect(pairs('large-synthetic-2600.json', 576, 'source:pkg1')).toBeLessThanOrEqual(2);
  });

  it('on a phone 100 sectors have less arc than a node: nodes may touch, never coincide', () => {
    // At 358 a ring-1 sector is about 3 px of arc; the list is the control there (ADR-0053).
    for (const [name, open] of [
      ['large-synthetic-2000.json', undefined],
      ['large-synthetic-2000.json', 'source:pkg7'],
      ['large-synthetic-2600.json', undefined],
    ] as const) {
      const layout = layoutPlot(viewOf(name), { size: 358, open });
      const anchors = anchorsFor(layout, open ?? null);
      for (const a of layout.aggregates.filter((g) => g.ring > 0))
        expect(anchors.hits.get(`${a.ring}:${a.sector}`), `${name} ${a.sector}`).toBeGreaterThan(0);
    }
  });
});

describe('an opened sector is always ruled (G7 round 15)', () => {
  it.each([720, 576, 358])(
    'at %i every sector of the 2,000 sample opens between two rules',
    (size) => {
      const view = viewOf('large-synthetic-2000.json');
      // Every seventh sector: a layout of 2,000 modules per opened sector is slow to repeat 100 times.
      for (const sector of layoutPlot(view, { size }).sectors.filter((_, i) => i % 7 === 0)) {
        const layout = layoutPlot(view, { size, open: sector.key });
        expect(
          anchorsFor(layout, sector.key).ticks.filter((t) => t.open),
          `${sector.key} at ${size}`,
        ).toHaveLength(2);
      }
    },
  );
});

describe('the empty first ring says so (E10b)', () => {
  it('places "No other module imports the changed files." inside ring 1, under the change', () => {
    const layout = layoutPlot(viewOf('hostile-paths.json'), { size: 720 });
    const note = anchorsFor(layout).emptyNote;
    const ring = layout.rings[0];
    expect(ring?.count).toBe(0);
    expect(note?.x).toBe(layout.centre);
    expect(
      note && ring && note.y > layout.centre + layout.r0 && note.y < layout.centre + ring.outer,
    ).toBe(true);
    const { container } = render(Plot, props(layout));
    expect(container.querySelector('.empty-note')?.textContent?.trim()).toBe(
      'No other module imports the changed files.',
    );
  });

  it('says so too when the change is one counted dot (fifty-findings, G7)', () => {
    const layout = layoutPlot(viewOf('fifty-findings.json'), { size: 720 });
    expect(layout.marks).toHaveLength(0);
    expect(layout.aggregates.some((a) => a.ring === 0)).toBe(true);
    expect(anchorsFor(layout).emptyNote).not.toBeNull();
  });

  it('is absent when the first ring holds a module', () => {
    expect(anchorsFor(layoutPlot(viewOf('fan-in.json'), { size: 720 })).emptyNote).toBeNull();
  });
});

describe("sector labels count each sector's dependents, as E01", () => {
  it('3541022: the counts leave out the changed files and sum to the dependents', () => {
    const layout = layoutPlot(viewOf('prscope-3541022.json'), { size: 720 });
    const labels = anchorsFor(layout).sectorLabels;
    for (const label of labels) {
      const sector = layout.sectors.find((s) => s.key === label.key);
      expect(label.count, label.key).toBe((sector?.modules ?? 0) - (sector?.changed ?? 0));
    }
    expect(labels.find((l) => l.name === 'github')?.count).toBe(1);
  });
});
