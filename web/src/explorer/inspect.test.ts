// The inspector's content, as data, from real samples: the legs are the report's own why-path,
// the reason is said in plain words, and nothing appears that the report does not contain.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { buildView } from './data/view';
import { courseFor, inspect } from './inspect';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};
const SHA = (c: string) => c.repeat(40);
const pairs = (why: readonly string[]) => why.slice(0, -1).map((p, i) => [p, why[i + 1]]);

describe.each([
  'chain.json',
  'fan-in.json',
  'prscope-c8.json',
  'large-synthetic-150.json',
  'conditional-imports.json',
])('the legs of every affected module in %s', (name) => {
  const report = read(name);
  const view = buildView(report);
  const layout = layoutPlot(view, { size: 720, includeTests: true });

  it("are the report's why-path, importer first, in order", () => {
    for (const record of report.affected) {
      const inspection = inspect(view, `m:${record.path}`);
      expect(
        inspection?.legs.map((l) => [l.importer, l.imported]),
        record.path,
      ).toEqual(pairs(record.why));
      expect(inspection?.hops).toBe(record.hops);
      expect(inspection?.basis).toBe(record.basis);
    }
  });

  it('are drawn from the change outward, one leg per step', () => {
    for (const record of report.affected) {
      const legs = courseFor(view, layout, `m:${record.path}`);
      expect(legs.map((l) => [l.to, l.from])).toEqual(pairs(record.why).reverse());
    }
  });
});

describe('the reason, in plain words', () => {
  const view = buildView(read('conditional-imports.json'));

  it('names the limiting import and why it is conditional', () => {
    const inspection = inspect(view, 'm:src/both_paths.py');
    expect(inspection?.reason).toBe(
      'Conditional: the import at src/both_paths.py line 5 is inside a function.',
    );
  });

  it('says when a confirmed path also exists at a greater distance', () => {
    expect(inspect(view, 'm:src/both_paths.py')?.strongest).toEqual({
      basis: 'confirmed',
      hops: 2,
      path: ['src/both_paths.py', 'src/mid.py', 'src/target.py'],
    });
  });

  it('names a type-checking import', () => {
    expect(inspect(view, 'm:src/users/user_000.py')?.reason).toMatch(
      /^Conditional: the import at src\/users\/user_000\.py line 4 is inside TYPE_CHECKING\.$/,
    );
  });

  it('says a confirmed path is confirmed, and gives no strongest note', () => {
    const chain = inspect(buildView(read('chain.json')), 'm:src/main.py');
    expect(chain?.reason).toBe('Every step is a confirmed import, so the path is confirmed.');
    expect(chain?.strongest).toBeNull();
  });
});

describe('what else the inspector shows', () => {
  it('counts the modules that import this one directly in the report graph', () => {
    const report = read('fan-in.json');
    const index = report.graph.nodes.findIndex((n) => n.path === 'src/auth.py');
    const importers = new Set(report.graph.edges.filter((e) => e[1] === index).map((e) => e[0]));
    expect(inspect(buildView(report), 'm:src/auth.py')?.importers).toBe(importers.size);
  });

  it('shows a changed file as the change, with no legs', () => {
    const inspection = inspect(buildView(read('fan-in.json')), 'm:src/auth.py');
    expect(inspection).toMatchObject({ kind: 'changed', legs: [], hops: 0, basis: null });
    expect(inspection?.origin?.kind).toBe('modified');
  });

  it('shows a test module with its own why-path', () => {
    const report = read('fan-in.json');
    const record = report.tests.find((t) => t.path === 'tests/test_users.py');
    const inspection = inspect(buildView(report), 'm:tests/test_users.py');
    expect(inspection?.kind).toBe('test');
    expect(inspection?.legs.map((l) => [l.importer, l.imported])).toEqual(pairs(record?.why ?? []));
  });

  it("lists the file's diagnostics", () => {
    const inspection = inspect(buildView(read('syntax-error-hub.json')), 'm:src/hub.py');
    expect(inspection?.diagnostics.map((d) => d.code)).toContain('syntax-error');
  });

  it("says when the report's graph was cut", () => {
    const report = read('chain.json');
    const cut = { ...report, graph: { ...report.graph, truncated: true } };
    expect(inspect(buildView(cut), 'm:src/main.py')?.notices.join(' ')).toMatch(/graph was cut/);
    expect(inspect(buildView(report), 'm:src/main.py')?.notices).toEqual([]);
  });

  it('marks a leg whose import is missing from the graph, and never invents its basis', () => {
    const report = read('chain.json');
    const bare = { ...report, graph: { ...report.graph, edges: [] } };
    const legs = inspect(buildView(bare), 'm:src/main.py')?.legs ?? [];
    expect(legs.length).toBeGreaterThan(0);
    for (const leg of legs) expect(leg).toMatchObject({ basis: null, line: null });
  });
});

describe('the GitHub link', () => {
  const withRepo = (report: Report, merge: string | null = SHA('b')): Report => ({
    ...report,
    pull_request: {
      ...report.pull_request,
      repository: 'octo/repo',
      head: SHA('a'),
      merge_base: merge,
    },
  });

  it('is absent without a repository slug (a local run)', () => {
    expect(inspect(buildView(read('chain.json')), 'm:src/main.py')?.link).toBeNull();
  });

  it('points at the head commit for a file that exists there', () => {
    const view = buildView(withRepo(read('chain.json')));
    expect(inspect(view, 'm:src/main.py')?.link).toBe(
      `https://github.com/octo/repo/blob/${SHA('a')}/src/main.py`,
    );
  });

  it('points at the merge-base for a deleted module, and is absent without one', () => {
    const report = read('deleted-module.json');
    const ghost = report.graph.nodes.find((n) => n.status === 'ghost')?.path as string;
    expect(inspect(buildView(withRepo(report)), `m:${ghost}`)?.link).toBe(
      `https://github.com/octo/repo/blob/${SHA('b')}/${ghost}`,
    );
    expect(inspect(buildView(withRepo(report, null)), `m:${ghost}`)?.link).toBeNull();
  });
});
