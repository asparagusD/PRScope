// Properties of the radial layout (ADR-0014) over generated inputs: every module is placed once
// or counted in one aggregate, marks keep the minimum spacing, sit in their band and sector, and
// the output does not depend on input order.
import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import type { Basis } from '$web/ui/marks/basis';
import { TURN } from './trig';
import {
  NORTH_GAP,
  courseLine,
  placeLabels,
  layoutPlot,
  type Layout,
  type PlotInput,
  type PlotModuleInput,
  type PlotTestInput,
} from './layout';

const SIZE = 720;
const SPACING = 24;
const SEED = 20261205; // fixed, so a failure reproduces; fast-check prints the path to shrink

const basis = fc.constantFrom<Basis>('confirmed', 'conditional', 'heuristic', 'not-analysed');
const moduleArb = fc.record({
  pkg: fc.constantFrom('', 'app', 'core', 'pkg0', 'pkg1', 'pkg2', 'util', 'z'),
  name: fc.stringMatching(/^[a-z][a-z0-9_]{0,9}$/),
  hops: fc.integer({ min: 0, max: 12 }),
  basis,
});
const testArb = fc.record({
  dir: fc.constantFrom('tests', 'tests/unit', 'app/tests'),
  name: fc.stringMatching(/^[a-z]{1,8}$/),
  hops: fc.option(fc.integer({ min: 1, max: 6 }), { nil: null }),
  basis,
});

function toInput(
  modules: readonly { pkg: string; name: string; hops: number; basis: Basis }[],
  tests: readonly { dir: string; name: string; hops: number | null; basis: Basis }[],
): PlotInput {
  const seen = new Set<string>();
  const plotted: PlotModuleInput[] = [];
  for (const m of modules) {
    const path = m.pkg ? `${m.pkg}/${m.name}.py` : `${m.name}.py`;
    if (seen.has(path)) continue;
    seen.add(path);
    const changed = m.hops === 0;
    const status = m.basis === 'not-analysed' ? 'not-analysed' : 'parsed';
    plotted.push({
      path,
      hops: m.hops,
      changed,
      basis: changed ? null : m.basis,
      status,
      role: 'source',
      sector: m.pkg,
    });
  }
  const records: PlotTestInput[] = tests.map((t) => ({
    path: `${t.dir}/test_${t.name}.py`,
    relation:
      t.hops === null ? 'name-match' : t.hops === 1 ? 'imports-changed' : 'imports-affected',
    basis: t.hops === null ? 'heuristic' : t.basis === 'heuristic' ? 'confirmed' : t.basis,
    hops: t.hops,
  }));
  return {
    rings: [{ modules: plotted }],
    tests: {
      importsChanged: records.filter((r) => r.relation === 'imports-changed'),
      importsAffected: records.filter((r) => r.relation === 'imports-affected'),
      nameMatch: records.filter((r) => r.relation === 'name-match'),
    },
  };
}

const inputArb = fc
  .tuple(fc.array(moduleArb, { maxLength: 420 }), fc.array(testArb, { maxLength: 60 }))
  .map(([modules, tests]) => toInput(modules, tests));

/** Same records, reordered and split across rings differently. */
function shuffled(input: PlotInput, seed: number): PlotInput {
  let state = seed >>> 0 || 1;
  const rand = (n: number) => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state % n;
  };
  const shuffle = <T>(list: readonly T[]): T[] => {
    const out = [...list];
    for (let i = out.length - 1; i > 0; i -= 1) {
      const j = rand(i + 1);
      [out[i], out[j]] = [out[j] as T, out[i] as T];
    }
    return out;
  };
  const modules = shuffle(input.rings.flatMap((ring) => ring.modules));
  const cut = rand(modules.length + 1);
  return {
    rings: [{ modules: modules.slice(cut) }, { modules: modules.slice(0, cut) }],
    tests: {
      importsChanged: shuffle(input.tests.importsChanged),
      importsAffected: shuffle(input.tests.importsAffected),
      nameMatch: shuffle(input.tests.nameMatch),
    },
  };
}

const options = (includeTests: boolean) => ({ size: SIZE, minSpacing: SPACING, includeTests });
const run = (property: fc.IPropertyWithHooks<[PlotInput]> | fc.IProperty<[PlotInput]>) =>
  fc.assert(property, { seed: SEED, numRuns: 120 });

/** Angle of a point in turn units, clockwise from north, in [0, TURN). */
function angleOf(layout: Layout, x: number, y: number): number {
  const c = layout.centre;
  const radians = Math.atan2(x - c, c - y);
  return ((((radians / (2 * Math.PI)) * TURN) % TURN) + TURN) % TURN;
}

describe('layoutPlot', () => {
  it('places every module once or counts it in exactly one aggregate', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(true));
        const placed = [
          ...layout.marks.map((m) => m.path),
          ...layout.aggregates.flatMap((a) => a.members),
        ];
        const wanted = new Set(input.rings.flatMap((r) => r.modules.map((m) => m.path)));
        for (const t of [...input.tests.importsChanged, ...input.tests.importsAffected]) {
          if (!wanted.has(t.path)) wanted.add(t.path);
        }
        expect(placed.length).toBe(new Set(placed).size);
        expect(new Set(placed)).toEqual(wanted);
        for (const aggregate of layout.aggregates)
          expect(aggregate.count).toBe(aggregate.members.length);
        const nameOnly = input.tests.nameMatch
          .filter((t) => !wanted.has(t.path))
          .map((t) => t.path);
        expect(layout.unplotted.map((u) => u.path)).toEqual([...new Set(nameOnly)].sort());
      }),
    );
  });

  it('keeps every two marks at least the minimum spacing apart', () => {
    run(
      fc.property(inputArb, (input) => {
        const { marks } = layoutPlot(input, options(true));
        for (let i = 0; i < marks.length; i += 1) {
          for (let j = i + 1; j < marks.length; j += 1) {
            const a = marks[i] as (typeof marks)[number];
            const b = marks[j] as (typeof marks)[number];
            expect(Math.hypot(a.x - b.x, a.y - b.y), `${a.path} ${b.path}`).toBeGreaterThanOrEqual(
              SPACING,
            );
          }
        }
      }),
    );
  });

  it('keeps each mark and aggregate inside its ring band and sector, out of the north gap', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(true));
        const sectors = new Map(layout.sectors.map((s) => [s.key, s]));
        const items = [
          ...layout.marks.map((m) => ({ ...m, what: m.path })),
          ...layout.aggregates.map((a) => ({ ...a, what: `aggregate ${a.sector} ${a.ring}` })),
        ];
        for (const item of items) {
          const r = Math.hypot(item.x - layout.centre, item.y - layout.centre);
          if (item.ring === 0) {
            expect(r, item.what).toBeLessThanOrEqual(layout.r0);
            continue;
          }
          const band = layout.rings[item.ring - 1];
          const sector = sectors.get(item.sector);
          if (!band || !sector) throw new Error(`${item.what}: no band or sector`);
          expect(r, item.what).toBeGreaterThanOrEqual(band.inner - 1);
          expect(r, item.what).toBeLessThanOrEqual(band.outer + 1);
          const angle = angleOf(layout, item.x, item.y);
          const slack = (TURN * 1.5) / (2 * Math.PI * r); // 1.5 px of rounding, in turn units
          expect(angle, item.what).toBeGreaterThanOrEqual(sector.start - slack);
          expect(angle, item.what).toBeLessThanOrEqual(sector.end + slack);
          expect(angle).toBeGreaterThanOrEqual(NORTH_GAP.end - slack);
          expect(angle).toBeLessThanOrEqual(NORTH_GAP.start + slack);
        }
      }),
    );
  });

  it('gives the same output, to the last digit, when the input lists are shuffled', () => {
    run(
      fc.property(inputArb, fc.integer(), (input, seed) => {
        const a = layoutPlot(input, options(true));
        const b = layoutPlot(shuffled(input, seed), options(true));
        expect(JSON.stringify(b)).toBe(JSON.stringify(a));
      }) as unknown as fc.IProperty<[PlotInput]>,
    );
  });

  it('uses integer coordinates and radii, and sector angles that tile the sheet', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(true));
        for (const m of layout.marks)
          expect(Number.isInteger(m.x) && Number.isInteger(m.y)).toBe(true);
        for (const band of layout.rings)
          expect(Number.isInteger(band.inner) && Number.isInteger(band.outer)).toBe(true);
        let at: number = NORTH_GAP.end;
        for (const sector of layout.sectors) {
          expect(sector.start).toBe(at);
          at = sector.end;
        }
        if (layout.sectors.length) expect(at).toBe(NORTH_GAP.start);
      }),
    );
  });

  it('never shows more individual marks than the cap, and an aggregate keeps its weakest basis', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, { ...options(true), maxMarks: 60 });
        expect(layout.marks.length).toBeLessThanOrEqual(60);
        const order: readonly Basis[] = ['confirmed', 'conditional', 'heuristic', 'not-analysed'];
        for (const aggregate of layout.aggregates) {
          const present = order.filter((b) => aggregate.byBasis[b] > 0);
          expect(aggregate.weakest).toBe(present.length ? present[present.length - 1] : null);
        }
      }),
    );
  });

  it('merges rings beyond the depth cap into one final ring that says so', () => {
    const input = toInput(
      Array.from({ length: 12 }, (_, i) => ({
        pkg: 'app',
        name: `m${i}`,
        hops: i,
        basis: 'confirmed' as const,
      })),
      [],
    );
    const layout = layoutPlot(input, { ...options(false), maxRings: 8 });
    expect(layout.rings.map((band) => band.label)).toEqual([
      '1',
      '2',
      '3',
      '4',
      '5',
      '6',
      '7',
      '8+',
    ]);
    expect(layout.rings.at(-1)?.count).toBe(4);
    expect(layout.marks.find((m) => m.path === 'app/m11.py')?.ring).toBe(8);
  });

  it.each([
    ['nothing at all', [], 0, 0],
    [
      'one affected module and no change',
      [{ pkg: 'a', name: 'x', hops: 1, basis: 'confirmed' as const }],
      1,
      1,
    ],
    [
      'every module in one sector',
      Array.from({ length: 9 }, (_, i) => ({
        pkg: 'one',
        name: `m${i}`,
        hops: 1 + (i % 3),
        basis: 'heuristic' as const,
      })),
      3,
      1,
    ],
  ])('handles the boundary case of %s', (_, modules, rings, sectors) => {
    const layout = layoutPlot(toInput(modules, []), options(false));
    expect(layout.rings).toHaveLength(rings);
    expect(layout.sectors).toHaveLength(sectors);
    expect(layout.marks).toHaveLength(modules.length);
    expect(layout.aggregates).toEqual([]);
  });

  it('wraps a segment onto sub-rings in its band before aggregating it', () => {
    const input = toInput(
      Array.from({ length: 30 }, (_, i) => ({
        pkg: 'app',
        name: `m${String(i).padStart(2, '0')}`,
        hops: 1,
        basis: 'confirmed' as const,
      })),
      [],
    );
    const layout = layoutPlot(input, options(false));
    expect(layout.aggregates).toEqual([]);
    const radii = new Set(
      layout.marks.map((m) => Math.round(Math.hypot(m.x - layout.centre, m.y - layout.centre))),
    );
    expect(radii.size).toBeGreaterThan(1);
  });

  it('puts one changed module at the centre point, and several in a cluster in path order', () => {
    const one = layoutPlot(
      toInput([{ pkg: 'a', name: 'x', hops: 0, basis: 'confirmed' }], []),
      options(false),
    );
    expect(one.marks[0]).toMatchObject({ x: SIZE / 2, y: SIZE / 2, ring: 0 });
    const several = layoutPlot(
      toInput(
        ['c', 'a', 'b'].map((name) => ({ pkg: 'p', name, hops: 0, basis: 'confirmed' as const })),
        [],
      ),
      options(false),
    );
    const angles = several.marks.map((m) => angleOf(several, m.x, m.y));
    expect(several.marks.map((m) => m.path)).toEqual(['p/a.py', 'p/b.py', 'p/c.py']);
    expect(angles).toEqual([...angles].sort((x, y) => x - y));
  });

  it('labels outside the mark, toward the outside on each half, or centred a line off it, and drops a label that would collide', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(false));
        const labels = layout.marks.flatMap((m) => (m.label ? [{ m, l: m.label }] : []));
        for (const { m, l } of labels) {
          // A centred name sits a line under or over its mark (E01, E02).
          if (l.anchor === 'middle') {
            expect(Math.abs(l.y - m.y), m.path).toBe(16);
            continue;
          }
          // Outward, or on the inner side when outward has no room (E01's reporting/graph.py).
          const outward = l.anchor === (l.x >= layout.centre ? 'start' : 'end');
          if (!outward) {
            expect(l.y, m.path).toBe(m.y);
            continue;
          }
          if (m.ring > 0)
            expect(Math.hypot(l.x - layout.centre, l.y - layout.centre)).toBeGreaterThan(
              Math.hypot(m.x - layout.centre, m.y - layout.centre),
            );
        }
        for (let i = 0; i < labels.length; i += 1) {
          for (let j = i + 1; j < labels.length; j += 1) {
            const a = labels[i]?.l;
            const b = labels[j]?.l;
            if (!a || !b) continue;
            const apart =
              a.box.right <= b.box.left ||
              b.box.right <= a.box.left ||
              a.box.bottom <= b.box.top ||
              b.box.bottom <= a.box.top;
            expect(apart).toBe(true);
          }
        }
      }),
    );
  });
});

describe('layoutPlot, C10.7 states', () => {
  const many = (n: number, pkg: string, hops: number): PlotModuleInput[] =>
    Array.from({ length: n }, (_, i) => ({
      path: `${pkg}/m${String(i).padStart(3, '0')}.py`,
      hops,
      changed: false,
      basis: 'confirmed' as const,
      status: 'parsed' as const,
      role: 'source' as const,
      sector: pkg,
    }));
  const change: PlotModuleInput = {
    path: 'core/changed.py',
    hops: 0,
    changed: true,
    basis: null,
    status: 'parsed',
    role: 'source',
    sector: 'core',
  };
  const big: PlotInput = {
    rings: [
      { modules: [change, ...many(120, 'aa', 1), ...many(120, 'bb', 1), ...many(120, 'cc', 2)] },
    ],
    tests: { importsChanged: [], importsAffected: [], nameMatch: [] },
  };

  it('draws one empty first ring when the change has no dependents, so "1 hop 0" shows', () => {
    const alone = layoutPlot({ rings: [{ modules: [change] }], tests: big.tests }, { size: SIZE });
    expect(alone.rings.map((r) => [r.label, r.count])).toEqual([['1', 0]]);
    expect(alone.marks).toHaveLength(1);
  });

  it('names a changed file that could not be parsed in words beside its hatched mark (E10c)', () => {
    const unparsed: PlotModuleInput = { ...change, status: 'not-analysed' };
    const plot = layoutPlot({ rings: [{ modules: [unparsed] }], tests: big.tests }, { size: SIZE });
    expect(plot.marks[0]?.label?.text).toBe('core/changed.py · not parsed');
    const parsed = layoutPlot({ rings: [{ modules: [change] }], tests: big.tests }, { size: SIZE });
    expect(parsed.marks[0]?.label?.text).toBe('core/changed.py');
  });

  it('with tests off, draws no sector for test files that are only the change (E01)', () => {
    const changedTest: PlotModuleInput = {
      ...change,
      path: 'tests/test_core.py',
      role: 'test',
      sector: 'tests',
    };
    const input: PlotInput = {
      rings: [{ modules: [change, changedTest, ...many(3, 'aa', 1)] }],
      tests: big.tests,
    };
    const off = layoutPlot(input, { size: SIZE });
    expect(off.sectors.map((s) => s.key)).toEqual(['source:aa', 'source:core']);
    expect(off.marks.filter((m) => m.changed).map((m) => m.path)).toContain('tests/test_core.py');
    const on = layoutPlot(input, { size: SIZE, includeTests: true });
    expect(on.sectors.map((s) => s.key)).toContain('test:tests');
  });

  it('at the phone sheet, draws twelve changed files as twelve marks, as E10f', () => {
    const modules: PlotModuleInput[] = Array.from({ length: 12 }, (_, i) => ({
      ...change,
      path: `core/c${String(i).padStart(2, '0')}.py`,
    }));
    const phone = layoutPlot(
      { rings: [{ modules: [...modules, ...many(30, 'aa', 1)] }], tests: big.tests },
      { size: 358 },
    );
    expect(phone.r0).toBe(58);
    expect(phone.marks.filter((m) => m.changed)).toHaveLength(12);
    expect(phone.aggregates.filter((a) => a.ring === 0)).toHaveLength(0);
  });

  it('draws no ring at all when nothing changed in Python', () => {
    const none = layoutPlot({ rings: [], tests: big.tests }, { size: SIZE });
    expect(none.rings).toEqual([]);
    expect(none.marks).toEqual([]);
  });
});

describe('courseLine', () => {
  it('draws legs from the change outward with each edge basis, and none it cannot place', () => {
    const input = toInput(
      [
        { pkg: 'a', name: 'changed', hops: 0, basis: 'confirmed' },
        { pkg: 'a', name: 'one', hops: 1, basis: 'confirmed' },
        { pkg: 'b', name: 'two', hops: 2, basis: 'conditional' },
      ],
      [],
    );
    const layout = layoutPlot(input, options(false));
    const legs = courseLine(layout, ['b/two.py', 'a/one.py', 'a/changed.py'], 2, (src, dst) =>
      src === 'b/two.py'
        ? { basis: 'conditional', line: 4 }
        : dst === 'a/changed.py'
          ? { basis: 'confirmed', line: 1 }
          : null,
    );
    expect(legs.map((leg) => [leg.from, leg.to, leg.basis, leg.line, leg.hop])).toEqual([
      ['a/changed.py', 'a/one.py', 'confirmed', 1, 1],
      ['a/one.py', 'b/two.py', 'conditional', 4, 2],
    ]);
  });

  it('marks the gap where a long path was cut in the middle', () => {
    const layout = layoutPlot(toInput([], []), options(false));
    const why = Array.from({ length: 32 }, (_, i) => `m${i}.py`);
    const legs = courseLine(layout, why, 40, () => null);
    expect(legs.filter((leg) => leg.elided)).toHaveLength(1);
  });
});

describe('placeLabels', () => {
  it('names a ring whole or not at all in the calm view, as E01', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(false));
        const several = layout.marks.filter((m) => m.ring === 0).length > 1;
        for (const ring of new Set(layout.marks.map((m) => m.ring))) {
          const on = layout.marks.filter((m) => m.ring === ring);
          const named = on.filter((m) => m.label).length;
          if (ring === 0 && several) expect(named).toBe(0);
          else expect([0, on.length], `ring ${ring}`).toContain(named);
        }
      }),
    );
  });

  it('names only the focus and the changed files, never two labels on one spot, nothing on keep', () => {
    run(
      fc.property(inputArb, (input) => {
        const layout = layoutPlot(input, options(false));
        const focus = new Set(layout.marks.filter((m, i) => i % 3 === 0).map((m) => m.path));
        const corner = { left: 0, top: 0, right: layout.size / 4, bottom: layout.size / 4 };
        const keep = [corner];
        const marks = placeLabels(layout.marks, layout.aggregates, layout, focus, (b) =>
          keep.some(
            (k) => b.left < k.right && k.left < b.right && b.top < k.bottom && k.top < b.bottom,
          ),
        );
        const labels = marks.flatMap((m) => (m.label ? [{ m, l: m.label }] : []));
        for (const { m, l } of labels) {
          const calm = layout.marks.find((o) => o.path === m.path)?.label;
          if (m.changed && calm) expect(l).toEqual(calm);
          else {
            expect(focus.has(m.path), m.path).toBe(true);
            expect(l.box.left >= corner.right || l.box.top >= corner.bottom, m.path).toBe(true);
          }
        }
        for (const [i, { l: first }] of labels.entries())
          for (const { l: second } of labels.slice(i + 1)) {
            const a = first.box;
            const b = second.box;
            expect(
              a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top,
            ).toBe(true);
          }
      }),
    );
  });

  it('names a lone focused module wherever its label fits, though the calm view had no room', () => {
    // Forty modules on ring 1 crowd one another's names; focusing each in turn names it.
    const modules = Array.from({ length: 40 }, (_, i) => ({
      pkg: 'p',
      name: `m${String(i).padStart(2, '0')}`,
      hops: 1,
      basis: 'confirmed' as Basis,
    }));
    const layout = layoutPlot(
      toInput([...modules, { pkg: 'p', name: 'c', hops: 0, basis: 'confirmed' }], []),
      options(false),
    );
    const unnamed = layout.marks.filter((m) => !m.changed && !m.label);
    expect(unnamed.length).toBeGreaterThan(0);
    for (const m of unnamed) {
      const named = placeLabels(layout.marks, layout.aggregates, layout, new Set([m.path])).find(
        (o) => o.path === m.path,
      );
      expect(named?.label?.text, m.path).toBe(`p/${m.path.split('/').at(-1)}`);
    }
  });
});
