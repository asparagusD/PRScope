// Browser checks of the packaged one-file explorer in Google Chrome (ADR-0046, THREAT_MODEL T12):
//   node scripts/explorer-browser.mjs [--page FILE --expect JSON]...
// Always:
// - the packaged template opens with no request but the file and data: URLs, no CSP
//   violation and no console error, and shows the no-data state;
// - the same file with an injected inline <script> and an inline event handler runs neither:
//   the CSP blocks both and reports it, and the explorer still mounts.
// Each --page (an explorer with an embedded report, written by prscope) must also open with no
// request, violation or console error, hold exactly its two script elements, and show every
// string of --expect (a JSON array) as text, in the page's text or a title or label.
// Exit 1 on any failure.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright-core';

const PACKAGED = fileURLToPath(
  new URL('../../src/prscope/reporting/assets/explorer.html', import.meta.url),
);
const INJECTED =
  '<script>window.__pwned = "script";</script>' +
  '<img alt="" src="data:," onerror="window.__pwned = &quot;handler&quot;">';

/** @typedef {{ requests: string[]; violations: string[]; errors: string[] }} Seen */

/** @param {import('playwright-core').Browser} browser @param {string} file */
async function open(browser, file) {
  const page = await browser.newPage();
  /** @type {Seen} */
  const seen = { requests: [], violations: [], errors: [] };
  const url = pathToFileURL(file).href;
  page.on('request', (r) => {
    if (r.url() !== url && !r.url().startsWith('data:')) seen.requests.push(r.url());
  });
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') seen.errors.push(m.text());
  });
  page.on('pageerror', (e) => seen.errors.push(String(e)));
  await page.addInitScript(() => {
    /** @type {string[]} */
    const found = [];
    Object.defineProperty(window, '__violations', { value: found });
    document.addEventListener('securitypolicyviolation', (e) =>
      found.push(`${e.effectiveDirective} ${e.blockedURI}`),
    );
  });
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => (document.getElementById('app')?.childElementCount ?? 0) > 0);
  seen.violations = await page.evaluate(() => [
    .../** @type {string[]} */ (/** @type {any} */ (window).__violations),
  ]);
  return { page, seen };
}

/** @param {string} label @param {Seen} seen @param {string[]} problems @param {boolean} csp */
function clean(label, seen, problems, csp = true) {
  for (const r of seen.requests) problems.push(`${label}: requested ${r}`);
  if (csp) for (const v of seen.violations) problems.push(`${label}: CSP violation ${v}`);
  if (csp) for (const e of seen.errors) problems.push(`${label}: console: ${e.slice(0, 200)}`);
}

const pages = [];
for (let i = 2; i < process.argv.length; i += 4) {
  const [flag, file, expectFlag, expect] = process.argv.slice(i, i + 4);
  if (flag !== '--page' || !file || expectFlag !== '--expect' || !expect) {
    console.log('usage: node scripts/explorer-browser.mjs [--page FILE --expect JSON]...');
    process.exit(2);
  }
  pages.push({ file, expect: /** @type {string[]} */ (JSON.parse(expect)) });
}

let browser;
try {
  browser = await chromium.launch({ channel: 'chrome' });
} catch (error) {
  console.log(`explorer-browser FAIL: Google Chrome is needed (channel "chrome"): ${error}`);
  process.exit(1);
}
/** @type {string[]} */
const problems = [];
const scratch = mkdtempSync(join(tmpdir(), 'prscope-explorer-'));
try {
  const template = await open(browser, PACKAGED);
  clean('template', template.seen, problems);
  const state = await template.page.evaluate(() => document.body.textContent ?? '');
  if (!/no report/i.test(state)) problems.push('template: the no-data state is not shown');

  const html = readFileSync(PACKAGED, 'utf8');
  if (html.split('</body>').length !== 2) problems.push('template: not one </body>');
  const injected = join(scratch, 'injected.html');
  writeFileSync(injected, html.replace('</body>', `${INJECTED}</body>`));
  const attack = await open(browser, injected);
  clean('injected', attack.seen, problems, false);
  const pwned = await attack.page.evaluate(() => /** @type {any} */ (window).__pwned ?? null);
  if (pwned !== null) problems.push(`injected: the injected ${pwned} ran`);
  const blocked = attack.seen.violations.map((v) => v.split(' ')[0]).sort();
  if (blocked.join() !== 'script-src-attr,script-src-elem')
    problems.push(`injected: expected two script violations, saw ${blocked.join() || 'none'}`);

  for (const { file, expect } of pages) {
    const { page, seen } = await open(browser, file);
    clean(file, seen, problems);
    const found = await page.evaluate(() => {
      const labels = [...document.querySelectorAll('[title], [aria-label]')].flatMap((e) => [
        e.getAttribute('title') ?? '',
        e.getAttribute('aria-label') ?? '',
      ]);
      const svgTitles = [...document.querySelectorAll('title')].map((t) => t.textContent ?? '');
      return {
        scripts: document.querySelectorAll('script').length,
        text: [document.body.textContent ?? '', ...labels, ...svgTitles].join('\n'),
      };
    });
    if (found.scripts !== 2) problems.push(`${file}: ${found.scripts} script elements, not 2`);
    for (const text of expect)
      if (!found.text.includes(text))
        problems.push(`${file}: does not show ${JSON.stringify(text)}`);
  }
} finally {
  await browser.close();
  rmSync(scratch, { recursive: true, force: true });
}
for (const p of problems) console.log(`explorer-browser: ${p}`);
console.log(
  `explorer-browser ${problems.length ? 'FAIL' : 'OK'}: template, injected script, ${pages.length} report page(s)`,
);
process.exit(problems.length ? 1 : 0);
