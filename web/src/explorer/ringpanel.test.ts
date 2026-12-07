// A pinned ring (E03): the plot says which ring is pinned, and the panel lists the ring's
// modules with the report's own path back to the change.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import RingPanel from './RingPanel.svelte';
import { ringPanel } from './states';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const result = parseReport(readFileSync(join(SAMPLES, 'prscope-3541022.json'), 'utf8'));
if (!result.ok) throw new Error('sample');
const view = buildView(result.report);
const layout = layoutPlot(view, { size: 720 });

describe('RingPanel', () => {
  it('lists each module with "imports" on ring 1 and "via … to …" further out', () => {
    const one = ringPanel(view, layout, 1);
    const two = ringPanel(view, layout, 2);
    if (!one || !two) throw new Error('rings');
    const { unmount } = render(RingPanel, { panel: one });
    expect(screen.getByRole('heading', { name: /Ring 1: one hop from the change/ })).toBeTruthy();
    const lines = () => [...document.querySelectorAll('.via')].map((p) => p.textContent ?? '');
    expect(lines()).toHaveLength(one.modules.length);
    for (const line of lines()) expect(line).toMatch(/^imports \S+$/);
    unmount();
    render(RingPanel, { panel: two });
    expect(lines()).toHaveLength(two.modules.length);
    for (const line of lines()) expect(line).toMatch(/^via \S+ to \S+$/);
  });
});

describe('the plot reports its pinned ring', () => {
  it('pins on Enter on a ring label and unpins on Escape', async () => {
    const onring = vi.fn();
    render(Plot, { layout, notAnalysed: 0, changedCount: 12, onring });
    const label = screen.getByRole('button', { name: /^Ring 2/ });
    label.focus();
    await userEvent.keyboard('{Enter}');
    expect(onring).toHaveBeenLastCalledWith(2);
    await userEvent.keyboard('{Escape}');
    expect(onring).toHaveBeenLastCalledWith(null);
  });
});
