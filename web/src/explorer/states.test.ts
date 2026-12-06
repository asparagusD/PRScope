// The content states, on the real samples that show them: no Python change, nothing
// affected, a changed file that could not be parsed, a test-only change, a cut graph, a plot
// drawn in groups with one sector opened. Each claim is checked against the report.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import { contentState, largeGuide, notReached, openSector, plotCaption, ringPanel } from './states';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const viewOf = (name: string) => {
  const result = parseReport(readFileSync(join(SAMPLES, `${name}.json`), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return buildView(result.report);
};

describe('content states', () => {
  it('no Python change: no graph, the other files listed', () => {
    const view = viewOf('no-python-change');
    const state = contentState(view);
    expect(state.noPython).toBe(true);
    expect(state.otherFiles).toEqual(
      view.report.changed.map((c) => ({ path: c.path, kind: c.kind })),
    );
    expect(state.nothingAffected).toBeNull();
  });

  it('nothing affected: says so, and that it is not proof', () => {
    const state = contentState(viewOf('hostile-paths'));
    expect(state.nothingAffected?.body).toMatch(/^No other module imports the changed files,/);
    expect(state.nothingAffected?.body).toContain('this is not proof that nothing depends on it');
  });

  it('a changed file that could not be parsed: its diagnostic and its dependents', () => {
    const view = viewOf('syntax-error-hub');
    const [unparsed] = contentState(view).unparsed;
    expect(unparsed).toMatchObject({
      path: 'src/hub.py',
      diagnostic: 'syntax-error',
      dependents: 3,
    });
    expect(unparsed?.sentence).toBe(
      'src/hub.py changed and could not be parsed (syntax-error). Its 3 dependents are still found from their own imports; what src/hub.py itself imports is not known.',
    );
    expect(view.byPath.get('src/hub.py')?.status).toBe('not-analysed');
    // E10c's line over the plot says the change was not parsed, in words.
    expect(plotCaption(layoutPlot(view, { size: 720 }), 1, 0, 1)).toBe(
      '4 modules plotted · 1 changed, not parsed · 2 at 1 hop · 1 at 2 hops',
    );
  });

  it('counts the unparsed part of a larger change in its caption phrase', () => {
    const view = viewOf('syntax-error-hub');
    const layout = layoutPlot(view, { size: 720 });
    expect(plotCaption(layout, 12, 0, 1)).toContain(' · 12 changed, 1 not parsed · ');
    expect(plotCaption(layout, 12, 0, 0)).toContain(' · 12 changed · ');
  });

  it('only tests changed: nothing scored, the tests at the centre', () => {
    const view = viewOf('prscope-tests-only');
    const state = contentState(view);
    expect(view.report.risk?.note).toBe('no-python-source-change');
    expect(state.testsOnly?.body).toBe(
      '1 test file changed and no source module, so no impact was scored. The changed tests are drawn at the centre.',
    );
    expect(state.nothingAffected).toBeNull();
    const layout = layoutPlot(view, { size: 720 });
    expect(layout.rings.map((r) => [r.label, r.count])).toEqual([['1', 0]]);
  });

  it('a cut graph: says where it was cut and what is still shown', () => {
    const view = viewOf('large-synthetic-2600');
    expect(view.report.graph.truncated).toBe(true);
    expect(contentState(view).truncated).toBe(
      "The report's import graph was cut at its size limit of 2,000 files. Every affected module is still listed and plotted; the import lines of files outside the graph are not shown.",
    );
    expect(contentState(viewOf('chain')).truncated).toBeNull();
  });

  it('fifty findings are fifty findings', () => {
    expect(viewOf('fifty-findings').report.findings).toHaveLength(50);
  });
});

describe('a plot drawn in groups', () => {
  const view = viewOf('large-synthetic-2000');
  const layout = layoutPlot(view, { size: 720 });

  it('has a guide whose counts are the report and the layout', () => {
    const guide = largeGuide(view, layout);
    expect(guide?.sentence).toMatch(/^2,100 modules, 1,999 potentially affected over 8 hops\./);
    expect(guide?.byHop.reduce((sum, h) => sum + h.count, 0)).toBe(view.report.affected.length);
    expect(largeGuide(viewOf('chain'), layoutPlot(viewOf('chain'), { size: 720 }))).toBeNull();
    // A 166-module report drawn narrow groups a few marks; it is not a large report.
    const c8 = viewOf('prscope-c8');
    expect(largeGuide(c8, layoutPlot(c8, { size: 360 }))).toBeNull();
  });

  it('opens a sector from one of its groups and names every module in it', () => {
    const group = layout.aggregates.find((a) => a.sector === 'source:pkg7');
    const sector = openSector(view, layout, `a:${group?.ring}:source:pkg7`);
    expect(sector?.name).toBe('pkg7');
    const inView = [...view.byPath.values()].filter((m) => m.sector === 'pkg7' && !m.changed);
    expect(sector?.modules.map((m) => m.path).sort()).toEqual(inView.map((m) => m.path).sort());
    const hops = sector?.modules.map((m) => m.hops) ?? [];
    expect(hops).toEqual([...hops].sort((a, b) => a - b));
    expect(openSector(view, layout, 'm:pkg7/mod7.py')).toBeNull();
  });

  it('counts the modules the change does not reach by any import (E01)', () => {
    const self = viewOf('prscope-3541022');
    const n = notReached(self.report);
    // 160 modules: 12 changed, 37 affected and the tests that import either are reached.
    const importing = new Set(
      self.report.tests.filter((t) => t.relation !== 'name-match').map((t) => t.path),
    );
    expect(n).toBe(160 - 12 - 37 - importing.size);
    expect(n).toBeGreaterThan(0);
    expect(plotCaption(layoutPlot(self, { size: 720 }), 12, n)).toMatch(/ · \d+ not reached$/);
  });

  it('captions the plot with what it holds', () => {
    expect(plotCaption(layout, view.counts.changedPython)).toMatch(
      /^2,000 modules plotted · 1 changed · 16 at 1 hop · 113 at 2 hops/,
    );
  });
});

describe('a pinned ring (E03)', () => {
  const view = viewOf('prscope-3541022');
  const layout = layoutPlot(view, { size: 720 });

  it('names ring 2 and lists its modules with their path to the change, from the report', () => {
    const panel = ringPanel(view, layout, 2);
    expect(panel?.title).toBe('Ring 2: two hops from the change');
    expect(panel?.sentence).toMatch(/^Each imports a module that imports a changed file\./);
    const two = view.report.affected.filter((a) => a.hops === 2).map((a) => a.path);
    expect(panel?.modules.map((m) => m.path)).toEqual([...two].sort());
    for (const m of panel?.modules ?? []) {
      const why = view.report.affected.find((a) => a.path === m.path)?.why ?? [];
      expect(m.via).toEqual(why.slice(1));
      expect(m.via).toHaveLength(2);
    }
  });

  it('gives a test on the ring its own test record path, set slanted', () => {
    const shown = layoutPlot(view, { size: 720, includeTests: true });
    const panel = ringPanel(view, shown, 2);
    const tests = panel?.modules.filter((m) => m.test) ?? [];
    expect(tests.length).toBeGreaterThan(0);
    for (const t of tests) expect(t.via.length).toBeGreaterThan(0);
  });

  it('is nothing when no ring is pinned or the ring is not drawn', () => {
    expect(ringPanel(view, layout, null)).toBeNull();
    expect(ringPanel(view, layout, 9)).toBeNull();
  });
});
