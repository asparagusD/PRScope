// @vitest-environment node
// The plot's components draw positions; they never compute them (C10.3). Positions come from
// layout.ts and anchors.ts, which are pure and tested as data. This is the lint boundary.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const HERE = dirname(fileURLToPath(import.meta.url));
const COMPONENTS = readdirSync(HERE)
  .filter((name) => name.endsWith('.svelte'))
  .sort();
const GEOMETRY =
  /\b(cx|cy|x|y|x1|y1|x2|y2|r|width|height|dx|dy|d|points|transform|viewBox)=\{([^}]*)\}/g;
const ARITHMETIC = /[+*/%]|\s-\s|(?<![\w$.])-(?=[\w$(])/;

/** Findings in one component's source: Math, and arithmetic inside a geometry attribute. */
function findings(source: string): string[] {
  const out: string[] = [];
  if (/\bMath\./.test(source)) out.push('uses Math');
  for (const [, attr, expr] of source.matchAll(GEOMETRY)) {
    if (ARITHMETIC.test(expr ?? '')) out.push(`${attr}={${expr}} computes a position`);
  }
  return out;
}

describe('plot components draw, never compute positions', () => {
  it('has components to check', () => expect(COMPONENTS).toContain('Plot.svelte'));

  it.each(COMPONENTS)('%s', (name) => {
    expect(findings(readFileSync(join(HERE, name), 'utf8'))).toEqual([]);
  });

  it.each([
    ['<circle cx={layout.centre + 4} />', 'cx'],
    ['<line x2={a.x * 2} />', 'x2'],
    ['<text y={label.y - 8}>', 'y'],
    ['<script>const t = Math.cos(1);</script>', 'Math'],
  ])('catches %s', (source, what) => {
    expect(findings(source).join(' ')).toContain(what);
  });

  it('allows plain references', () => {
    expect(findings('<circle cx={layout.centre} cy={mark.y} r={band.outer} />')).toEqual([]);
  });
});
