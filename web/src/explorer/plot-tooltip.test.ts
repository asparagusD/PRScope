// The plot's one tooltip (C10.3b) is content shown on hover and on keyboard focus, so WCAG 1.4.13
// asks that Escape dismisses it without moving focus, and that it never names a module other
// than the one the reader is on (issue #13).
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fireEvent, render } from '@testing-library/svelte';
import { tick } from 'svelte';
import { describe, expect, it, vi } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { parseReport } from './data/read';
import { buildView } from './data/view';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
function plot() {
  const result = parseReport(readFileSync(join(SAMPLES, 'chain.json'), 'utf8'));
  if (!result.ok) throw new Error(result.problem.kind);
  const layout = layoutPlot(buildView(result.report), { size: 720, includeTests: true });
  return render(Plot, { layout, notAnalysed: 0, changedCount: 1 });
}
const tipText = (container: Element) =>
  container.querySelector('[role="tooltip"]')?.textContent?.trim() ?? '';
const markStops = (container: Element) =>
  [...container.querySelectorAll<SVGGElement>('[data-stop^="m:"]')].filter(
    (stop) => !stop.dataset['stop']?.includes('auth'),
  );

describe('the plot tooltip', () => {
  it('Escape dismisses a keyboard-focus tooltip and leaves focus where it was', async () => {
    const { container } = plot();
    const stop = markStops(container)[0] as SVGGElement;
    const visible = vi.spyOn(Element.prototype, 'matches');
    visible.mockImplementation(function (this: Element, selector: string) {
      return selector === ':focus-visible' ? this === document.activeElement : true;
    });
    try {
      stop.focus();
      await fireEvent.focus(stop);
      await tick();
      expect(tipText(container)).toContain(stop.dataset['stop']?.slice(2));
      await fireEvent.keyDown(stop, { key: 'Escape' });
      await tick();
      expect(tipText(container)).toBe('');
      expect(document.activeElement).toBe(stop);
    } finally {
      visible.mockRestore();
    }
  });

  it('Escape dismisses a hover tooltip', async () => {
    vi.useFakeTimers();
    try {
      const { container } = plot();
      const stop = markStops(container)[0] as SVGGElement;
      await fireEvent.pointerEnter(stop);
      vi.advanceTimersByTime(1000);
      await tick();
      expect(tipText(container)).toContain(stop.dataset['stop']?.slice(2));
      await fireEvent.keyDown(window, { key: 'Escape' });
      await tick();
      expect(tipText(container)).toBe('');
    } finally {
      vi.useRealTimers();
    }
  });

  it('a key that moves focus takes the tooltip with it, away from a resting pointer', async () => {
    vi.useFakeTimers();
    const visible = vi.spyOn(Element.prototype, 'matches');
    visible.mockImplementation(function (this: Element, selector: string) {
      return selector === ':focus-visible' ? this === document.activeElement : true;
    });
    try {
      const { container } = plot();
      const [first] = markStops(container) as SVGGElement[];
      if (!first) throw new Error('no mark');
      await fireEvent.pointerEnter(first);
      vi.advanceTimersByTime(1000);
      first.focus();
      await fireEvent.focus(first);
      await tick();
      await fireEvent.keyDown(first, { key: 'ArrowRight' });
      await tick();
      const now = document.activeElement as SVGGElement;
      expect(now).not.toBe(first);
      await fireEvent.focus(now);
      await tick();
      const name = now.dataset['stop']?.slice(2) ?? '';
      expect(tipText(container)).toContain(name.startsWith('r:') ? '' : name);
      expect(tipText(container)).not.toContain(first.dataset['stop']?.slice(2));
    } finally {
      visible.mockRestore();
      vi.useRealTimers();
    }
  });
});
