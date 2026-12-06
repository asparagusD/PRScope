// Ring focus (C12.4c, storyboard 4, MOTION_PLAN row 5): each ring band is its own annulus, so a
// focused band can come forward while the others recede by opacity alone. A pointer on a ring
// label lets the change cross-fade (ring-focus in, ring-release out); a key focuses at once.
// Counts never change with it.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fireEvent, render } from '@testing-library/svelte';
import { tick } from 'svelte';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { anchorsFor } from '$web/plot/anchors';
import { layoutPlot } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
function layoutOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return layoutPlot(buildView(result.report), { size: 720, includeTests: true });
}
const PLOT = resolve(dirname(fileURLToPath(import.meta.url)), '../plot/Plot.svelte');

describe('ring bands as annuli', () => {
  it.each(['chain.json', 'large-synthetic-150.json', 'large-synthetic-2000.json'])(
    '%s: the bands tile the rings exactly, no gap and no overlap',
    (name) => {
      const layout = layoutOf(name);
      const { bands } = anchorsFor(layout);
      expect(bands.map((b) => b.ring)).toEqual(layout.rings.map((r) => r.ring));
      for (const [i, band] of bands.entries()) {
        const ring = layout.rings[i];
        expect(band.r - band.width / 2).toBeCloseTo(ring?.inner ?? NaN, 9);
        expect(band.r + band.width / 2).toBeCloseTo(ring?.outer ?? NaN, 9);
      }
    },
  );

  it('the plot draws each band as a stroked ring at its anchor', () => {
    const layout = layoutOf('chain.json');
    const { container } = render(Plot, { layout, notAnalysed: 0, changedCount: 1 });
    const drawn = [...container.querySelectorAll('circle.band')];
    expect(drawn).toHaveLength(layout.rings.length);
    for (const band of anchorsFor(layout).bands) {
      const circle = container.querySelector(`circle.band[data-sound="${band.ring}"]`);
      expect(circle?.getAttribute('r')).toBe(String(band.r));
      expect(circle?.getAttribute('stroke-width')).toBe(String(band.width));
    }
  });
});

describe('focusing a ring', () => {
  const plot = () =>
    render(Plot, { layout: layoutOf('chain.json'), notAnalysed: 0, changedCount: 1 });

  it('a pointer on a ring label lets the bands cross-fade; the counts stay as they are', async () => {
    const user = userEvent.setup();
    const { container } = plot();
    const svg = container.querySelector('svg.plot');
    const labels = () => [...container.querySelectorAll('.ring-label')].map((l) => l.textContent);
    const before = labels();
    const ring = container.querySelector('[data-stop="r:1"]');
    if (!ring) throw new Error('no ring 1 label');
    // A pointer's click, dispatched by hand: user-event waits a task after it, by which time
    // jsdom's 0 ms ring-focus has already ended the motion.
    fireEvent.pointerDown(ring);
    fireEvent.click(ring);
    await tick();
    expect(svg?.getAttribute('data-emphasis')).toBe('1');
    expect(svg?.hasAttribute('data-ring-motion')).toBe(true);
    expect(labels()).toEqual(before);
    await user.click(ring);
    expect(svg?.hasAttribute('data-emphasis')).toBe(false);
  });

  it('a key focuses a ring at once: no cross-fade', async () => {
    const user = userEvent.setup();
    const { container } = plot();
    const svg = container.querySelector('svg.plot');
    const first = container.querySelector('[tabindex="0"]');
    if (!(first instanceof SVGElement)) throw new Error('no tab stop');
    first.focus();
    await user.keyboard('{ArrowUp}{Enter}');
    expect(svg?.getAttribute('data-emphasis')).toBe('1');
    expect(svg?.hasAttribute('data-ring-motion')).toBe(false);
  });

  it('ring motion ends with its cross-fade, so later changes are instant (C12.7)', async () => {
    const user = userEvent.setup();
    const { container } = plot();
    const svg = container.querySelector('svg.plot');
    const ring = container.querySelector('[data-stop="r:1"]');
    if (!ring) throw new Error('no ring 1 label');
    await user.click(ring);
    // jsdom has no tokens, so ring-focus reads as 0 ms: the flag clears on the next task.
    await new Promise((r) => setTimeout(r, 20));
    expect(svg?.getAttribute('data-emphasis')).toBe('1');
    expect(svg?.hasAttribute('data-ring-motion')).toBe(false);
  });

  it('Escape after a pointer pin releases the ring at once (C12.7)', async () => {
    const user = userEvent.setup();
    const { container } = plot();
    const svg = container.querySelector('svg.plot');
    const ring = container.querySelector('[data-stop="r:1"]');
    if (!(ring instanceof SVGElement)) throw new Error('no ring 1 label');
    await user.click(ring);
    ring.focus();
    await user.keyboard('{Escape}');
    expect(svg?.hasAttribute('data-emphasis')).toBe(false);
    expect(svg?.hasAttribute('data-ring-motion')).toBe(false);
  });

  it('the bands recede by opacity, and only with ring motion do they cross-fade', () => {
    const style = readFileSync(PLOT, 'utf8');
    expect(style).toMatch(/\[data-emphasis\] \.band:not\(\.on\) \{\s*opacity: 0;/);
    expect(style).toMatch(
      /\.plot\[data-ring-motion\] \.band \{\s*transition: opacity var\(--duration-ring-release\)/,
    );
    expect(style).toMatch(/transition-duration: var\(--duration-ring-focus\)/);
    // The aggregate bars dim with the marks.
    expect(style).toMatch(
      /\.plot\[data-ring-motion\] :global\(\.core\),\s*\.plot\[data-ring-motion\] \.bar \{/,
    );
  });
});
