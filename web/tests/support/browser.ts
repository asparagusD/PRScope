// What jsdom lacks and Svelte needs, for the tests only:
// - matchMedia, whose answers the tests set: setMedia(REDUCED, true) flips the query and fires
//   `change`, as a browser does;
// - Element.animate, which Svelte's in:/out: transitions call: a stand-in that finishes on the
//   next microtask. It does not animate; the real Web Animations engine is checked in a browser.
const state = new Map<string, boolean>();
const lists = new Map<string, Set<MediaQueryList>>();

export function installMatchMedia(): void {
  if (typeof window === 'undefined') return;
  // Replaces any built-in one, so setMedia() always has a say.
  window.matchMedia = (query: string): MediaQueryList => {
    const target = new EventTarget();
    // A getter, not a copied value: Object.assign would freeze `matches` at creation.
    Object.defineProperty(target, 'matches', { get: () => state.get(query) ?? false });
    const list = Object.assign(target, {
      media: query,
      onchange: null,
      addListener: (fn: (e: MediaQueryListEvent) => void) =>
        target.addEventListener('change', fn as EventListener),
      removeListener: (fn: (e: MediaQueryListEvent) => void) =>
        target.removeEventListener('change', fn as EventListener),
    }) as unknown as MediaQueryList;
    const set = lists.get(query) ?? new Set();
    set.add(list);
    lists.set(query, set);
    return list;
  };
}

export function setMedia(query: string, matches: boolean): void {
  state.set(query, matches);
  for (const list of lists.get(query) ?? []) list.dispatchEvent(new Event('change'));
}

export const REDUCED = '(prefers-reduced-motion: reduce)';

class InstantAnimation {
  onfinish: (() => void) | null = null;
  effect: unknown = {};
  currentTime = 0;
  readonly finished = Promise.resolve(this);
  #cancelled = false;
  constructor() {
    queueMicrotask(() => {
      if (!this.#cancelled) this.onfinish?.();
    });
  }
  cancel(): void {
    this.#cancelled = true;
  }
  pause(): void {}
  play(): void {}
  updatePlaybackRate(): void {}
}

export function installAnimate(): void {
  if (typeof Element === 'undefined' || 'animate' in Element.prototype) return;
  Object.defineProperty(Element.prototype, 'animate', {
    configurable: true,
    value: () => new InstantAnimation(),
  });
}
