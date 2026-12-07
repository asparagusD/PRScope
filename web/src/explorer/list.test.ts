// The List view's rows and counts against the report itself: every filtered number is
// recomputed here straight from report records, never from list.ts.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { BASES, type Basis } from '$web/ui/marks/basis';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { buildView } from './data/view';
import {
  allRows,
  basisCounts,
  COLUMNS,
  DEFAULT_SORT,
  LIST_TABS,
  NO_FILTERS,
  plotInputFor,
  rowsFor,
  sortRows,
  tabCounts,
  testCount,
  type Filters,
} from './list';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};

/** prscope-c8 with every basis present: real paths and why-paths, bases dealt in turn. */
function mixed(): Report {
  const report = structuredClone(read('prscope-c8.json')) as {
    -readonly [K in keyof Report]: unknown;
  } & Report;
  const deal = <T extends { basis: Basis }>(list: readonly T[]) =>
    list.map((item, i) => ({ ...item, basis: BASES[i % BASES.length] as Basis }));
  return { ...report, affected: deal(report.affected), tests: deal(report.tests) } as Report;
}

const report = mixed();
const view = buildView(report);
const roleOf = (path: string) =>
  report.graph.nodes.find((n) => n.path === path)?.role ??
  (report.changed.find((c) => c.path === path)?.role === 'test' ? 'test' : 'source');

/** The expected counts, from report records only. */
function expected(filters: Filters) {
  const q = filters.query.trim().toLowerCase();
  const match = (path: string) => q === '' || path.toLowerCase().includes(q);
  const keep = (basis: Basis, test: boolean) =>
    !filters.hidden.has(basis) && (filters.tests || !test);
  const affected = (pick: (hops: number) => boolean) => {
    const all = report.affected.filter((a) => pick(a.hops));
    return {
      shown: all.filter((a) => match(a.path) && keep(a.basis, roleOf(a.path) === 'test')).length,
      total: all.length,
    };
  };
  const testPaths = [...new Set(report.tests.map((t) => t.path))];
  const nearest = (path: string) =>
    report.tests
      .filter((t) => t.path === path)
      .sort(
        (a, b) =>
          (a.hops ?? 1e9) - (b.hops ?? 1e9) || BASES.indexOf(a.basis) - BASES.indexOf(b.basis),
      )[0] as Report['tests'][number];
  return {
    changed: {
      shown: report.changed.filter((c) => match(c.path)).length,
      total: report.changed.length,
    },
    direct: affected((h) => h === 1),
    transitive: affected((h) => h > 1),
    tests: {
      // The Tests table lists every test file whatever Show tests says (E05: Tests 55, tests off).
      shown: testPaths.filter((p) => match(p) && keep(nearest(p).basis, false)).length,
      total: testPaths.length,
    },
    findings: {
      shown: report.findings.filter((f) => match(f.subject)).length,
      total: report.findings.length,
    },
  };
}

const CASES: [string, Filters][] = [
  ['no filter', NO_FILTERS],
  ['confirmed off', { ...NO_FILTERS, hidden: new Set<Basis>(['confirmed']) }],
  [
    'conditional and heuristic off',
    { ...NO_FILTERS, hidden: new Set<Basis>(['conditional', 'heuristic']) },
  ],
  ['every basis off', { ...NO_FILTERS, hidden: new Set<Basis>(BASES) }],
  ['tests off', { ...NO_FILTERS, tests: false }],
  ['search "ANALYSIS"', { ...NO_FILTERS, query: 'ANALYSIS' }],
  ['search with no match', { ...NO_FILTERS, query: 'zzz-nothing' }],
  ['all at once', { hidden: new Set<Basis>(['not-analysed']), tests: false, query: ' prscope/ ' }],
];

describe.each(CASES)('counts with %s', (_, filters) => {
  it('equal a recomputation from the report, with the unfiltered total', () => {
    expect(tabCounts(view, filters)).toEqual(expected(filters));
  });

  it('match the rows each table shows', () => {
    const counts = tabCounts(view, filters);
    for (const tab of LIST_TABS)
      expect(rowsFor(view, tab, filters, DEFAULT_SORT[tab])).toHaveLength(counts[tab].shown);
  });

  it('give each chip the rows of its basis, whatever its own switch says', () => {
    const open = { ...filters, hidden: new Set<Basis>() };
    for (const basis of BASES) {
      const ids = new Set(
        (['direct', 'transitive', ...(filters.tests ? ['tests' as const] : [])] as const)
          .flatMap((tab) => rowsFor(view, tab, open, DEFAULT_SORT[tab]))
          .filter((row) => row.basis === basis)
          .map((row) => row.id),
      );
      expect(basisCounts(view, filters)[basis]).toBe(ids.size);
    }
  });

  it('remove hidden marks from the plot but never the change', () => {
    const input = plotInputFor(view, filters);
    const modules = input.rings.flatMap((r) => r.modules);
    expect(modules.filter((m) => m.changed)).toHaveLength(view.counts.changedPython);
    for (const m of modules) {
      if (m.changed) continue;
      expect(m.basis !== null && filters.hidden.has(m.basis)).toBe(false);
      if (!filters.tests) expect(m.role).not.toBe('test');
    }
  });
});

describe('the tables', () => {
  it('hold every record once: changed files, dependents by hops, test files, findings', () => {
    const rows = allRows(view);
    expect(rows.changed).toHaveLength(report.changed.length);
    expect(rows.direct.length + rows.transitive.length).toBe(report.affected.length);
    expect(rows.tests).toHaveLength(view.counts.relatedTests);
    expect(rows.findings).toHaveLength(report.findings.length);
    expect(rows.changed.every((r) => r.basis === null)).toBe(true);
  });

  it('say how each dependent is reached, from its own import line to the change', () => {
    const real = buildView(read('large-synthetic-150.json'));
    const deep = allRows(real).transitive.find((r) => r.hops === 4);
    // E05's "Why it is here": short names (as the plot labels them), ending at the change.
    const short = (p: string) => p.split('/').slice(-2).join('/');
    const origin = real.report.changed[0]?.path ?? '';
    expect(deep?.via).toMatch(/^line \d+( → [^/ ]+\/[^/ ]+:\d+){3} → [^/ ]+\/[^/ ]+$/);
    expect(deep?.via.endsWith(` → ${short(origin)}`)).toBe(true);
    expect(deep?.origin).toBe(origin);
  });

  it("give dependents E05's four columns, the chain last", () => {
    for (const tab of ['direct', 'transitive'] as const)
      expect(COLUMNS[tab].map((c) => c.label)).toEqual([
        'Module',
        'Hops',
        'Basis',
        'Why it is here',
      ]);
  });

  it("gives tests E07's columns and no Origin: the inspector has the chain", () => {
    expect(COLUMNS.tests.map((c) => c.label)).toEqual(['Test', 'Hops', 'Basis', 'Related by']);
  });

  it('count the tests chip as test files shown of all test files', () => {
    expect(testCount(view, NO_FILTERS)).toEqual({
      shown: view.counts.relatedTests,
      total: view.counts.relatedTests,
    });
  });
});

describe('sorting', () => {
  const rows = allRows(view).transitive;
  const paths = (list: readonly { path: string }[]) => list.map((r) => r.path);

  it('orders by path in code-point order, either way', () => {
    const asc = sortRows(rows, { key: 'path', dir: 'asc' });
    expect(paths(asc)).toEqual([...paths(rows)].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0)));
    expect(paths(sortRows(rows, { key: 'path', dir: 'desc' }))).toEqual([...paths(asc)].reverse());
  });

  it('orders by hops with ties by path, deepest first by default', () => {
    const sorted = sortRows(rows, DEFAULT_SORT.transitive);
    for (let i = 1; i < sorted.length; i++) {
      const [a, b] = [sorted[i - 1], sorted[i]] as [(typeof rows)[number], (typeof rows)[number]];
      expect((a.hops ?? 0) > (b.hops ?? 0) || (a.hops === b.hops && a.path < b.path)).toBe(true);
    }
  });

  it('orders by basis strongest first and keeps missing values last both ways', () => {
    const byBasis = sortRows(rows, { key: 'basis', dir: 'asc' }).map((r) => r.basis);
    expect(byBasis).toEqual(
      [...byBasis].sort((a, b) => BASES.indexOf(a as Basis) - BASES.indexOf(b as Basis)),
    );
    const tests = allRows(buildView(read('prscope-c8.json'))).tests;
    for (const dir of ['asc', 'desc'] as const) {
      const hops = sortRows(tests, { key: 'hops', dir }).map((r) => r.hops);
      const firstNull = hops.indexOf(null);
      if (firstNull >= 0) expect(hops.slice(firstNull).every((h) => h === null)).toBe(true);
    }
  });

  it('does not depend on the input order', () => {
    for (const key of ['path', 'hops', 'basis', 'via', 'origin'] as const) {
      const sort = { key, dir: 'asc' } as const;
      expect(sortRows([...rows].reverse(), sort)).toEqual(sortRows(rows, sort));
    }
  });
});
