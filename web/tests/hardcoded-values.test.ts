// @vitest-environment node
// Tokens only (design-review 4): no hex or rgb()/hsl() colour, px radius, ms/s duration or
// px/rem/em size outside web/src/styles/tokens.css, and no primitive (--p-*) token used outside
// web/src/styles. Components use the semantic layer. A size may name a token (`--x: 72rem`),
// sit in a media or container query (CSS allows no var() there) or be the 1px clip of a
// visually hidden element.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const ROOTS = ['src', 'lab', 'site/src'];
const EXTENSIONS = ['.css', '.svelte', '.astro', '.ts', '.js'];
const TOKENS = 'src/styles/tokens.css';

function files(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

/** The text a rule applies to: whole CSS files, <style> blocks and style="" attributes. */
function styleText(path: string, text: string): string {
  if (path.endsWith('.css')) return text;
  const blocks = [...text.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]);
  const attrs = [...text.matchAll(/\bstyle\s*=\s*(["'])([\s\S]*?)\1/g)].map((m) => m[2]);
  return [...blocks, ...attrs].join('\n').replace(/\/\*[\s\S]*?\*\//g, '');
}

export const RULES: [string, RegExp][] = [
  ['hex colour', /(?<![\w&-])#[0-9a-fA-F]{3,8}\b/],
  ['rgb() or hsl() colour', /\b(?:rgba?|hsla?|oklch|lab|lch)\(/],
  ['px radius', /\bborder(?:-[a-z]+)*-radius\s*:[^;]*\d(?:\.\d+)?px/],
  ['ms or s duration', /(?<![\w.-])\d+(?:\.\d+)?m?s\b/],
  ['primitive token outside styles', /var\(\s*--p-/],
];

/** The clip of a visually hidden element: 1px in one axis. */
const CLIP = /^(?:width|height|inline-size|block-size)\s*:\s*1px$/;
const SIZE = /(?<![\w.#-])\d*\.?\d+(?:px|rem|em)\b/;

/** Declarations with a px, rem or em literal that is not a token, a query or the clip. */
export function sizeFindings(style: string): string[] {
  return style
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .split(/[{};]/)
    .map((part) => part.trim())
    .filter((decl) => decl.includes(':') && !decl.startsWith('@') && !decl.startsWith('--'))
    .filter((decl) => SIZE.test(decl) && !CLIP.test(decl));
}

/** Every finding in one source text, for the scan and for the probe tests below. */
export function findings(path: string, text: string): string[] {
  const style = styleText(path, text);
  const out: string[] = [];
  if (sizeFindings(style).length > 0) out.push('px, rem or em size');
  for (const [name, re] of RULES) {
    if (name === 'primitive token outside styles') {
      if (re.test(text)) out.push(name);
    } else if (re.test(style)) {
      out.push(name);
    }
  }
  return out;
}

const sources = ROOTS.flatMap((root) => files(join(WEB, root)))
  .map((path) => relative(WEB, path).split(sep).join('/'))
  .filter((rel) => EXTENSIONS.some((ext) => rel.endsWith(ext)))
  .filter((rel) => !rel.endsWith('.test.ts') && rel !== TOKENS)
  // The vendored Stageshow kit keeps its own defaults; review/look.css maps every one of them
  // to the site's tokens (ADR-0050).
  .filter(
    (rel) => !rel.startsWith('site/src/demos/kit/') && !rel.startsWith('site/src/demos/scripts/'),
  );

/** The review film's stage is laid out in design pixels of a fixed 720 x 420 (and 358 x 460)
 *  stage, as Stageshow lays out a stage (ADR-0050); its colours, radii, type and durations are
 *  tokens and are still scanned. */
const STAGE_PIXELS = 'site/src/demos/review/review.css';

describe('no hard-coded design values outside tokens.css', () => {
  test('the scan reaches the shared code, the lab and the site', () => {
    expect(sources).toContain('src/styles/base.css');
    expect(sources.some((rel) => rel.endsWith('.svelte'))).toBe(true);
    expect(sources.some((rel) => rel.endsWith('.astro'))).toBe(true);
  });

  test.each(sources)('%s', (rel) => {
    const text = readFileSync(join(WEB, rel), 'utf8');
    let found = findings(rel, text);
    if (rel.startsWith('src/styles/')) found = found.filter((f) => !f.startsWith('primitive'));
    if (rel === STAGE_PIXELS) found = found.filter((f) => f !== 'px, rem or em size');
    expect(found).toEqual([]);
  });
});

describe('the scan catches each kind of value', () => {
  test.each([
    ['a.css', '.x { color: #A8146E; }', 'hex colour'],
    ['a.css', '.x { background: rgba(0, 0, 0, 0.5); }', 'rgb() or hsl() colour'],
    ['a.css', '.x { border-top-left-radius: 2px; }', 'px radius'],
    ['a.css', '.x { transition: opacity 120ms ease; }', 'ms or s duration'],
    ['A.svelte', '<div style="animation-duration: 0.2s"></div>', 'ms or s duration'],
    ['A.svelte', '<style>.x { color: var(--p-ink); }</style>', 'primitive token outside styles'],
    ['a.css', '.x { max-inline-size: 72rem; }', 'px, rem or em size'],
    ['A.svelte', '<style>.x { padding: 0 3px; }</style>', 'px, rem or em size'],
    ['A.astro', '<p style="margin-top: 0.5em"></p>', 'px, rem or em size'],
  ])('%s: %s', (path, text, rule) => {
    expect(findings(path, text)).toContain(rule);
  });

  test('tokens, ids and entities pass', () => {
    const ok =
      '<style>.x { color: var(--text); transition: opacity var(--duration-hover); }</style>';
    expect(findings('A.svelte', ok + '<a href="#app">&#160;</a>')).toEqual([]);
  });

  test('a size token, a query and the 1px clip pass', () => {
    const ok =
      ':root { --frame: 72rem; } @media (max-width: 767px) { .x { inline-size: 1px; height: 1px; } }';
    expect(findings('a.css', ok)).toEqual([]);
  });
});
