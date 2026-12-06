// The view-model is the only thing components read. Its counts must equal the report's own
// stats (nothing invented, nothing dropped), on every real sample.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { parseReport } from './read';
import { BASES, buildView } from './view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../../samples');
const NAMES = readdirSync(SAMPLES)
  .filter((name) => name.endsWith('.json'))
  .sort();

function viewOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return { report: result.report, view: buildView(result.report) };
}

describe.each(NAMES)('the view of %s', (name) => {
  const { report, view } = viewOf(name);
  const { stats } = report;

  it("counts exactly what the report's stats say", () => {
    expect(view.counts).toMatchObject({
      changedPython: stats.changed_python,
      changedOther: stats.changed_other,
      direct: stats.direct,
      transitive: stats.transitive,
      packageInitOnly: stats.package_init_only,
      relatedTests: stats.related_tests,
      noImportingTest: stats.no_importing_test,
      noRelatedTest: stats.no_related_test,
    });
  });

  it('counts affected modules by basis, every one once', () => {
    const total = BASES.reduce((sum, basis) => sum + view.counts.affectedByBasis[basis], 0);
    expect(total).toBe(report.affected.length);
  });

  it('counts drawn edges by basis, every one once', () => {
    const { confirmed, conditional } = view.counts.edgesByBasis;
    expect(confirmed + conditional).toBe(report.graph.edges.length);
  });

  it('puts the changed Python files on ring 0 and each affected module on its hop ring', () => {
    const changed = report.changed.filter((file) => file.is_python).map((file) => file.path);
    expect(view.rings[0]?.hops === 0 ? view.rings[0].modules.map((m) => m.path) : []).toEqual(
      [...new Set(changed)].sort(),
    );
    for (const record of report.affected) {
      const module = view.byPath.get(record.path);
      expect(module?.hops).toBe(record.hops);
      expect(module?.basis).toBe(record.basis);
    }
    const hops = view.rings.map((ring) => ring.hops);
    expect(hops).toEqual([...hops].sort((a, b) => a - b));
  });

  it('gives every plotted module one sector, and sector counts add up', () => {
    const plotted = view.rings.flatMap((ring) => ring.modules);
    expect(view.byPath.size).toBe(plotted.length);
    const names = view.sectors.map((sector) => sector.name);
    expect(names).toEqual([...names].sort());
    expect(view.sectors.reduce((sum, s) => sum + s.modules, 0)).toBe(plotted.length);
    expect(view.sectors.reduce((sum, s) => sum + s.changed, 0)).toBe(
      view.rings[0]?.hops === 0 ? view.rings[0].modules.length : 0,
    );
  });

  it('groups every test record once, by its relation', () => {
    const { importsChanged, importsAffected, nameMatch } = view.tests;
    expect(importsChanged.length + importsAffected.length + nameMatch.length).toBe(
      report.tests.length,
    );
    expect(view.tests.conftest).toBe(report.conftest_scopes);
    expect(view.tests.noImportingTest).toBe(report.no_importing_test);
  });

  it('gives a changed module no basis, only its analysis status', () => {
    for (const module of view.rings[0]?.hops === 0 ? view.rings[0].modules : []) {
      expect(module.changed).toBe(true);
      expect(module.basis).toBeNull();
    }
  });
});

describe('the view of a report with a parse failure', () => {
  it('marks the changed module that could not be analysed', () => {
    const { view } = viewOf('syntax-error-hub.json');
    expect(view.byPath.get('src/hub.py')?.status).toBe('not-analysed');
  });
});

describe('the sector of a module under two roots', () => {
  it('comes from the module name under the nearest root', () => {
    // chain.json: roots src and ".", so src/users.py is both "users" and "src.users".
    const { view } = viewOf('chain.json');
    expect(view.sectors.map((s) => s.name)).toEqual(['']);
    expect(view.byPath.get('src/users.py')?.packagePath).toEqual([]);
  });
});

describe('the view of a report with nothing to plot', () => {
  it('has no rings and no sectors when no Python file changed', () => {
    const { view } = viewOf('no-python-change.json');
    expect(view.rings).toEqual([]);
    expect(view.sectors).toEqual([]);
  });
});

describe('source sectors (E01)', () => {
  it('splits a package that holds most of the change into its subpackages, as E01 draws them', () => {
    const { view } = viewOf('prscope-3541022.json');
    const source = [...view.byPath.values()].filter((m) => m.role !== 'test');
    const names = [...new Set(source.map((m) => m.sector))].sort();
    expect(names).toEqual([
      'prscope',
      'prscope/analysis',
      'prscope/git',
      'prscope/github',
      'prscope/model',
      'prscope/reporting',
      'tools',
    ]);
    // A module directly in the split package keeps its name; one in a subpackage takes it.
    expect(view.byPath.get('src/prscope/analysis/blast_radius.py')?.sector).toBe(
      'prscope/analysis',
    );
  });

  it('splits only while one sector holds more than half of the source modules', () => {
    for (const name of NAMES) {
      const { view } = viewOf(name);
      const source = [...view.byPath.values()].filter((m) => m.role !== 'test');
      const counts = new Map<string, number>();
      for (const m of source) counts.set(m.sector, (counts.get(m.sector) ?? 0) + 1);
      for (const [sector, n] of counts) {
        const deeper = source.some(
          (m) =>
            m.sector === sector && m.packagePath.length > (sector ? sector.split('/').length : 0),
        );
        expect(n * 2 > source.length && deeper, `${name}: ${sector} ${n}`).toBe(false);
      }
    }
  });
});
