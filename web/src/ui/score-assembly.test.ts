// The score assembling from its factors (C12.4a, storyboard 3 as ADR-0048 amends it) in jsdom:
// each factor's fill extends along the scale in order of contribution, its number fades in
// with it, a floor's hollow lift comes last; the number, the level and every printed value
// are final from the first frame; it waits for its cue, plays once, any input skips it, and
// reduced motion shows the final scale at once.
import { render } from '@testing-library/svelte';
import { flushSync } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Recorded, recordAnimations } from '../../tests/support/animations';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { loadMotionTokens } from '../../tests/support/motion-tokens';
import ScoreScale, { type ScaleBand, type ScaleSegment } from './ScoreScale.svelte';

let unload: () => void;
let restore: () => void;
beforeEach(() => {
  unload = loadMotionTokens();
  restore = recordAnimations();
});
afterEach(() => {
  unload();
  restore();
  setMedia(REDUCED, false);
});

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
// Largest first, as score.ts orders them; a floor lifts 30 to 40.
const SEGMENTS: ScaleSegment[] = [
  { key: 'direct', label: '15', name: 'Direct reach', points: 15, start: 0 },
  { key: 'breadth', label: '10', name: 'Change breadth', points: 10, start: 15 },
  { key: 'hub', label: '5', name: 'Hub', points: 5, start: 25 },
];
const BANDS: ScaleBand[] = [
  { label: 'Low', from: 0, to: 30, current: false },
  { label: 'Medium', from: 30, to: 60, current: true },
  { label: 'High', from: 60, to: 100, current: false },
];
const props = (extra: Record<string, unknown> = {}) => ({
  segments: SEGMENTS,
  lift: { from: 30, to: 40 },
  score: 40,
  bands: BANDS,
  label: 'Score 40 of 100, level Medium',
  ...extra,
});
const fills = () => Recorded.all.filter((a) => a.target.classList.contains('fill'));

describe('the score assembling', () => {
  it('waits for its cue with the fills held empty, then plays in order of contribution', async () => {
    const onassembled = vi.fn();
    const view = render(ScoreScale, props({ assemble: true, go: false, onassembled }));
    flushSync();
    expect(fills().length).toBe(4); // three factors and the floor
    expect(Recorded.all.some((a) => a.played)).toBe(false);
    await view.rerender(props({ assemble: true, go: true, onassembled }));
    flushSync();
    expect(Recorded.all.every((a) => a.played)).toBe(true);
    const order = fills()
      .sort((a, b) => a.start - b.start)
      .map((a) => a.target.closest('[data-key]')?.getAttribute('data-key') ?? 'floor');
    expect(order).toEqual(['direct', 'breadth', 'hub', 'floor']);
    const starts = fills().map((a) => a.start);
    expect(starts.slice(0, 3)).toEqual([0, 50, 100]);
    // The floor lifts after the last factor has extended; the whole stays under 700 ms.
    const floor = fills().find((a) => !a.target.closest('[data-key]'));
    expect(floor?.start).toBeGreaterThanOrEqual(
      Math.max(
        ...fills()
          .slice(0, 3)
          .map((a) => a.end),
      ),
    );
    expect(Math.max(...Recorded.all.map((a) => a.end))).toBeLessThan(700);
    // A factor's number arrives with its fill.
    for (const label of Recorded.all.filter((a) => a.target.matches('.segment .label'))) {
      const key = label.target.closest('[data-key]')?.getAttribute('data-key');
      expect(label.start).toBe(fills().find((f) => f.target.closest(`[data-key="${key}"]`))?.start);
    }
    for (const a of Recorded.all)
      for (const w of a.writes) expect(['opacity', 'transform']).toContain(w);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    expect(onassembled).toHaveBeenCalledTimes(1);
    expect(Recorded.live()).toHaveLength(0);
  });

  it('prints its final numbers from the first frame: nothing counts or steps', () => {
    const { container } = render(ScoreScale, props({ assemble: true, go: true }));
    flushSync();
    const labels = [...container.querySelectorAll('.segment .label')].map((l) => l.textContent);
    expect(labels).toEqual(['15', '10', '5']);
    expect(container.querySelector('.lift')?.textContent?.trim()).toBe('floor');
    expect(container.querySelector('.scale')?.getAttribute('aria-label')).toBe(
      'Score 40 of 100, level Medium',
    );
  });

  it('a key press or a pointer skips it to the final scale', async () => {
    for (const input of [
      () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab' })),
      () => window.dispatchEvent(new PointerEvent('pointerdown')),
    ]) {
      Recorded.all = [];
      const onassembled = vi.fn();
      const view = render(ScoreScale, props({ assemble: true, go: true, onassembled }));
      flushSync();
      input();
      await tick();
      expect(onassembled).toHaveBeenCalledTimes(1);
      expect(Recorded.live()).toHaveLength(0);
      view.unmount();
    }
  });

  it('with reduced motion nothing is hidden or moved', async () => {
    setMedia(REDUCED, true);
    const onassembled = vi.fn();
    render(ScoreScale, props({ assemble: true, go: false, onassembled }));
    flushSync();
    await tick();
    expect(Recorded.all).toHaveLength(0);
    expect(onassembled).toHaveBeenCalledTimes(1);
  });

  it('without `assemble` (the dialog, a later mount) it is the plain scale', () => {
    render(ScoreScale, props());
    flushSync();
    expect(Recorded.all).toHaveLength(0);
  });
});
