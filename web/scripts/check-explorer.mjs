// Checks the built explorer (ADR-0013): one self-contained file, no GSAP, inside the budgets.
// Budgets in bytes: JS <= 150 KB minified, CSS <= 30 KB. Fonts (<= 100 KB as base64) join in C9.2
// and the 350 KB shell in C10.8. Exit 1 on any failure.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const BUDGET = { js: 150_000, css: 30_000 };
const path = fileURLToPath(new URL('../dist/explorer/explorer.html', import.meta.url));

const TAGS = {
  script: /<script\b[^>]*>([\s\S]*?)<\/script>/gi,
  style: /<style\b[^>]*>([\s\S]*?)<\/style>/gi,
};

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
if (/gsap|greensock/i.test(html))
  problems.push('GSAP is in the explorer (ADR-0013 allows it on the site only)');
const js = Buffer.byteLength(inline(html, 'script'), 'utf8');
const css = Buffer.byteLength(inline(html, 'style'), 'utf8');
if (js > BUDGET.js) problems.push(`JS ${js} B is over the ${BUDGET.js} B budget`);
if (css > BUDGET.css) problems.push(`CSS ${css} B is over the ${BUDGET.css} B budget`);

for (const p of problems) console.log(`check-explorer: ${p}`);
console.log(
  `check-explorer ${problems.length ? 'FAIL' : 'OK'}: ${Buffer.byteLength(html, 'utf8')} B file, ` +
    `JS ${js}/${BUDGET.js} B, CSS ${css}/${BUDGET.css} B`,
);
process.exit(problems.length ? 1 : 0);
