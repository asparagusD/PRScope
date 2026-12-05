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

const sources = ROOTS.flatMap((root) => files(join(WEB, root)))
  .filter((path) => /\.(css|svelte|astro)$/.test(path))
  .map((path) => ({ rel: relative(WEB, path).split(sep).join('/'), style: css(path) }));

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
});

describe('the scans catch what they should', () => {
  test('a layout property in a transition', () => {
    expect(transitioned('a { transition: width 1s, opacity var(--d) var(--e); }')).toEqual([
      'width',
      'opacity',
    ]);
    expect(transitioned('a { transition-duration: var(--d); }')).toEqual([]);
  });

  test('a hover outside the media query, and one inside it', () => {
    expect(ungatedHover('.a:hover { color: red; }')).toEqual(['.a:hover']);
    expect(ungatedHover(`${FINE} { .a:hover { color: red; } }`)).toEqual([]);
  });
});
