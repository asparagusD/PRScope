// The site's theme choice: Day or Night, kept in this browser only (localStorage), never sent
// anywhere. With no choice stored, the system preference applies through tokens.css.
// THEME_BOOT is the head script that applies a stored choice before first paint; the
// theme switch (wireThemeSwitch) reads and writes the same key.

import { watchIntent } from '$web/motion/intent';
import { changeTheme } from '$web/motion/theme';

export type Theme = 'day' | 'night';

export const THEME_KEY = 'prscope-theme';

/** A stored value, if it is one of the two themes; anything else counts as no choice. */
export function parseTheme(value: string | null | undefined): Theme | null {
  return value === 'day' || value === 'night' ? value : null;
}

/** The theme in effect: the root's data-theme, else the system preference. */
export function currentTheme(root: HTMLElement, prefersDark: boolean): Theme {
  return parseTheme(root.dataset['theme']) ?? (prefersDark ? 'night' : 'day');
}

/** Applies a choice to the page and remembers it; storage may be refused (private windows),
 *  and the page still switches. */
export function chooseTheme(root: HTMLElement, theme: Theme, storage: Storage | null): void {
  root.dataset['theme'] = theme;
  try {
    storage?.setItem(THEME_KEY, theme);
  } catch {
    // Storage refused: the choice lasts for this page only.
  }
}

/** Runs in <head> before the body is parsed, so a stored Night never flashes Day. It also
 *  marks the root with data-js, which shows the theme switch (hidden without JavaScript). Kept
 *  tiny and dependency-free: it is inlined into every page. */
export const THEME_BOOT = `(function(){var r=document.documentElement;r.dataset.js='';try{var t=localStorage.getItem(${JSON.stringify(THEME_KEY)});if(t==='day'||t==='night')r.dataset.theme=t;}catch(e){}})();`;

/** The site's Day · Night switch (components/ThemeSwitch.astro): a SegmentedControl rendered
 *  at build time, wired here without the Svelte runtime, so pages with no other island ship
 *  no framework code. Each button names its theme in its text ("Day", "Night"). The pressed
 *  segment starts from the theme the head script applied and follows the system preference
 *  while nothing is stored. Returns a function that removes the listeners. */
export function wireThemeSwitch(
  group: HTMLElement,
  root: HTMLElement,
  system: MediaQueryList,
  storage: Storage | null,
): () => void {
  const buttons = [...group.querySelectorAll('button')].flatMap((button) => {
    const theme = parseTheme(button.textContent?.trim().toLowerCase());
    return theme ? [{ button, theme }] : [];
  });
  // A relabelled or extra button would leave the switch silently dead: fail loudly instead.
  if (buttons.map((b) => b.theme).join() !== 'day,night')
    throw new Error('theme switch: expected a Day and a Night button');
  const show = (theme: Theme) => {
    for (const b of buttons) b.button.setAttribute('aria-pressed', String(b.theme === theme));
  };
  const onclick = (event: Event) => {
    const hit = buttons.find((b) => b.button === event.currentTarget);
    if (!hit) return;
    // One crossfade for a pointer's choice; at once for a key (C12.4d).
    changeTheme(() => {
      chooseTheme(root, hit.theme, storage);
      show(hit.theme);
    });
  };
  const follow = (event: MediaQueryListEvent) => {
    if (parseTheme(root.dataset['theme']) === null) show(event.matches ? 'night' : 'day');
  };
  for (const b of buttons) b.button.addEventListener('click', onclick);
  system.addEventListener('change', follow);
  show(currentTheme(root, system.matches));
  // Shown only from here on (site.css): before this its pressed segment may not be the theme.
  // Who pressed: only a pointer's choice crossfades (motion/theme.ts, C12.7).
  const unwatch = watchIntent();
  group.dataset['wired'] = '';
  return () => {
    for (const b of buttons) b.button.removeEventListener('click', onclick);
    system.removeEventListener('change', follow);
    unwatch();
  };
}
