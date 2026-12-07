// @vitest-environment node
// The motion language's CSS rules (docs/design/MOTION.md), over every stylesheet and <style>
// block in the shared code, the lab and the site:
// - only transform, opacity and stroke-dashoffset move; colours may cross-fade on a state change;
//   overlay and display only switch (allow-discrete) so an exit can finish;
// - hover effects apply to fine pointers only.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const ROOTS = ['src', 'lab', 'site/src'];

export const MOVES = ['transform', 'translate', 'scale', 'rotate', 'opacity', 'stroke-dashoffset'];
export const ALLOWED = new Set([
  ...MOVES,
  'color',
  'background-color',
  'border-color',
  // An SVG mark's colour: storyboard 2 dims unrelated marks to ink4 as a cross-fade.
  'stroke',
  'overlay',
  'display',
]);
const FINE = '@media (hover: hover) and (pointer: fine)';

function files(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

function css(path: string): string {
  const text = readFileSync(path, 'utf8');
  const style = path.endsWith('.css')
    ? text
    : [...text.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
  return style.replace(/\/\*[\s\S]*?\*\//g, '');
}

/** The properties named in `transition:` and `transition-property:` declarations. */
export function transitioned(style: string): string[] {
  const names: string[] = [];
  for (const [, prop, value] of style.matchAll(/\b(transition(?:-property)?)\s*:\s*([^;}]+)/g)) {
    for (const part of (value as string).split(',')) {
      const first = part.trim().split(/\s+/)[0] ?? '';
      if (prop === 'transition-property' || !/^(var\(|\d|none|inherit|initial)/.test(first)) {
        names.push(first);
      }
    }
  }
  return names;
}

/** Selectors with :hover that are not inside the fine-pointer media query. */
export function ungatedHover(style: string): string[] {
  const out: string[] = [];
  const stack: boolean[] = [];
  let prelude = '';
  for (const ch of style) {
    if (ch === '{') {
      const head = prelude.trim();
      const gated = stack.some(Boolean) || head.startsWith(FINE);
      if (head.includes(':hover') && !stack.some(Boolean)) out.push(head);
      stack.push(gated);
      prelude = '';
    } else if (ch === '}') {
      stack.pop();
      prelude = '';
    } else if (ch === ';') {
      prelude = '';
    } else {
      prelude += ch;
    }
  }
  return out;
}

/** `:active` rules that move something (a press) but would also run on a keyboard press: Space
 *  and Enter make a focused control :active, and keyboard actions never animate (ADR-0048). A
 *  press is the pointer's when the control is not :focus-visible. */
const MOVING = /(^|[;\s{])(transform|scale|translate|rotate)\s*:/;
/** True when some `:not(...)` in the selector, nested parentheses included, names :focus-visible. */
function keyboardSafe(selector: string): boolean {
  for (let at = selector.indexOf(':not('); at !== -1; at = selector.indexOf(':not(', at + 1)) {
    let depth = 0;
    for (let k = at + 4; k < selector.length; k += 1) {
      if (selector[k] === '(') depth += 1;
      if (selector[k] === ')') depth -= 1;
      if (depth === 0) {
        if (selector.slice(at, k + 1).includes(':focus-visible')) return true;
        break;
      }
    }
  }
  return false;
}
/** A selector list split at its top-level commas, not those inside :not(...) or :has(...). */
function topLevel(selector: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = '';
  for (const ch of selector) {
    if (ch === '(') depth += 1;
    if (ch === ')') depth -= 1;
    if (ch === ',' && depth === 0) {
      parts.push(current);
      current = '';
    } else {
      current += ch;
    }
  }
  return [...parts, current];
}

export function keyboardPress(style: string): string[] {
  const out: string[] = [];
  for (const [, head, body] of style.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selector = (head as string).trim();
    if (!selector.includes(':active') || !MOVING.test(body as string)) continue;
    for (const part of topLevel(selector)) {
      if (part.includes(':active') && !keyboardSafe(part)) out.push(part.trim());
    }
  }
  return out;
}

const sources = ROOTS.flatMap((root) => files(join(WEB, root)))
  .filter((path) => /\.(css|svelte|astro)$/.test(path))
  .map((path) => ({ rel: relative(WEB, path).split(sep).join('/'), style: css(path) }))
  // The vendored Stageshow kit is filmed, never shipped (ADR-0050); its own CSS stays as written.
  .filter(({ rel }) => !rel.startsWith('site/src/demos/kit/'));

describe('motion rules hold in every stylesheet', () => {
  test('the scan reaches the components and the base styles', () => {
    const rels = sources.map((s) => s.rel);
    expect(rels).toEqual(expect.arrayContaining(['src/styles/base.css', 'src/ui/Tooltip.svelte']));
  });

  test.each(sources)('$rel transitions only what may move or change colour', ({ style }) => {
    expect(transitioned(style).filter((p) => !ALLOWED.has(p))).toEqual([]);
  });

  test.each(sources)('$rel gates every hover effect to fine pointers', ({ style }) => {
    expect(ungatedHover(style)).toEqual([]);
  });

  test.each(sources)('$rel presses only for a pointer, never for a key', ({ style }) => {
    expect(keyboardPress(style)).toEqual([]);
  });

  test.each(['src/ui/Button.svelte', 'site/src/components/CopyButton.svelte'])(
    '%s cross-fades its copy confirmation for a pointer only (C12.7)',
    (rel) => {
      const style = sources.find((s) => s.rel === rel)?.style ?? '';
      const rules = [...style.matchAll(/([^{}]+)\{([^{}]*--duration-copy[^{}]*)\}/g)];
      expect(rules.length).toBeGreaterThan(0);
      for (const [, head] of rules) expect(head).toContain(':not(:focus-visible)');
    },
  );

  test('under reduced motion the spinner turns slower, never stops (C12.7 review)', () => {
    const style = sources.find((s) => s.rel === 'src/ui/Spinner.svelte')?.style ?? '';
    const reduced = style.slice(style.indexOf('@media (prefers-reduced-motion: reduce)'));
    expect(reduced).not.toMatch(/animation:\s*none/);
    expect(reduced).toMatch(/animation-duration:\s*calc\(var\(--duration-spinner\) \* 2\.5\)/);
  });

  test('under reduced motion a press changes colour only: the press scale is 1 (C12.7)', () => {
    const base = sources.find((s) => s.rel === 'src/styles/base.css')?.style ?? '';
    const reduced = base.slice(base.indexOf('@media (prefers-reduced-motion: reduce)'));
    expect(reduced).toMatch(/:root\s*\{\s*--press-scale:\s*1;\s*\}/);
  });
});

describe('the scans catch what they should', () => {
  test('a layout property in a transition', () => {
    expect(transitioned('a { transition: width 1s, opacity var(--d) var(--e); }')).toEqual([
      'width',
      'opacity',
    ]);
    expect(transitioned('a { transition-duration: var(--d); }')).toEqual([]);
  });

  test('a press that would move on a key, and one that would not', () => {
    expect(keyboardPress('.b:active { transform: scale(0.97); }')).toEqual(['.b:active']);
    expect(keyboardPress('.b:active:not(:focus-visible) { transform: scale(0.97); }')).toEqual([]);
    expect(keyboardPress('.b:active { background: red; }')).toEqual([]);
    expect(keyboardPress('.b:active:not([aria-busy], :focus-visible) { scale: 0.9; }')).toEqual([]);
    expect(
      keyboardPress('.c:not(.d, :has(:focus-visible)):active .e { transform: none; }'),
    ).toEqual([]);
    expect(keyboardPress('.c:not(.d):active .e { transform: none; }')).toEqual([
      '.c:not(.d):active .e',
    ]);
  });

  test('a hover outside the media query, and one inside it', () => {
    expect(ungatedHover('.a:hover { color: red; }')).toEqual(['.a:hover']);
    expect(ungatedHover(`${FINE} { .a:hover { color: red; } }`)).toEqual([]);
  });
});
