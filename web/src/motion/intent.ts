// Who made a click (ADR-0048): only a pointer action animates. A click counts as the pointer's
// when a pointerdown landed inside the clicked element just before it. Enter and Space on a
// button, and a screen reader's synthetic click, have no such pointerdown, so they reach the
// same end state at once. A key press forgets any earlier pointerdown.
let pressed: EventTarget | null = null;
let watchers = 0;

const down = (event: Event) => (pressed = event.target);
const forget = () => (pressed = null);

/** Starts listening on the window, shared by every caller; returns the function that stops. */
export function watchIntent(): () => void {
  if (watchers++ === 0) {
    window.addEventListener('pointerdown', down, true);
    window.addEventListener('keydown', forget, true);
  }
  let stopped = false;
  return () => {
    if (stopped) return;
    stopped = true;
    if (--watchers > 0) return;
    window.removeEventListener('pointerdown', down, true);
    window.removeEventListener('keydown', forget, true);
    forget();
  };
}

/** True when this click came from the pointer that was pressed inside `element`. */
export function byPointer(element: EventTarget | null): boolean {
  const target = pressed;
  forget();
  return element instanceof Node && target instanceof Node && element.contains(target);
}
