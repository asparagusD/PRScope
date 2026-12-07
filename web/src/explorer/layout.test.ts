// The plot layout on real engine output (web/samples/): position snapshots for chain and fan-in,
// and the ADR-0014 hub and 2,000-module cases. Debug a wrong plot here, at the data, first.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  layoutPlot,
  layoutWith,
  overlaps,
  placeLabels,
  type Box,
  type Layout,
  type PlotInput,
} from '$web/plot/layout';
import { aggregateName } from '$web/plot/names';
import { parseReport } from './data/read';
import { buildView } from './data/view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');

function viewOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return buildView(result.report);
}

/** Positions as data: what the snapshot pins. */
function positions(layout: Layout) {
  return {
    rings: layout.rings.map((band) => `${band.label}: ${band.inner}-${band.outer} (${band.count})`),
    sectors: layout.sectors.map((s) => `${s.key}: ${s.start}-${s.end}`),
    marks: layout.marks.map(
      (m) => `${m.path} r${m.ring} (${m.x}, ${m.y})${m.label ? ` label ${m.label.anchor}` : ''}`,
    ),
    aggregates: layout.aggregates.map((a) => `${a.sector} r${a.ring} ×${a.count} ${a.weakest}`),
  };
}

describe('the layout of real samples', () => {
  it.each(['chain.json', 'fan-in.json'])('%s is placed as pinned', (name) => {
    expect(
      positions(layoutPlot(viewOf(name), { size: 720, includeTests: true })),
    ).toMatchSnapshot();
  });

  it('places the 2,000-module synthetic within the mark cap, losing nobody', () => {
    const view = viewOf('large-synthetic-2000.json');
    const layout = layoutPlot(view, { size: 720 });
    expect(layout.marks.length).toBeLessThanOrEqual(300);
    const placed = layout.marks.length + layout.aggregates.reduce((sum, a) => sum + a.count, 0);
    expect(placed).toBe(view.byPath.size);
    expect(layout.marks.every((m) => m.label === null)).toBe(true); // past 50, names come from the list
  });
});

describe('the hub fixture (ADR-0014: 900 direct dependents)', () => {
  const modules = Array.from({ length: 900 }, (_, i) => {
    const pkg = `pkg${i % 12}`;
    return {
      path: `${pkg}/mod${String(i).padStart(3, '0')}.py`,
      hops: 1,
      changed: false,
      basis: 'confirmed' as const,
      status: 'parsed' as const,
      role: 'source' as const,
      sector: pkg,
    };
  });
  const hub = {
    path: 'core/hub.py',
    hops: 0,
    changed: true,
    basis: null,
    status: 'parsed' as const,
    role: 'source' as const,
    sector: 'core',
  };
  const input: PlotInput = {
    rings: [{ modules: [hub, ...modules] }],
    tests: { importsChanged: [], importsAffected: [], nameMatch: [] },
  };

  it('keeps every dependent, as a mark or in a counted aggregate on ring 1', () => {
    const layout = layoutPlot(input, { size: 720 });
    const placed = layout.marks.length + layout.aggregates.reduce((sum, a) => sum + a.count, 0);
    expect(placed).toBe(901);
    expect(layout.marks.length).toBeLessThanOrEqual(300);
    expect(layout.aggregates.every((a) => a.ring === 1 && a.weakest === 'confirmed')).toBe(true);
    expect(layout.rings.map((band) => band.label)).toEqual(['1']);
  });

  it('names each aggregate by package, count and weakest basis (the ADR-0014 legibility gate)', () => {
    const layout = layoutPlot(input, { size: 720 });
    const names = layout.aggregates.map((a) => aggregateName(a, '1'));
    expect(names.some((n) => / 1 hop: 75 modules, 75 confirmed; weakest confirmed$/.test(n))).toBe(
      true,
    );
    expect(new Set(names).size).toBe(names.length);
  });

  it('gives ring 1 the whole plot, and counts whole packages until 300 marks are left', () => {
    const layout = layoutPlot(input, { size: 720 });
    const band = layout.rings[0];
    expect(band && band.outer - band.inner).toBeGreaterThan(150);
    // At the 12 px pitch every package fits; the 300-mark cap (ADR-0014) counts whole packages
    // of 75 until the rest fit: 9 aggregates, 225 marks (ADR-0053).
    expect(layout.aggregates.map((a) => a.count)).toEqual(Array.from({ length: 9 }, () => 75));
    expect(layout.marks.filter((m) => m.ring === 1)).toHaveLength(225);
  });
});

describe('test sectors (E04)', () => {
  it('groups tests by their first two directories', () => {
    const layout = layoutPlot(viewOf('prscope-3541022.json'), { size: 720, includeTests: true });
    const tests = layout.sectors.filter((s) => s.group === 'test').map((s) => s.name);
    expect(tests).toContain('tests/unit');
    expect(tests).toContain('tests/integration');
    expect(tests.every((name) => name.split('/').length <= 2)).toBe(true);
  });
});

describe('ring bands on large reports (ADR-0057 D)', () => {
  const ring1 = (l: Layout) => l.marks.filter((m) => m.ring === 1).length;
  const edges = (l: Layout) => l.rings.map((b) => b.outer);
  /** 250 direct dependents in three sectors, then 10, 10 and 120 further out. */
  function ring1Heavy(): PlotInput {
    const at = (hops: number, n: number, sectors: number) =>
      Array.from({ length: n }, (_, i) => ({
        path: `p${i % sectors}/h${hops}_${i}.py`,
        hops,
        changed: false,
        basis: 'confirmed' as const,
        status: 'parsed' as const,
        role: 'source' as const,
        sector: `source:p${i % sectors}`,
      }));
    const change = {
      ...(at(0, 1, 1)[0] as ReturnType<typeof at>[number]),
      path: 'c.py',
      changed: true,
      basis: null,
    };
    const modules = [change, ...at(1, 250, 3), ...at(2, 10, 1), ...at(3, 10, 1), ...at(4, 120, 1)];
    return {
      rings: [{ modules }],
      tests: { importsChanged: [], importsAffected: [], nameMatch: [] },
    };
  }

  it("draws the pure √ bands on the 2,000-module report at 720 (E09's rule; its disc is 40 px)", () => {
    const layout = layoutPlot(viewOf('large-synthetic-2000.json'), { size: 720 });
    expect(edges(layout)).toEqual([153, 186, 210, 231, 249, 266, 281, 296]);
  });

  it('keeps the floor where nothing aggregates (E01 to the pixel)', () => {
    const view = viewOf('prscope-3541022.json');
    for (const size of [358, 600, 720])
      expect(edges(layoutPlot(view, { size }))).toEqual(edges(layoutWith(view, { size }, true)));
  });

  it('never draws fewer direct dependents than either rule at that width', () => {
    const cases: [PlotInput, number[]][] = [
      [viewOf('large-synthetic-150.json'), [358, 508, 600]],
      [viewOf('large-synthetic-2000.json'), [358, 600, 720]],
      [ring1Heavy(), [430, 600, 646, 720]],
    ];
    for (const [input, sizes] of cases)
      for (const size of sizes) {
        const most = Math.max(
          ring1(layoutWith(input, { size }, true)),
          ring1(layoutWith(input, { size }, false)),
        );
        expect(ring1(layoutPlot(input, { size })), `at ${size}`).toBe(most);
      }
  });

  it('gives the same layout warm as cold, whatever widths came before', () => {
    const warm = viewOf('large-synthetic-2000.json');
    for (const size of [600, 358, 720, 412, 600])
      expect(layoutPlot(warm, { size })).toEqual(
        layoutPlot(viewOf('large-synthetic-2000.json'), { size }),
      );
  });
});

describe('a pinned ring at 1024 (E03, G7 round 6 item 4)', () => {
  it.each([720, 576])('at %i ring 2 of 3541022 is named whole', (size) => {
    const layout = layoutPlot(viewOf('prscope-3541022.json'), { size });
    const ring = layout.marks.filter((m) => m.ring === 2);
    expect(ring).toHaveLength(5);
    const named = placeLabels(
      layout.marks,
      layout.aggregates,
      layout,
      new Set(ring.map((m) => m.path)),
    ).filter((m) => m.ring === 2 && m.label);
    expect(named.map((m) => m.path)).toEqual(ring.map((m) => m.path));
    // No name under the ring labels' column, and none on another.
    for (const [i, a] of named.entries())
      for (const b of named.slice(i + 1))
        expect(overlaps(a.label?.box as Box, b.label?.box as Box)).toBe(false);
  });
});

describe('an opened sector (E09, pkg7)', () => {
  const big = () => viewOf('large-synthetic-2000.json');
  const KEY = 'source:pkg7';

  it('takes 64° and, from 600 px, draws every one of its modules as a mark', () => {
    for (const size of [720, 600, 358]) {
      const layout = layoutPlot(big(), { size, open: KEY });
      const sector = layout.sectors.find((s) => s.key === KEY);
      expect(sector && sector.end - sector.start, `${size}`).toBe(1024); // 64° of 5,760
      // On the phone a 64° slice of a ring cannot hold twelve marks at the pitch: they group.
      if (size < 600) continue;
      const drawn = layout.marks.filter((m) => m.sector === KEY && !m.changed).length;
      const grouped = layout.aggregates.filter((a) => a.sector === KEY && a.ring > 0);
      expect(grouped, `${size}`).toEqual([]);
      expect(drawn, `${size}`).toBe(sector?.modules);
    }
  });

  it('leaves the rings where they were and tiles the other sectors round it', () => {
    for (const size of [720, 600, 358]) {
      const closed = layoutPlot(big(), { size });
      const open = layoutPlot(big(), { size, open: KEY });
      expect(open.rings).toEqual(closed.rings);
      const spans = open.sectors.map((s) => [s.start, s.end] as const);
      for (let i = 1; i < spans.length; i += 1) expect(spans[i]?.[0]).toBe(spans[i - 1]?.[1]);
      expect(spans[0]?.[0]).toBe(112);
      expect(spans.at(-1)?.[1]).toBe(5760 - 112);
      for (const [start, end] of spans) expect(end - start).toBeGreaterThan(0);
    }
  });

  it('names no module: the panel names them, and the change keeps its count (E09)', () => {
    for (const size of [720, 600, 358])
      expect(
        layoutPlot(big(), { size, open: KEY }).marks.filter((m) => m.label),
        `${size}`,
      ).toEqual([]);
  });

  it('changes nothing when the key names no sector', () => {
    expect(layoutPlot(big(), { size: 720, open: 'source:none' })).toEqual(
      layoutPlot(big(), { size: 720 }),
    );
  });
});
