// Checks the built explorer (ADR-0013): one self-contained file, no GSAP, inside the budgets.
// Budgets in bytes: JS <= 150 KB minified, CSS <= 30 KB without the fonts, fonts <= 100 KB as
// inlined base64 (all six faces, ADR-0039). The 350 KB shell joins in C10.8. Exit 1 on failure.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const BUDGET = { js: 150_000, css: 30_000, fonts: 100_000 };
const FACES = 6;
const path = fileURLToPath(new URL('../dist/explorer/explorer.html', import.meta.url));

const TAGS = {
  script: /<script\b[^>]*>([\s\S]*?)<\/script>/gi,
  style: /<style\b[^>]*>([\s\S]*?)<\/style>/gi,
};
const FONT_DATA = /url\(\s*["']?data:font\/woff2;base64,([A-Za-z0-9+/=]+)["']?\s*\)/g;
const ANY_URL = /url\(\s*["']?([^"')\s]+)/g;

/** @param {string} html @param {'script' | 'style'} tag */
function inline(html, tag) {
  return [...html.matchAll(TAGS[tag])].map((m) => m[1] ?? '').join('');
}

const html = readFileSync(path, 'utf8');
const problems = [];
if (/<script\b[^>]*\bsrc\s*=/i.test(html)) problems.push('a <script src> is not inlined');
if (/<link\b[^>]*\brel\s*=\s*["']?(stylesheet|modulepreload|preload)/i.test(html)) {
  problems.push('a <link> still loads a file');
}
if (!/<link\b[^>]*\brel\s*=\s*["']?icon["']?[^>]*\bhref\s*=\s*["']data:/i.test(html)) {
  problems.push('no data: icon link, so the browser would request /favicon.ico');
}
if (
  !/<!--[^>]*Modified Version[^>]*IBM Corp\.[^>]*SIL Open Font License, Version 1\.1/.test(html)
) {
  problems.push('the OFL font notice (an HTML comment) is missing');
}
if (/gsap|greensock/i.test(html)) {
  problems.push('GSAP is in the explorer (ADR-0013 allows it on the site only)');
}

const styles = inline(html, 'style');
const fontData = [...styles.matchAll(FONT_DATA)].map((m) => m[1] ?? '');
for (const [, url] of styles.matchAll(ANY_URL)) {
  if (!url?.startsWith('data:')) problems.push(`a CSS url() is not inlined: ${url}`);
}
if (fontData.length !== FACES) {
  problems.push(`${fontData.length} inlined woff2 faces, expected ${FACES}`);
}
const fonts = fontData.reduce((sum, b64) => sum + b64.length, 0);
const js = Buffer.byteLength(inline(html, 'script'), 'utf8');
const css = Buffer.byteLength(styles, 'utf8') - fonts;
if (js > BUDGET.js) problems.push(`JS ${js} B is over the ${BUDGET.js} B budget`);
if (css > BUDGET.css) problems.push(`CSS ${css} B is over the ${BUDGET.css} B budget`);
if (fonts > BUDGET.fonts) problems.push(`fonts ${fonts} B is over the ${BUDGET.fonts} B budget`);

for (const p of problems) console.log(`check-explorer: ${p}`);
console.log(
  `check-explorer ${problems.length ? 'FAIL' : 'OK'}: ${Buffer.byteLength(html, 'utf8')} B file, ` +
    `JS ${js}/${BUDGET.js} B, CSS ${css}/${BUDGET.css} B, ` +
    `fonts ${fonts}/${BUDGET.fonts} B in ${fontData.length} faces`,
);
process.exit(problems.length ? 1 : 0);
