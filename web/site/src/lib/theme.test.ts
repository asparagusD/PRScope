/// <reference types="@testing-library/jest-dom/vitest" />
// astro check type-checks site tests without the workspace tsconfig, so the matchers are
// declared here.
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import SegmentedControl from '$web/ui/SegmentedControl.svelte';
import { href } from './paths';
import {
  chooseTheme,
  currentTheme,
  parseTheme,
  THEME_BOOT,
  THEME_KEY,
  wireThemeSwitch,
} from './theme';

const root = document.documentElement;

function reset() {
  delete root.dataset['theme'];
  delete root.dataset['js'];
  localStorage.clear();
}

beforeEach(reset);
afterEach(reset);

describe('theme choice', () => {
  test('only day and night are themes; anything else is no choice', () => {
    expect(parseTheme('day')).toBe('day');
    expect(parseTheme('night')).toBe('night');
    for (const value of ['Night', '', 'dark', null, undefined])
      expect(parseTheme(value)).toBeNull();
  });

  test('the theme in effect is the root attribute, else the system preference', () => {
    expect(currentTheme(root, false)).toBe('day');
    expect(currentTheme(root, true)).toBe('night');
    root.dataset['theme'] = 'day';
    expect(currentTheme(root, true)).toBe('day');
  });

  test('a choice applies even when storage refuses it', () => {
    const refusing = {
      setItem: () => {
        throw new Error('refused');
      },
    } as unknown as Storage;
    chooseTheme(root, 'night', refusing);
    expect(root.dataset['theme']).toBe('night');
  });

  test('the head script applies a stored choice and marks JavaScript as on', () => {
    localStorage.setItem(THEME_KEY, 'night');
    new Function(THEME_BOOT)();
    expect(root.dataset['theme']).toBe('night');
    expect(root.dataset['js']).toBe('');
  });

  test('the head script ignores a stored value that is not a theme', () => {
    localStorage.setItem(THEME_KEY, '"><script>');
    new Function(THEME_BOOT)();
    expect(root.dataset['theme']).toBeUndefined();
  });
});

describe('the theme switch', () => {
  /** The switch as ThemeSwitch.astro builds it: the control rendered once, then wired. */
  function mountSwitch(prefersDark = false) {
    const listeners: ((e: MediaQueryListEvent) => void)[] = [];
    const system = {
      matches: prefersDark,
      addEventListener: (_: string, f: (e: MediaQueryListEvent) => void) => listeners.push(f),
      removeEventListener: () => {},
    } as unknown as MediaQueryList;
    const { container } = render(SegmentedControl, {
      label: 'Theme',
      options: [
        { value: 'day', label: 'Day' },
        { value: 'night', label: 'Night' },
      ],
      value: 'day',
    });
    // Build-time markup has no Svelte handlers: wire a static copy of it.
    const group = document.createElement('div');
    group.innerHTML = container.innerHTML;
    container.replaceChildren(group);
    const unwire = wireThemeSwitch(group, root, system, localStorage);
    return { listeners, unwire };
  }

  test('pressing Night by keyboard applies and remembers it', async () => {
    const user = userEvent.setup();
    mountSwitch();
    const night = screen.getByRole('button', { name: 'Night' });
    expect(screen.getByRole('group', { name: 'Theme' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Day' })).toHaveAttribute('aria-pressed', 'true');
    await user.tab();
    await user.tab();
    expect(night).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(night).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Day' })).toHaveAttribute('aria-pressed', 'false');
    expect(root.dataset['theme']).toBe('night');
    expect(localStorage.getItem(THEME_KEY)).toBe('night');
  });

  test('a pointer on Night crossfades, the switch watching who pressed it (C12.7)', async () => {
    const start = vi.fn((update: () => void) => update());
    Object.defineProperty(document, 'startViewTransition', { configurable: true, value: start });
    const user = userEvent.setup();
    const { unwire } = mountSwitch();
    await user.click(screen.getByRole('button', { name: 'Night' }));
    expect(start).toHaveBeenCalledTimes(1);
    expect(root.dataset['theme']).toBe('night');
    unwire();
    Reflect.deleteProperty(document, 'startViewTransition');
  });

  test('starts from the theme the head script applied', () => {
    root.dataset['theme'] = 'night';
    mountSwitch();
    expect(screen.getByRole('button', { name: 'Night' })).toHaveAttribute('aria-pressed', 'true');
  });

  test('is marked wired once its pressed segment is true, and refuses unknown buttons', () => {
    mountSwitch();
    expect(screen.getByRole('group', { name: 'Theme' }).parentElement).toHaveAttribute(
      'data-wired',
    );
    const group = document.createElement('div');
    group.innerHTML = '<button>Day</button><button>Dusk</button>';
    const system = { matches: false, addEventListener() {} } as unknown as MediaQueryList;
    expect(() => wireThemeSwitch(group, root, system, null)).toThrow(/Day and a Night/);
  });

  test('follows the system preference while nothing is chosen, and can be removed', () => {
    const { listeners, unwire } = mountSwitch(true);
    expect(screen.getByRole('button', { name: 'Night' })).toHaveAttribute('aria-pressed', 'true');
    for (const f of listeners) f({ matches: false } as MediaQueryListEvent);
    expect(screen.getByRole('button', { name: 'Day' })).toHaveAttribute('aria-pressed', 'true');
    unwire();
    screen.getByRole('button', { name: 'Night' }).click();
    expect(root.dataset['theme']).toBeUndefined();
  });
});

describe('site paths', () => {
  test('every path is under the base, with one slash between', () => {
    expect(href('')).toMatch(/\/$/);
    expect(href('/docs/')).toBe(href('docs/'));
    expect(href('docs/')).not.toContain('//');
  });
});
