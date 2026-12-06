// The theme change (C12.4d, storyboard 6, MOTION_PLAN row 11): one page crossfade through a
// view transition when a pointer chose Day or Night, the browser has view transitions and motion
// is not reduced; otherwise the theme changes at once. The theme always changes.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { REDUCED, setMedia } from '../../tests/support/browser';
import { watchIntent } from './intent';
import { changeTheme } from './theme';

let unwatch = () => {};
afterEach(() => {
  unwatch();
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
  /** A button pressed by a pointer (pointerdown inside it) or chosen without one. */
  function press(byPointer: boolean) {
    unwatch = watchIntent();
    const button = document.body.appendChild(document.createElement('button'));
    button.focus();
    if (byPointer) button.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    return button;
  }

  it('crossfades by a view transition after a pointer press', () => {
    const start = withViewTransitions();
    const apply = vi.fn();
    const button = press(true);
    changeTheme(apply);
    expect(start).toHaveBeenCalledTimes(1);
    expect(apply).toHaveBeenCalledTimes(1);
    button.remove();
  });

  it('changes at once from the keyboard or a click with no pointer (C12.7)', () => {
    const start = withViewTransitions();
    const apply = vi.fn();
    // Enter or Space: the key press forgets any earlier pointer.
    let button = press(true);
    button.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    changeTheme(apply);
    button.remove();
    // A screen reader's click: no pointerdown in the control, whatever was pressed before.
    document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    button = press(false);
    changeTheme(apply);
    expect(start).not.toHaveBeenCalled();
    expect(apply).toHaveBeenCalledTimes(2);
    button.remove();
  });

  it('changes at once under reduced motion, or without view transitions', () => {
    const apply = vi.fn();
    press(true);
    changeTheme(apply);
    expect(apply).toHaveBeenCalledTimes(1);
    const start = withViewTransitions();
    setMedia(REDUCED, true);
    document.activeElement?.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    changeTheme(apply);
    expect(start).not.toHaveBeenCalled();
    expect(apply).toHaveBeenCalledTimes(2);
  });
});
