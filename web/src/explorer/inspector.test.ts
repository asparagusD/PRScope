// The course line on the plot and the inspector beside it, in jsdom, on real samples.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { anchorsFor } from '$web/plot/anchors';
import { courseOf, crosses } from '$web/plot/course';
import { layoutPlot, textBox } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { buildView } from './data/view';
import { courseFor, inspect } from './inspect';
import Inspector from './Inspector.svelte';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};

describe('labels follow their marks (E02, E03)', () => {
  const self = buildView(read('prscope-3541022.json'));
  const selfLayout = layoutPlot(self, { size: 720 });
  const far = selfLayout.marks.find(
    (m) => m.path === 'src/prscope/reporting/graph.py',
  ) as (typeof selfLayout.marks)[number];
  const selfProps = (course: ReturnType<typeof courseFor>) => ({
    layout: selfLayout,
    notAnalysed: 0,
    changedCount: 12,
    course,
  });

  it("names only the path's modules: every label off the path is faded with its mark (E02)", async () => {
    const course = courseFor(self, selfLayout, `m:${far.path}`);
    const { container, rerender } = render(Plot, selfProps(course));
    const onPath = new Set(course.flatMap((l) => [l.from, l.to]));
    const labels = [...container.querySelectorAll<SVGTextElement>('g.mark-names text.mark-label')];
    expect(labels.length).toBeGreaterThan(0);
    for (const label of labels) {
      const path = label.getAttribute('data-name-of') ?? '';
      expect(label.classList.contains('faded'), path).toBe(!onPath.has(path));
    }
    await rerender(selfProps([]));
    expect(container.querySelectorAll('text.mark-label.faded')).toHaveLength(0);
  });

  it('fades the sector labels while a path is named, and brings them back (G7)', async () => {
    const course = courseFor(self, selfLayout, `m:${far.path}`);
    const { container, rerender } = render(Plot, selfProps(course));
    const labels = container.querySelectorAll('text.sector-label');
    expect(labels.length).toBeGreaterThan(0);
    expect(container.querySelector('svg.plot')?.hasAttribute('data-focus')).toBe(true);
    await rerender(selfProps([]));
    expect(container.querySelector('svg.plot')?.hasAttribute('data-focus')).toBe(false);
  });

  it('names only the pinned ring and the search matches (E03)', async () => {
    const user = userEvent.setup();
    const { container, rerender } = render(Plot, selfProps([]));
    const ring = container.querySelector<SVGGElement>('[data-stop="r:2"]');
    expect(ring).not.toBeNull();
    await user.click(ring as SVGGElement);
    const named = [...container.querySelectorAll('g.mark-names text.mark-label')];
    expect(named.length).toBeGreaterThan(0);
    // A pinned ring names its own modules afresh; another ring's names are faded or not drawn.
    for (const label of named) {
      const path = label.getAttribute('data-name-of') ?? '';
      const mark = selfLayout.marks.find((m) => m.path === path);
      expect(label.classList.contains('faded'), path).toBe(mark?.ring !== 2);
    }
    await user.click(ring as SVGGElement);
    await rerender({ ...selfProps([]), query: 'analysis' });
    expect(container.querySelectorAll('text.mark-label.faded').length).toBeGreaterThan(0);
    for (const label of container.querySelectorAll('g.mark-names text.mark-label')) {
      const path = label.getAttribute('data-name-of') ?? '';
      expect(label.classList.contains('faded'), path).toBe(
        !path.toLowerCase().includes('analysis'),
      );
    }
  });
});

describe('the course line on the plot', () => {
  const view = buildView(read('large-synthetic-150.json'));
  const layout = layoutPlot(view, { size: 720 });
  const deep = layout.marks.find((m) => m.hops === 4) as (typeof layout.marks)[number];
  const props = (course: ReturnType<typeof courseFor>) => ({
    layout,
    notAnalysed: 0,
    changedCount: 1,
    course,
  });

  it('draws one leg per placed step, in its edge basis, and dims the marks off the path', () => {
    const course = courseFor(view, layout, `m:${deep.path}`);
    const { container } = render(Plot, props(course));
    expect(container.querySelectorAll('line.leg')).toHaveLength(4);
    expect(container.querySelectorAll('.hop-badge')).toHaveLength(4);
    const dimmed = container.querySelectorAll('g.mark .node.dimmed').length;
    expect(dimmed).toBe(
      layout.marks.filter((m) => !course.some((l) => l.from === m.path || l.to === m.path)).length,
    );
  });

  it('draws every one of the 150 modules as its own node, as E11 does (ADR-0053)', () => {
    expect(layout.aggregates).toHaveLength(0);
    // At E11's own 560 too: the √ bands widen the ring that would not hold its modules (ADR-0055).
    expect(layoutPlot(view, { size: 560 }).aggregates.filter((a) => a.ring > 0)).toHaveLength(0);
  });

  it('restores every mark when the selection is cleared', async () => {
    const { container, rerender } = render(Plot, props(courseFor(view, layout, `m:${deep.path}`)));
    expect(container.querySelectorAll('.node.dimmed').length).toBeGreaterThan(0);
    await rerender(props([]));
    expect(container.querySelectorAll('.node.dimmed')).toHaveLength(0);
    expect(container.querySelectorAll('line.leg')).toHaveLength(0);
  });

  it('restores every aggregate when the selection is cleared (2,000 modules)', async () => {
    const big = buildView(read('large-synthetic-2000.json'));
    const bigLayout = layoutPlot(big, { size: 720 });
    const far = bigLayout.marks.find((m) => m.hops > 1) ?? bigLayout.marks[0];
    const bigProps = (course: ReturnType<typeof courseFor>) => ({
      layout: bigLayout,
      notAnalysed: 0,
      changedCount: 1,
      course,
    });
    const { container, rerender } = render(
      Plot,
      bigProps(courseFor(big, bigLayout, `m:${far?.path}`)),
    );
    expect(container.querySelectorAll('g.aggregate.dimmed').length).toBeGreaterThan(0);
    await rerender(bigProps([]));
    expect(container.querySelectorAll('g.aggregate.dimmed')).toHaveLength(0);
  });
});

describe('course labels read on real samples (G7)', () => {
  it.each([720, 358])(
    'no leg label lies on the change caption or under a leg, for every module (%i)',
    (size) => {
      const view = buildView(read('large-synthetic-150.json'));
      const layout = layoutPlot(view, { size });
      const box = anchorsFor(layout).caption?.box;
      const caption = box
        ? [{ left: box.x, top: box.y, right: box.x + box.width, bottom: box.y + box.height }]
        : [];
      for (const mark of layout.marks.filter((m) => m.ring > 0)) {
        const legs = courseOf(courseFor(view, layout, `m:${mark.path}`), caption);
        for (const leg of legs) {
          if (!leg.label) continue;
          const at = textBox(leg.label.x, leg.label.y, leg.label.text, leg.label.anchor);
          for (const c of caption) {
            const apart =
              at.right <= c.left || c.right <= at.left || at.bottom <= c.top || c.bottom <= at.top;
            expect(apart, `${mark.path}: ${leg.label.text} on the caption`).toBe(true);
          }
          for (const other of legs)
            expect(crosses(other, at), `${mark.path}: ${leg.label.text} under a leg`).toBe(false);
        }
      }
    },
    30_000,
  );
});

describe('Inspector', () => {
  it('lists each leg from the module back to the change, then the reason', () => {
    const view = buildView(read('chain.json'));
    render(Inspector, { inspection: inspect(view, 'm:src/main.py'), onclose: () => {} });
    const steps = screen.getAllByRole('listitem');
    expect(steps).toHaveLength(3); // two legs and the changed file
    expect(steps[0]?.textContent).toMatch(/src\/main\.py.*imports/);
    expect(
      screen.getByText('Every step is a confirmed import, so the path is confirmed.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('link')).toBeNull(); // a local run has no repository slug
  });

  it('reads its hops once: "2 hops from the change", never "2 hops hops"', () => {
    const view = buildView(read('chain.json'));
    const { container } = render(Inspector, {
      inspection: inspect(view, 'm:src/main.py'),
      onclose: () => {},
    });
    const line = container.querySelector('.hops') as HTMLElement;
    const heard = (node: Node): string =>
      node instanceof Element && node.getAttribute('aria-hidden') === 'true'
        ? ''
        : node.nodeType === Node.TEXT_NODE
          ? (node.textContent ?? '')
          : [...node.childNodes].map(heard).join('');
    expect(heard(line).replace(/\s+/g, ' ').trim()).toBe('2 hops from the change');
  });

  it('says when a confirmed path also exists further away', () => {
    const view = buildView(read('conditional-imports.json'));
    render(Inspector, { inspection: inspect(view, 'm:src/both_paths.py'), onclose: () => {} });
    expect(
      screen.getByText(
        /A confirmed path also exists at 2 hops: src\/both_paths\.py → src\/mid\.py → src\/target\.py\./,
      ),
    ).toBeInTheDocument();
  });

  it('shows the truncated-graph notice, and the GitHub link only with a slug', () => {
    const report = read('chain.json');
    const cut: Report = {
      ...report,
      graph: { ...report.graph, truncated: true },
      pull_request: { ...report.pull_request, repository: 'octo/repo', head: 'a'.repeat(40) },
    };
    render(Inspector, { inspection: inspect(buildView(cut), 'm:src/main.py'), onclose: () => {} });
    expect(screen.getByText(/graph was cut/)).toBeInTheDocument();
    const link = screen.getByRole('link', { name: /View in octo\/repo on GitHub/ });
    expect(link.getAttribute('href')).toBe(
      `https://github.com/octo/repo/blob/${'a'.repeat(40)}/src/main.py`,
    );
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
  });

  it('clears the selection from its close button, and shows the hint with nothing selected', async () => {
    const onclose = vi.fn();
    const view = buildView(read('chain.json'));
    const { rerender } = render(Inspector, { inspection: inspect(view, 'm:src/main.py'), onclose });
    await userEvent.setup().click(screen.getByRole('button', { name: 'Clear the selection' }));
    expect(onclose).toHaveBeenCalledOnce();
    await rerender({ inspection: null, onclose });
    expect(screen.getByText(/Select a module on the plot/)).toBeInTheDocument();
  });
});
