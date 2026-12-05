// The theme change (C12.4d, storyboard 6, MOTION_PLAN row 11): one page crossfade through a
// view transition when a pointer chose Day or Night, the browser has view transitions and motion
// is not reduced; otherwise the theme changes at once. The theme always changes.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { changeTheme } from './theme';

afterEach(() => {
  setMedia(REDUCED, false);
  Reflect.deleteProperty(document, 'startViewTransition');
  (document.activeElement as HTMLElement | null)?.blur();
});

function withViewTransitions() {
  const start = vi.fn((update: () => void) => update());
  Object.defineProperty(document, 'startViewTransition', { configurable: true, value: start });
  return start;
}

describe('changing the theme', () => {
  it('crossfades by a view transition after a pointer press', () => {
    const start = withViewTransitions();
    const apply = vi.fn();
    changeTheme(apply);
    expect(start).toHaveBeenCalledTimes(1);
    expect(apply).toHaveBeenCalledTimes(1);
  });

  it('changes at once from the keyboard (a focus-visible control)', () => {
    const start = withViewTransitions();
    const button = document.body.appendChild(document.createElement('button'));
    vi.spyOn(button, 'matches').mockImplementation((s) => s === ':focus-visible');
    button.focus();
    const apply = vi.fn();
    changeTheme(apply);
    expect(start).not.toHaveBeenCalled();
    expect(apply).toHaveBeenCalledTimes(1);
    button.remove();
  });

  it('changes at once under reduced motion, or without view transitions', () => {
    const apply = vi.fn();
    changeTheme(apply);
    expect(apply).toHaveBeenCalledTimes(1);
    const start = withViewTransitions();
    setMedia(REDUCED, true);
    changeTheme(apply);
    expect(start).not.toHaveBeenCalled();
    expect(apply).toHaveBeenCalledTimes(2);
  });
});
