// @vitest-environment node
// THREAT_MODEL T13 as amended by ADR-0044: the shipped explorer code (web/src) builds exactly
// one link from report data, the inspector's GitHub link from githubFileUrl(). Every other way
// to point the browser somewhere is refused here: href bindings, SVG hrefs, attribute writes,
// window.open, location assignments and attribute spreads onto links.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const ROOT = join(WEB, 'src');
const ALLOWED = new Set(['explorer/Inspector.svelte: href={inspection.link}']);

function files(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) return files(path);
      return /\.(svelte|ts)$/.test(name) && !/\.test\.ts$/.test(name) ? [path] : [];
    });
}

const PATTERNS: [string, RegExp][] = [
  ['href binding', /\b(?:xlink:)?href=\{[^}]*\}/g],
  ['href attribute with an expression', /\b(?:xlink:)?href="[^"]*\{[^"]*"/g],
  ['href shorthand', /\{href\}/g],
  ['setAttribute href', /setAttribute(?:NS)?\([^)]*['"](?:xlink:)?href['"]/g],
  ['window.open', /\bwindow\.open\s*\(/g],
  ['location assignment', /\blocation(?:\.href)?\s*=(?!=)/g],
  ['spread onto a link', /<a\b[^>]*\{\.\.\.[^}]*\}/g],
];

export function findings(rel: string, text: string): string[] {
  const out: string[] = [];
  for (const [name, pattern] of PATTERNS) {
    for (const match of text.matchAll(pattern)) {
      const hit = `${rel}: ${match[0]}`;
      if (!ALLOWED.has(hit)) out.push(`${name}: ${hit}`);
    }
  }
  return out;
}

describe('links in the shipped explorer code (T13, ADR-0044)', () => {
  it('builds no link from report data except the inspector GitHub link', () => {
    const all = files(ROOT).flatMap((path) =>
      findings(relative(ROOT, path).split(sep).join('/'), readFileSync(path, 'utf8')),
    );
    expect(all).toEqual([]);
  });

  it('has the one allowed link in place', () => {
    const inspector = readFileSync(join(ROOT, 'explorer', 'Inspector.svelte'), 'utf8');
    expect(inspector).toContain('href={inspection.link}');
    expect(inspector).toContain('rel="noopener noreferrer"');
    expect(inspector).toContain('referrerpolicy="no-referrer"');
  });

  it.each([
    ['<a href={report.path}>', 'href binding'],
    ['<use xlink:href={x} />', 'href binding'],
    ['<a href="https://x/{p}">', 'href attribute'],
    ['<a {href}>', 'href shorthand'],
    ["el.setAttribute('href', p)", 'setAttribute'],
    ['window.open(p)', 'window.open'],
    ['location.href = p', 'location'],
    ['<a class="x" {...attrs}>', 'spread'],
  ])('catches %s', (source, name) => {
    expect(findings('x.svelte', source).join(' ')).toContain(name);
  });
});
