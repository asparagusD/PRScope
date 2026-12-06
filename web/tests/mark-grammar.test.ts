// @vitest-environment node
// Mark grammar (design-language; gate G7): the dashed, dotted and hatched patterns and the
// magenta token are drawn by the mark components (src/ui/marks/) and by a short, named list of
// places that draw a mark or a changed file's label with their values. Anything else that uses
// one fails, so a new use is a decision, not an accident. The Key's own match to the marks is
// tested in src/ui/marks/marks.test.ts ("the Key").
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const ROOTS = ['src', 'lab', 'site/src'];
const EXTENSIONS = ['.css', '.svelte', '.astro', '.ts', '.js'];
const MARKS = 'src/ui/marks/';

/** The magenta tokens: this pull request, and nothing else. */
const MAGENTA = /--(?:p-mag|p-magwash|pull-request|pull-request-wash)\b(?!-)/;
/** A pattern: a basis dash or hatch token, a hatch pattern, a literal SVG dash array, or a
 *  CSS dashed or dotted line style. */
const PATTERN = new RegExp(
  [
    /--(?:p-dash-|basis-(?:conditional|heuristic|not-analysed)-(?:dash|fill|angle|pitch)\b)/,
    /--(?:p-hatch-|place-hatch-|node-hatch-|strip-hatch-)/,
    /<pattern\b|\bHatchPattern\b|repeating-(?:linear|radial)-gradient/,
    /stroke-dasharray\s*[:=]\s*["']?\d/,
    /(?:border|outline|text-decoration)[\w-]*\s*:[^;]*\b(?:dashed|dotted)\b/,
  ]
    .map((re) => re.source)
    .join('|'),
);

/** Outside the mark components, the places allowed magenta, each a changed file's mark, name
 *  or count. */
export const MAGENTA_SITES: Record<string, string> = {
  'src/plot/Plot.svelte': "a changed module's label on the plot",
  'src/ui/TableRow.svelte': "a changed row's wash and its word 'changed'",
  'src/ui/TreeRow.svelte': "a changed module's name in the tree",
  'src/explorer/ListTable.svelte': "a changed row's wash and its word 'changed'",
  'src/explorer/Inspector.svelte': "the changed origin's dot and its word 'changed'",
  'site/src/pages/index.astro': "a changed file's name in the home narrative",
  'site/src/demos/review/review.css': "the film's changed node and its label",
  'lab/TokenSheet.svelte': 'the lab swatch of each colour token',
};

/** Outside the mark components, the places allowed a pattern token: each draws a leg or the
 *  not-analysed place with the mark components' values. */
export const PATTERN_SITES: Record<string, string> = {
  'src/plot/Plot.svelte': "legs in their basis style (geometry.ts) and the place's HatchPattern",
  'site/src/demos/review/review.css': "the film's conditional leg, from the basis token",
};

function files(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

/** Source text without comments, so prose about a dashed line is not a dashed line. */
function code(text: string): string {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/(^|[^:'"`\\])\/\/[^\n]*/g, '$1');
}

/** What one source file breaks: 'magenta', 'pattern', or nothing. */
export function violations(rel: string, text: string): string[] {
  if (rel.startsWith(MARKS)) return [];
  const body = code(text);
  const out: string[] = [];
  if (MAGENTA.test(body) && !(rel in MAGENTA_SITES)) out.push('magenta');
  if (PATTERN.test(body) && !(rel in PATTERN_SITES)) out.push('pattern');
  return out;
}

const sources = ROOTS.flatMap((root) => files(join(WEB, root)))
  .map((path) => relative(WEB, path).split(sep).join('/'))
  .filter((rel) => EXTENSIONS.some((ext) => rel.endsWith(ext)))
  .filter((rel) => !rel.endsWith('.test.ts') && rel !== 'src/styles/tokens.css')
  // The vendored Stageshow kit is mapped to the site's tokens by review/look.css (ADR-0050).
  .filter((rel) => !rel.startsWith('site/src/demos/kit/'));

describe('only the marks draw patterns and magenta', () => {
  test('the scan reaches the marks, the explorer, the lab and the site', () => {
    expect(sources).toContain('src/ui/marks/LineStyle.svelte');
    expect(sources).toContain('src/plot/Plot.svelte');
    expect(sources.some((rel) => rel.startsWith('lab/'))).toBe(true);
    expect(sources.some((rel) => rel.endsWith('.astro'))).toBe(true);
  });

  test.each(sources)('%s', (rel) => {
    expect(violations(rel, readFileSync(join(WEB, rel), 'utf8'))).toEqual([]);
  });

  test('every listed site still uses what it is allowed', () => {
    for (const rel of Object.keys(MAGENTA_SITES)) {
      expect(MAGENTA.test(code(readFileSync(join(WEB, rel), 'utf8'))), rel).toBe(true);
    }
    for (const rel of Object.keys(PATTERN_SITES)) {
      expect(PATTERN.test(code(readFileSync(join(WEB, rel), 'utf8'))), rel).toBe(true);
    }
  });
});

describe('the check catches each kind of use', () => {
  test.each([
    ['src/ui/Button.svelte', '<style>.x { color: var(--pull-request); }</style>', 'magenta'],
    ['src/ui/Card.svelte', '<style>.x { border: 1px dashed var(--rule); }</style>', 'pattern'],
    ['src/ui/Card.svelte', '<style>.x { outline-style: dotted; }</style>', 'pattern'],
    ['src/ui/Card.svelte', '<line stroke-dasharray="4 2" />', 'pattern'],
    [
      'src/ui/Card.svelte',
      '<style>.x { stroke-dasharray: var(--basis-heuristic-dash); }</style>',
      'pattern',
    ],
    [
      'site/src/pages/x.astro',
      '<style>.x { background: repeating-linear-gradient(45deg, red); }</style>',
      'pattern',
    ],
  ])('%s: %s', (rel, text, rule) => {
    expect(violations(rel, text)).toContain(rule);
  });

  test('comments, the mark components and the drawing engine pass', () => {
    expect(
      violations(
        'src/ui/Card.svelte',
        '<style>/* never dashed */ .x { color: var(--text); }</style>',
      ),
    ).toEqual([]);
    expect(violations('src/ui/marks/Hatch.svelte', '<pattern id="h" />')).toEqual([]);
    expect(
      violations('src/motion/x.ts', "el.style.setProperty('stroke-dasharray', `${n} ${n}`);"),
    ).toEqual([]);
  });
});
