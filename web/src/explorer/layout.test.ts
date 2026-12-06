// The plot layout on real engine output (web/samples/): position snapshots for chain and fan-in,
// and the ADR-0014 hub and 2,000-module cases. Debug a wrong plot here, at the data, first.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { layoutPlot, layoutWith, type Layout, type PlotInput } from '$web/plot/layout';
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
