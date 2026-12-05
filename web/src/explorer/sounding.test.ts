// The sounding (C12.2, ADR-0048, MOTION_PLAN row 1) in jsdom on real samples: the plot is
// revealed ring by ring in hop order, the report's own order; each ring's count shows its real
// total from the first frame it appears in; any input skips to the end; skipping, interrupting
// and finishing leave the same DOM; reduced motion ends at once; it plays once per load.
// The real Web Animations engine is checked in Chrome by `dev.py shots` (frames).
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { flushSync } from 'svelte';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { loadMotionTokens } from '../../tests/support/motion-tokens';
import { layoutPlot, type Layout } from '$web/plot/layout';
import Plot from '$web/plot/Plot.svelte';
import { soundingOrder } from '$web/plot/sounding';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import Explorer from './Explorer.svelte';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
function viewOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return buildView(result.report);
}
const layoutOf = (name: string) => layoutPlot(viewOf(name), { size: 720, includeTests: true });

/** A Web Animation that moves nothing: it records its keyframes and finishes when told. */
class Recorded {
  static all: Recorded[] = [];
  currentTime: number | null = 0;
  cancelled = false;
  readonly finished: Promise<Recorded>;
  #done!: (a: Recorded) => void;
  #fail!: (e: Error) => void;
  constructor(
    readonly target: Element,
    readonly keyframes: Keyframe[],
  ) {
    this.finished = new Promise((ok, fail) => {
      this.#done = ok;
      this.#fail = fail;
    });
    this.finished.catch(() => {});
    Recorded.all.push(this);
  }
  pause() {}
  play() {}
  updatePlaybackRate() {}
  finish() {
    this.#done(this);
  }
  cancel() {
    this.cancelled = true;
    this.#fail(new Error('cancelled'));
  }
}

let unload: () => void;
beforeAll(() => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
beforeEach(() => {
  unload = loadMotionTokens();
  Recorded.all = [];
  vi.spyOn(Element.prototype, 'animate').mockImplementation(function (this: Element, frames) {
    return new Recorded(this, frames as Keyframe[]) as unknown as Animation;
  });
});
afterEach(() => {
  unload();
  setMedia(REDUCED, false);
  vi.mocked(Element.prototype.animate).mockRestore();
});

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
const groups = (root: ParentNode, ring: number) => [
  ...root.querySelectorAll(`[data-sound="${ring}"]`),
];
/** The plot's markup with its per-instance id taken out, so two renders compare equal. */
function markup(root: Element): string {
  const svg = root.querySelector('svg.plot');
  const id = svg?.getAttribute('aria-labelledby')?.replace(/-title$/, '');
  if (!svg || !id) throw new Error('no plot');
  return svg.outerHTML.replaceAll(id, 'ID');
}
const props = (layout: Layout, extra: Record<string, unknown> = {}) => ({
  layout,
  notAnalysed: 0,
  changedCount: 1,
  ...extra,
});

describe('the reveal order is the report’s rings', () => {
  it.each(['chain.json', 'fan-in.json', 'conditional-imports.json', 'prscope-c8.json'])(
    '%s: ring k holds exactly the modules k hops away, with their real count',
    (name) => {
      const view = viewOf(name);
      const layout = layoutOf(name);
      const { container } = render(Plot, props(layout));
      const order = soundingOrder(layout);
      expect(order).toEqual([0, ...view.rings.filter((r) => r.hops > 0).map((r) => r.hops)]);
      for (const ring of order) {
        const inRing = groups(container, ring);
        expect(inRing.length).toBeGreaterThan(0);
        const marks = inRing.flatMap((g) => [...g.querySelectorAll('g.mark')]);
        for (const m of marks) expect(m.getAttribute('data-ring')).toBe(String(ring));
        const counted =
          marks.length +
          inRing
            .flatMap((g) => [...g.querySelectorAll('g.aggregate')])
            .reduce((sum, a) => sum + Number(a.getAttribute('data-count')), 0);
        // From the report: affected modules at k hops, plus related tests drawn at k hops.
        const report = view.report;
        const expected =
          ring === 0
            ? (view.rings.find((r) => r.hops === 0)?.modules.length ?? 0)
            : new Set([
                ...report.affected.filter((a) => a.hops === ring).map((a) => a.path),
                ...report.tests.filter((t) => t.hops === ring).map((t) => t.path),
              ]).size;
        expect(counted).toBe(expected);
        if (ring > 0) {
          const label = inRing.flatMap((g) => [...g.querySelectorAll('.ring-label')]);
          expect(label.map((l) => l.textContent?.trim())).toEqual([
            `${ring} ${ring === 1 ? 'hop' : 'hops'} ${expected}`,
          ]);
        }
      }
    },
  );

  it('a quiet result is a ring too: nothing affected still shows "1 hop 0"', () => {
    const layout = layoutOf('prscope-tests-only.json');
    const { container } = render(Plot, props(layout));
    expect(soundingOrder(layout)).toEqual([0, 1]);
    expect(groups(container, 1).some((g) => g.textContent?.includes('1 hop 0'))).toBe(true);
  });
});

describe('the sounding sequence', () => {
  const sounding = (name = 'fan-in.json', extra: Record<string, unknown> = {}) => {
    const onsounded = vi.fn();
    const view = render(Plot, props(layoutOf(name), { sound: true, onsounded, ...extra }));
    flushSync();
    return { ...view, onsounded };
  };
  const finishAll = () => Recorded.all.forEach((a) => a.finish());
  const calm = (name = 'fan-in.json') => markup(render(Plot, props(layoutOf(name))).container);

  it('animates one target per ring layer, opacity only, and every count is final from the start', () => {
    const { container } = sounding('chain.json');
    expect(Recorded.all.length).toBeGreaterThan(0);
    const keys = new Set(Recorded.all.flatMap((a) => a.keyframes.flatMap((k) => Object.keys(k))));
    expect(keys).toEqual(new Set(['opacity']));
    for (const a of Recorded.all) expect(a.target.hasAttribute('data-sound')).toBe(true);
    // Counts never step: the text is the final text while the rings are still hidden.
    expect(
      [...container.querySelectorAll('.ring-label')].map((l) => l.textContent?.trim()),
    ).toEqual(['1 hop 3', '2 hops 1']);
  });

  it('finishing, skipping by a key and skipping by a pointer all end on the calm plot', async () => {
    const expected = calm();
    const finished = sounding();
    finishAll();
    await tick();
    expect(finished.onsounded).toHaveBeenCalledTimes(1);
    expect(Recorded.all.every((a) => a.cancelled)).toBe(true); // no fill left behind
    expect(markup(finished.container)).toBe(expected);
    finished.unmount();

    for (const input of [
      () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })),
      () => window.dispatchEvent(new PointerEvent('pointerdown')),
    ]) {
      Recorded.all = [];
      const skipped = sounding();
      input();
      await tick();
      expect(skipped.onsounded).toHaveBeenCalledTimes(1);
      expect(Recorded.all.every((a) => a.cancelled)).toBe(true);
      expect(markup(skipped.container)).toBe(expected);
      skipped.unmount();
    }
  });

  it('a click on a module mid-sequence skips it and selects the module', async () => {
    const user = userEvent.setup();
    const onselect = vi.fn();
    const { container, onsounded } = sounding('fan-in.json', { onselect });
    const users = container.querySelector('[data-path="src/users.py"]');
    if (!users) throw new Error('no src/users.py mark');
    await user.click(users);
    expect(onsounded).toHaveBeenCalledTimes(1);
    expect(onselect).toHaveBeenLastCalledWith('m:src/users.py');
    expect(Recorded.all.every((a) => a.cancelled)).toBe(true);
  });

  it('with reduced motion it ends at once on the calm plot', async () => {
    setMedia(REDUCED, true);
    const expected = calm();
    const { container, onsounded } = sounding();
    await tick();
    expect(onsounded).toHaveBeenCalledTimes(1);
    expect(markup(container)).toBe(expected);
  });

  it('runs only on mount: a new layout (a filter) does not replay it', async () => {
    const { rerender, onsounded } = sounding();
    finishAll();
    await tick();
    const before = Recorded.all.length;
    await rerender(props(layoutOf('chain.json'), { sound: true, onsounded }));
    expect(Recorded.all.length).toBe(before);
    expect(onsounded).toHaveBeenCalledTimes(1);
  });
});

describe('the explorer plays it once per load', () => {
  it('not again after a switch to the List and back', async () => {
    setMedia('(min-width: 1440px)', true);
    const user = userEvent.setup();
    render(Explorer, { view: viewOf('fan-in.json'), fragment: false });
    flushSync();
    const first = Recorded.all.length;
    expect(first).toBeGreaterThan(0);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    await user.click(screen.getByRole('button', { name: 'List' }));
    await user.click(screen.getByRole('button', { name: 'Plot' }));
    flushSync();
    expect(Recorded.all.filter((a) => a.target.hasAttribute('data-sound'))).toHaveLength(first);
  });
});
