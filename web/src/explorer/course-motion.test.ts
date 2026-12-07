// The course line drawing itself (C12.3, storyboard 2 as ADR-0048 amends it) in jsdom on real
// samples: legs draw from the change outward in path order, each through a solid mask so a
// dashed leg stays dashed; the inspector's rows arrive with their legs; a second selection
// takes over and a pointer deselect plays back at double speed, leaving nothing behind; the
// keyboard never animates; reduced motion ends at once; the hint shows once per load.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { Recorded, recordAnimations } from '../../tests/support/animations';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { loadMotionTokens } from '../../tests/support/motion-tokens';
import { lineStroke } from '$web/ui/marks/geometry';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import Explorer from './Explorer.svelte';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
function viewOf(name: string) {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return buildView(result.report);
}

let unload: () => void;
let restore: () => void;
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
  setMedia('(min-width: 1440px)', true);
  unload = loadMotionTokens();
  restore = recordAnimations();
});
afterEach(() => {
  unload();
  restore();
  setMedia(REDUCED, false);
  setMedia('(max-width: 1023px)', false);
  history.replaceState(null, '', location.pathname);
});

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
const HINT = 'Each leg is one import.';

/** The explorer with its sounding already played, and nothing recorded yet. */
async function explorer(name: string) {
  const user = userEvent.setup();
  const view = render(Explorer, { view: viewOf(name), fragment: false });
  Recorded.all.forEach((a) => a.finish());
  await tick();
  Recorded.all = [];
  const mark = (path: string) => {
    const el = view.container.querySelector(`svg.plot [data-path="${path}"]`);
    if (!(el instanceof SVGGElement)) throw new Error(`no mark ${path}`);
    return el;
  };
  const reveals = () => [...view.container.querySelectorAll('[data-leg-reveal]')];
  const drawing = () =>
    Recorded.live()
      .filter((a) => a.target.hasAttribute('data-leg-reveal'))
      .sort((a, b) => a.start - b.start);
  return { ...view, user, mark, reveals, drawing };
}

describe('drawing a course line on a pointer selection', () => {
  it('draws the legs from the change outward, in path order, rows in step', async () => {
    const { user, mark, reveals, drawing, container } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    const legs = reveals();
    // From the report: main.py's why-path, read from the change outward, one leg per importer.
    const why = viewOf('chain.json').report.affected.find((a) => a.path === 'src/main.py')?.why;
    expect(legs.map((l) => l.getAttribute('data-leg-reveal'))).toEqual(why?.slice(0, -1).reverse());
    // The first leg starts at the change: its reveal line runs from the changed file's mark.
    const auth = mark('src/auth.py').querySelector('circle.hit');
    expect(legs[0]?.getAttribute('x1')).toBe(auth?.getAttribute('cx'));
    const drawn = drawing();
    expect(drawn.map((a) => a.target)).toEqual(legs);
    expect(drawn[1]?.start).toBeGreaterThan(drawn[0]?.start ?? Infinity);
    for (const a of drawn) expect(a.writes).toEqual(['strokeDashoffset']);
    // Each inspector row starts with its own leg.
    const rows = Recorded.live().filter((a) => a.target.hasAttribute('data-leg-row'));
    for (const row of rows) {
      const leg = drawn.find(
        (a) => a.target.getAttribute('data-leg-reveal') === row.target.getAttribute('data-leg-row'),
      );
      expect(row.start).toBe(leg?.start);
    }
    expect(rows).toHaveLength(2);
    // Nothing moves but opacity, transform and the dash offset.
    const writes = new Set(Recorded.live().flatMap((a) => a.writes));
    for (const w of writes)
      expect(['offset', 'opacity', 'transform', 'strokeDashoffset']).toContain(w);
    expect(container.querySelector('svg.plot')?.hasAttribute('data-course-motion')).toBe(true);
  });

  it('inspector rows rise 4 px as they fade in; plot badges only fade (C12.7 review)', async () => {
    const { user, mark } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    const rows = Recorded.live().filter((a) => a.target.hasAttribute('data-leg-row'));
    expect(rows).toHaveLength(2);
    for (const row of rows) {
      expect(row.keyframes[0]?.['opacity']).toBe(0);
      expect(row.keyframes[0]?.['transform']).toBe('translate(0px, 4px) scale(1)');
      expect(row.keyframes[1]?.['transform']).toBe('translate(0px, 0px) scale(1)');
    }
    const badges = Recorded.live().filter((a) => a.target.hasAttribute('data-leg-detail'));
    expect(badges.length).toBeGreaterThan(0);
    for (const badge of badges) expect(badge.writes).toEqual(['opacity']);
  });

  it('a dashed leg draws as dashes: only its solid mask moves, its pattern never changes', async () => {
    const { user, mark, container } = await explorer('conditional-imports.json');
    await user.click(mark('src/users/user_000.py'));
    await tick();
    const leg = container.querySelector('svg.plot line.leg.conditional');
    expect(leg?.getAttribute('stroke-dasharray')).toBe(lineStroke('conditional', 'edge').dasharray);
    expect(leg?.getAttribute('mask')).toMatch(/^url\(#.+\)$/);
    expect(Recorded.live().some((a) => a.target === leg)).toBe(false);
    const reveal = container.querySelector('[data-leg-reveal="src/users/user_000.py"]');
    expect(reveal?.closest('mask')).not.toBeNull();
    expect(reveal?.hasAttribute('stroke-dasharray')).toBe(false);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    expect(leg?.getAttribute('stroke-dasharray')).toBe(lineStroke('conditional', 'edge').dasharray);
    expect(Recorded.live()).toHaveLength(0); // finished draws are cancelled: no fill left behind
  });

  it('course motion ends with the draw and the retract, so later changes are instant (C12.7)', async () => {
    const { user, mark, container } = await explorer('chain.json');
    const svg = () => container.querySelector('svg.plot');
    await user.click(mark('src/main.py'));
    await tick();
    expect(svg()?.hasAttribute('data-course-motion')).toBe(true);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    await tick();
    expect(svg()?.hasAttribute('data-course-motion')).toBe(false);
    await user.click(mark('src/main.py'));
    await tick();
    expect(svg()?.hasAttribute('data-course-motion')).toBe(true);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    await tick();
    expect(svg()?.hasAttribute('data-course-motion')).toBe(false);
  });

  it('a finished or replaced sequence leaves no dash of its own on a leg mask (C12.7)', async () => {
    const { user, mark, container } = await explorer('chain.json');
    const dashed = () =>
      [...container.querySelectorAll<SVGElement>('[data-leg-reveal]')].filter(
        (el) => el.style.strokeDasharray !== '',
      );
    await user.click(mark('src/main.py'));
    await tick();
    expect(dashed().length).toBeGreaterThan(0);
    // A second selection mid-draw: the old sequence is destroyed after the new one dashed the
    // shared legs, and must not take the new one's dash away.
    await user.click(mark('src/users.py'));
    await tick();
    const live = new Set(Recorded.live().map((a) => a.target));
    for (const el of dashed()) expect(live.has(el)).toBe(true);
    expect(dashed().length).toBeGreaterThan(0);
    Recorded.all.forEach((a) => a.finish());
    await tick();
    await tick();
    expect(dashed()).toHaveLength(0);
  });

  it('a second selection mid-draw takes over and leaves no stale leg or animation', async () => {
    const { user, mark, reveals } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    const first = Recorded.live();
    await user.click(mark('src/users.py'));
    await tick();
    expect(first.every((a) => a.cancelled)).toBe(true);
    expect(reveals().map((l) => l.getAttribute('data-leg-reveal'))).toEqual(['src/users.py']);
    for (const a of Recorded.live()) expect(a.target.isConnected).toBe(true);
  });

  it('a pointer deselect plays the line back at double speed, then removes it', async () => {
    const { user, mark, reveals } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    // Mid-draw: a recorded animation keeps no clock, so put it where a browser would be.
    for (const anim of Recorded.live()) anim.currentTime = 100;
    await user.click(screen.getByRole('button', { name: 'Clear the selection' }));
    await tick();
    const back = Recorded.live().filter((a) => a.target.hasAttribute('data-leg-reveal'));
    expect(back).toHaveLength(2);
    for (const a of back) expect(a.rate).toBe(-2);
    expect(reveals()).toHaveLength(2); // still drawn while it retracts
    Recorded.all.forEach((a) => a.finish());
    await tick();
    expect(reveals()).toHaveLength(0);
    expect(Recorded.live()).toHaveLength(0);
  });
});

describe('what never animates', () => {
  it('arrow-key focus draws nothing; Enter selects with the line at once', async () => {
    const { user, mark, reveals } = await explorer('chain.json');
    mark('src/auth.py').focus();
    await user.keyboard('{ArrowUp}{ArrowRight}{ArrowRight}');
    await tick();
    expect(Recorded.all).toHaveLength(0);
    expect(reveals()).toHaveLength(0);
    await user.keyboard('{Enter}');
    await tick();
    expect(reveals().length).toBeGreaterThan(0);
    expect(Recorded.live()).toHaveLength(0);
    await user.keyboard('{Escape}');
    await tick();
    expect(reveals()).toHaveLength(0);
    expect(Recorded.live()).toHaveLength(0);
  });

  it('a click with no pointerdown (a screen reader) selects with the line at once', async () => {
    const { mark, reveals } = await explorer('chain.json');
    mark('src/main.py').dispatchEvent(new MouseEvent('click', { bubbles: true }));
    await tick();
    expect(reveals()).toHaveLength(2);
    expect(Recorded.all).toHaveLength(0);
  });

  it('with reduced motion a pointer selection shows the line at once', async () => {
    setMedia(REDUCED, true);
    const { user, mark, reveals } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    expect(reveals()).toHaveLength(2);
    expect(Recorded.live()).toHaveLength(0);
  });
});

describe('the inspector drawer below 1024', () => {
  // Svelte starts a transition with a zero-length animation holding its first frame (the real
  // one follows when that finishes, which a recorded animation never does): look for the frame.
  const drawerMotion = () =>
    Recorded.all.filter(
      (a) =>
        a.target.classList.contains('drawer') &&
        a.keyframes.some((k) => String(k['transform']).includes('translateX(100%)')),
    );

  it('slides in from its edge after a pointer selection', async () => {
    setMedia('(min-width: 1440px)', false);
    setMedia('(max-width: 1023px)', true);
    const { user, mark, container } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    expect(container.querySelector('.drawer')).not.toBeNull();
    expect(drawerMotion().length).toBeGreaterThan(0);
  });

  it('appears at once after a keyboard selection', async () => {
    setMedia('(min-width: 1440px)', false);
    setMedia('(max-width: 1023px)', true);
    const { user, mark, container } = await explorer('chain.json');
    mark('src/main.py').focus();
    await user.keyboard('{Enter}');
    await tick();
    expect(container.querySelector('.drawer')).not.toBeNull();
    expect(drawerMotion()).toHaveLength(0);
  });
});

describe('the hint', () => {
  it('shows with the first course line of the load, and never again', async () => {
    const { user, mark } = await explorer('chain.json');
    await user.click(mark('src/main.py'));
    await tick();
    expect(screen.getByText(HINT)).toBeTruthy();
    await user.click(mark('src/users.py'));
    await tick();
    expect(screen.queryByText(HINT)).toBeNull();
    await user.click(mark('src/main.py'));
    await tick();
    expect(screen.queryByText(HINT)).toBeNull();
  });
});
