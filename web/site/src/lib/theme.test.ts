/// <reference types="@testing-library/jest-dom/vitest" />
// astro check type-checks site tests without the workspace tsconfig, so the matchers are
// declared here.
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test } from 'vitest';
import ThemeSwitch from '../components/ThemeSwitch.svelte';
import { href } from './paths';
import { chooseTheme, currentTheme, parseTheme, THEME_BOOT, THEME_KEY } from './theme';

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

describe('ThemeSwitch', () => {
  test('pressing Night by keyboard applies and remembers it', async () => {
    const user = userEvent.setup();
    render(ThemeSwitch);
    const night = screen.getByRole('button', { name: 'Night' });
    expect(screen.getByRole('group', { name: 'Theme' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Day' })).toHaveAttribute('aria-pressed', 'true');
    await user.tab();
    await user.tab();
    expect(night).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(night).toHaveAttribute('aria-pressed', 'true');
    expect(root.dataset['theme']).toBe('night');
    expect(localStorage.getItem(THEME_KEY)).toBe('night');
  });

  test('starts from the theme the head script applied', () => {
    root.dataset['theme'] = 'night';
    render(ThemeSwitch);
    expect(screen.getByRole('button', { name: 'Night' })).toHaveAttribute('aria-pressed', 'true');
  });
});

describe('site paths', () => {
  test('every path is under the base, with one slash between', () => {
    expect(href('')).toMatch(/\/$/);
    expect(href('/docs/')).toBe(href('docs/'));
    expect(href('docs/')).not.toContain('//');
  });
});
