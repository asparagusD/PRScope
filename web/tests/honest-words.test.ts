// @vitest-environment node
// honest-impact 6: no string in web/src or the site (web/site/src) says the change will break something, finds a bug,
// gives a probability or a likelihood, calls a merge safe or code covered, or names a risk
// of failure. Source files are read whole (strings, markup and comments: a comment is often
// copied into copy); test files by their quoted strings, so a test may still assert that a
// word is absent with a regular expression.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const ROOTS = [join(WEB, 'src'), join(WEB, 'site', 'src')];
const EXTENSIONS = ['.ts', '.svelte', '.astro', '.js', '.css', '.json'];

export const FORBIDDEN: readonly [string, RegExp][] = [
  ['will break', /\bwill\s+break\b/i],
  ['broken by', /\bbroken\s+by\b/i],
  ['bug', /\bbugs?\b/i],
  ['probability', /\bprobabilit(?:y|ies)\b/i],
  ['safe to merge', /\bsafe\s+to\s+merge\b/i],
  ['covered by', /\bcovered\s+by\b/i],
  ['risk of failure', /\brisk\s+of\s+failure\b/i],
  ['likelihood', /\blikelihoods?\b/i],
];

function files(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

/** Quoted strings of a test file: '...', "..." and `...`, escapes kept. */
const QUOTED = /(['"`])(?:\\[\s\S]|(?!\1)[^\\])*\1/g;

/** Comments, and regular-expression literals after ( , = or !, removed from a test file, so
 *  an apostrophe in prose or a pattern of absent words is not read as a string. */
const COMMENTS = /\/\*[\s\S]*?\*\/|(^|[^:'"`\\])\/\/[^\n]*/g;
const REGEXES = /([(,=!]\s*)\/(?![*/])(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\n\\[])+\/[dgimsuvy]*/g;

function testStrings(text: string): string {
  const code = text.replace(COMMENTS, '$1').replace(REGEXES, '$1""');
  return (code.match(QUOTED) ?? []).join('\n');
}

export function forbiddenIn(rel: string, text: string): string[] {
  const scanned = rel.endsWith('.test.ts') ? testStrings(text) : text;
  return FORBIDDEN.filter(([, re]) => re.test(scanned)).map(([word]) => word);
}

const sources = ROOTS.flatMap(files)
  .map((path) => relative(WEB, path).split(sep).join('/'))
  .filter((rel) => EXTENSIONS.some((ext) => rel.endsWith(ext)));

describe('no forbidden words in web/src and the site (honest-impact 6)', () => {
  test('the scan reaches the explorer, the plot, the motion module, the components and the site', () => {
    for (const dir of ['src/explorer/', 'src/plot/', 'src/motion/', 'src/ui/', 'site/src/pages/'])
      expect(sources.some((rel) => rel.startsWith(dir))).toBe(true);
    expect(sources).toContain('site/src/pages/index.astro');
  });

  test.each(sources)('%s', (rel) => {
    expect(forbiddenIn(rel, readFileSync(join(WEB, rel), 'utf8'))).toEqual([]);
  });
});

describe('the scan catches each word', () => {
  test.each([
    ['a.svelte', '<p>This change will break 3 modules.</p>', 'will break'],
    ['a.ts', "const s = 'Broken by src/a.py';", 'broken by'],
    ['a.ts', '// a likely bug here', 'bug'],
    ['a.ts', 'const p = `probability ${x}`;', 'probability'],
    ['a.svelte', '<span>Safe to merge</span>', 'safe to merge'],
    ['a.ts', '"covered by tests"', 'covered by'],
    ['a.ts', "'Risk of failure: high'", 'risk of failure'],
    ['a.test.ts', "expect(x).toBe('Likelihood 3');", 'likelihood'],
  ])('%s: %s', (rel, text, word) => {
    expect(forbiddenIn(rel, text)).toContain(word);
  });

  test('a test may assert absence with a regular expression', () => {
    expect(forbiddenIn('a.test.ts', 'expect(t).not.toMatch(/break|bug|probab/i);')).toEqual([]);
  });

  test('debug and debugging are not the word bug', () => {
    expect(forbiddenIn('a.ts', 'debug(); // debugging')).toEqual([]);
  });
});
