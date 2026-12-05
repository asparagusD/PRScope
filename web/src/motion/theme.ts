// The theme change (C12.4d, storyboard 6, MOTION_PLAN row 11). One page crossfade by a view
// transition, timed by --duration-theme in base.css, when a pointer chose Day or Night; at once
// when a key did (the control is :focus-visible, ADR-0048), under reduced motion, or where the
// browser has no view transitions. `apply` must change the page synchronously.
// It reads matchMedia itself rather than motion/reduced.ts: that module brings the Svelte runtime,
// and the site's pages without an island ship none (check-site budgets, C11.3).

type WithViewTransition = Document & { startViewTransition?: (update: () => void) => unknown };

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function changeTheme(apply: () => void): void {
  const doc = document as WithViewTransition;
  const active = document.activeElement;
  const byKey =
    active instanceof Element && active !== document.body && active.matches(':focus-visible');
  if (byKey || reduced() || typeof doc.startViewTransition !== 'function') {
    apply();
    return;
  }
  doc.startViewTransition(apply);
}
