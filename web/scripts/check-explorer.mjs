// Checks the built explorer (ADR-0013): one self-contained file, no GSAP, inside the budgets.
// Budgets in bytes (ADR-0045, superseding ADR-0013's pre-code estimates): JS <= 222,000
// minified, CSS <= 72,500 without the fonts, fonts <= 100,000 as inlined base64 (all six faces,
// ADR-0039), and the shell without report data <= 400,000. Gzip sizes are printed for
// information only: the file is opened locally, so parse and style cost follow raw bytes.
// Exit 1 on failure.
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';

const BUDGET = { js: 222_000, css: 72_500, fonts: 100_000, shell: 400_000 };
/** The embedded report, which C10.8 adds; the shell is the file without it. */
const DATA_BLOCK = /<script\b[^>]*\bid=["']prscope-report["'][^>]*>[\s\S]*?<\/script>/i;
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
const shell = Buffer.byteLength(html.replace(DATA_BLOCK, ''), 'utf8');
if (shell > BUDGET.shell)
  problems.push(`the shell ${shell} B is over the ${BUDGET.shell} B budget`);
const gz = (/** @type {string} */ text) => gzipSync(text, { level: 9 }).length;

for (const p of problems) console.log(`check-explorer: ${p}`);
console.log(
  `check-explorer ${problems.length ? 'FAIL' : 'OK'}: shell ${shell}/${BUDGET.shell} B, ` +
    `JS ${js}/${BUDGET.js} B, CSS ${css}/${BUDGET.css} B, ` +
    `fonts ${fonts}/${BUDGET.fonts} B in ${fontData.length} faces; ` +
    `gzip (information only) file ${gz(html)} B, JS ${gz(inline(html, 'script'))} B`,
);
process.exit(problems.length ? 1 : 0);
