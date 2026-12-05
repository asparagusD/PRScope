// The site's theme choice: Day or Night, kept in this browser only (localStorage), never sent
// anywhere. With no choice stored, the system preference applies through tokens.css.
// THEME_BOOT is the head script that applies a stored choice before first paint; the
// ThemeSwitch island reads and writes the same key.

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
