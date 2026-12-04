// Reads web/src/styles/tokens.css for the token tests: custom properties per block, var()
// resolution per theme, and WCAG 2 contrast. Test support only; never shipped.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const TOKENS_PATH = fileURLToPath(new URL('../../src/styles/tokens.css', import.meta.url));
export const tokensCss = readFileSync(TOKENS_PATH, 'utf8');

export type Props = Map<string, string>;

/** The custom properties declared directly inside the first block opened by `selector {`. */
export function block(css: string, selector: string): Props {
  const start = css.indexOf(selector + ' {');
  if (start < 0) throw new Error(`tokens.css has no block "${selector} {"`);
  const open = css.indexOf('{', start);
  let depth = 0;
  let body = '';
  for (let i = open; i < css.length; i++) {
    const ch = css[i] as string;
    if (ch === '{') depth++;
    else if (ch === '}') depth--;
    if (depth === 0) break;
    if (i === open) continue;
    body += depth === 1 ? ch : ' ';
  }
  const props: Props = new Map();
  const clean = body.replace(/\/\*[\s\S]*?\*\//g, '');
  for (const m of clean.matchAll(/(--[a-z0-9-]+)\s*:\s*([^;]+);/g)) {
    props.set(m[1] as string, (m[2] as string).trim().replace(/\s+/g, ' '));
  }
  return props;
}

export const ROOT = ':root';
export const NIGHT_ATTR = ":root[data-theme='night']";
export const NIGHT_MEDIA = ":root:not([data-theme='day'])";

/** Every property as one theme sees it: the root, then the theme's overrides. */
export function theme(name: 'day' | 'night'): Props {
  const props = new Map(block(tokensCss, ROOT));
  if (name === 'night') for (const [k, v] of block(tokensCss, NIGHT_ATTR)) props.set(k, v);
  return props;
}

export function resolve(props: Props, name: string, seen: string[] = []): string {
  if (seen.includes(name)) throw new Error(`cycle: ${[...seen, name].join(' -> ')}`);
  const raw = props.get(name);
  if (raw === undefined) throw new Error(`undefined token ${name}`);
  return raw.replace(/var\((--[a-z0-9-]+)\)/g, (_m, inner: string) =>
    resolve(props, inner, [...seen, name]),
  );
}

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function luminance(hex: string): number {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m) throw new Error(`not a #rrggbb colour: ${hex}`);
  const n = parseInt(m[1] as string, 16);
  return (
    0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255)
  );
}

/** WCAG 2 contrast ratio of two #rrggbb colours. */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}
