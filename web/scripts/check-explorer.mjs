// Checks the built explorer (ADR-0013, ADR-0046): one self-contained file, no GSAP, the CSP,
// the empty report placeholder, inside the budgets.
// Budgets in bytes (ADR-0045, superseding ADR-0013's pre-code estimates): JS <= 222,000
// minified, CSS <= 73,000 without the fonts (ADR-0056, measured with G7's named fixes), fonts <= 100,000 as inlined base64 (all six faces,
// ADR-0039), and the shell without report data <= 400,000. Gzip sizes are printed for
// information only: the file is opened locally, so parse and style cost follow raw bytes.
// Run directly, it checks dist/explorer/explorer.html and exits 1 on failure;
// scripts/build-explorer.mjs imports checkExplorer.
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';

const BUDGET = { js: 222_000, css: 73_000, fonts: 100_000, shell: 400_000 };
/** The embedded report; the shell is the file without it. */
const DATA_BLOCK = /<script\b[^>]*\bid=["']prscope-report["'][^>]*>[\s\S]*?<\/script>/i;
const FACES = 6;
const path = fileURLToPath(new URL('../dist/explorer/explorer.html', import.meta.url));
/** The placeholder exactly as prscope.reporting.html expects it (ADR-0046). */
const EMPTY_DATA_BLOCK = '<script type="application/json" id="prscope-report"></script>';
const CSP_META = /<meta http-equiv="Content-Security-Policy" content="([^"]*)" \/>/g;
const FIXED_DIRECTIVES = [
  "default-src 'none'",
  'font-src data:',
  'img-src data:',
  "connect-src 'none'",
  "frame-src 'none'",
  "form-action 'none'",
  "base-uri 'none'",
];
const HASH = /^'sha256-[A-Za-z0-9+/]{43}='$/;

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

/** @param {string} html @returns {{ problems: string[]; line: string }} */
export function checkExplorer(html) {
  const problems = [];
  const metas = [...html.matchAll(CSP_META)];
  if (metas.length !== 1) problems.push(`${metas.length} CSP meta tags, expected 1`);
  const policy = (metas[0]?.[1] ?? '').split('; ');
  for (const directive of FIXED_DIRECTIVES) {
    if (!policy.includes(directive)) problems.push(`the CSP lacks "${directive}"`);
  }
  for (const name of ['script-src', 'style-src']) {
    const sources =
      policy
        .find((d) => d.startsWith(`${name} `))
        ?.split(' ')
        .slice(1) ?? [];
    if (!sources.length || !sources.every((source) => HASH.test(source)))
      problems.push(`the CSP's ${name} is not hashes only`);
  }
  if (policy.length !== FIXED_DIRECTIVES.length + 2) problems.push('the CSP has extra directives');
  const head = html.indexOf('<head>');
  const firstCode = html.search(/<(script|style)\b/i);
  if (metas[0]?.index === undefined || firstCode < metas[0].index || head > metas[0].index)
    problems.push('the CSP meta does not come before every script and style');
  if (html.split(EMPTY_DATA_BLOCK).length !== 2) problems.push('no single empty report data block');
  if (/\son[a-z]+\s*=/i.test(html.replace(TAGS.script, '').replace(TAGS.style, '')))
    problems.push('an inline event handler attribute (the CSP blocks it)');
  if (/<[a-z][^>]*\sstyle\s*=/i.test(html.replace(TAGS.script, '').replace(TAGS.style, '')))
    problems.push('a static style attribute (the CSP blocks it)');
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
  // ADR-0050: React and the Stageshow demo code live in web/site/src/demos and ship nowhere.
  if (/Symbol\.for\(\s*["'`]react\.|react-dom/.test(html))
    problems.push('React is in the explorer');
  if (/\bss-stage\b|__stageshow/.test(html)) problems.push('demo code is in the explorer');
  // C12.6b: the README's media are for the repository page only.
  if (/docs\/media|explorer-(?:day|night)\.png/.test(html))
    problems.push('README media are in the explorer');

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

  const line =
    `check-explorer ${problems.length ? 'FAIL' : 'OK'}: file ${Buffer.byteLength(html, 'utf8')} B, ` +
    `shell ${shell}/${BUDGET.shell} B, ` +
    `JS ${js}/${BUDGET.js} B, CSS ${css}/${BUDGET.css} B, ` +
    `fonts ${fonts}/${BUDGET.fonts} B in ${fontData.length} faces; ` +
    `gzip (information only) file ${gz(html)} B, JS ${gz(inline(html, 'script'))} B`;
  return { problems, line };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const result = checkExplorer(readFileSync(path, 'utf8'));
  for (const p of result.problems) console.log(`check-explorer: ${p}`);
  console.log(result.line);
  process.exit(result.problems.length ? 1 : 0);
}
