// The theme change (C12.4d, storyboard 6, MOTION_PLAN row 11). One page crossfade by a view
// transition, timed by --duration-theme in base.css, when a pointer chose Day or Night; at once
// when a key or a screen reader's click did (motion/intent.ts, ADR-0048), under reduced motion,
// or where the browser has no view transitions. `apply` must change the page synchronously.
// The caller keeps watchIntent() running. It reads matchMedia itself rather than
// motion/reduced.ts: that module brings the Svelte runtime, and the site's pages without an
// island ship none (check-site budgets, C11.3).
import { byPointer } from './intent';

type WithViewTransition = Document & { startViewTransition?: (update: () => void) => unknown };

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function changeTheme(apply: () => void): void {
  const doc = document as WithViewTransition;
  // The clicked control holds focus; a pointer's click had its pointerdown inside it (C12.7:
  // :focus-visible guessed, and a screen reader's click could get the crossfade).
  const pointer = byPointer(document.activeElement);
  if (!pointer || reduced() || typeof doc.startViewTransition !== 'function') {
    apply();
    return;
  }
  doc.startViewTransition(apply);
}
