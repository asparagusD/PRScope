// @vitest-environment node
// The plot renders on the server, with no JavaScript, from real samples: the site can print it.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');

function plotOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  const view = buildView(result.report);
  const layout = layoutPlot(view, { size: 720, includeTests: true });
  const props = {
    layout,
    notAnalysed: result.report.stats.not_analysed,
    changedCount: view.counts.changedPython,
  };
  return { layout, body: render(Plot, { props }).body };
}

describe('the plot on the server', () => {
  it.each(['chain.json', 'fan-in.json'])('%s renders as pinned', (name) => {
    expect(plotOf(name).body).toMatchSnapshot();
  });

  it('draws one mark per placed module, keyed by path, and every ring label', () => {
    const { layout, body } = plotOf('fan-in.json');
    expect(body.match(/ data-path="/g)).toHaveLength(layout.marks.length);
    const text = body.replace(/<!--[\s\S]*?-->/g, '');
    for (const band of layout.rings) {
      expect(text).toContain(`${band.label} ${band.label === '1' ? 'hop' : 'hops'} ${band.count}`);
    }
    expect(text).toContain('Not analysed 0');
  });

  it('draws every name after every mark, so no mark is painted over a name (G7 round 11)', () => {
    const { body } = plotOf('fan-in.json');
    const lastMark = body.lastIndexOf(' data-path="');
    const firstName = body.indexOf(' data-name-of="');
    expect(firstName).toBeGreaterThan(lastMark);
  });

  it('prints hostile file names as text, never as markup', () => {
    const { body } = plotOf('hostile-paths.json');
    expect(body).not.toMatch(/<b>|<script|<img/i);
  });
});
