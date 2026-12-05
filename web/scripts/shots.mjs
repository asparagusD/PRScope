// `python tools/dev.py shots` (ADR-0041): screenshots of every lab page, later every explorer
// and site screen, at 1440, 1024 and 390 px in Day and Night with reduced motion on, into
// design/shots/ (git-ignored) with a contact sheet. Fails on any console error or warning, page
// error, CSP violation, sideways scroll, or request outside the harness's own server.
// Usage: node scripts/shots.mjs [--only <page>]
import { spawnSync } from 'node:child_process';
import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { build } from 'vite';

/** @typedef {import('playwright-core').Browser} Browser */
/** @typedef {import('playwright-core').BrowserContext} BrowserContext */
/** @typedef {import('playwright-core').Page} Page */
/** @typedef {{ name: string, file: string }} Shot */

const WEB = fileURLToPath(new URL('..', import.meta.url));
const LAB = join(WEB, 'dist', 'lab');
const OUT = join(WEB, '..', 'design', 'shots');
const PLAYWRIGHT = '1.65.1';
const WIDTHS = [1440, 1024, 390];
const THEMES = ['day', 'night'];
/** @type {Record<string, string>} */
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
};
const SITE = join(WEB, 'dist', 'site');
/** The site's GitHub Pages path (web/site/astro.config.mjs `base`). */
const SITE_BASE = '/PRScope';
/** The demo's sample pages (web/site/src/data/demo.json): demo/ is the first. */
const DEMO_PAGES = JSON.parse(
  readFileSync(join(WEB, 'site', 'src', 'data', 'demo.json'), 'utf8'),
).map((/** @type {{ id: string }} */ s, /** @type {number} */ i) =>
  i === 0 ? '/demo/' : `/demo/${s.id}/`,
);
/**
 * Every page of the built site, by shot name: the address under the base. Read from the build
 * itself (C11.4), so a new page is shot without a list to keep: "index.html" is home,
 * "404.html" not-found, "docs/cli/index.html" docs-cli, "demo/hub-change/index.html"
 * demo-hub-change.
 * @returns {Record<string, string>}
 */
function sitePages() {
  /** @param {string} dir @returns {string[]} */
  const walk = (dir) =>
    readdirSync(dir, { withFileTypes: true })
      .sort((a, b) => a.name.localeCompare(b.name))
      .flatMap((e) => (e.isDirectory() ? walk(join(dir, e.name)) : [join(dir, e.name)]));
  /** @type {Record<string, string>} */
  const pages = {};
  for (const file of walk(SITE).filter((f) => f.endsWith('.html'))) {
    const rel = file
      .slice(SITE.length + 1)
      .split(sep)
      .join('/');
    const path = rel === '404.html' ? '/404.html' : `/${rel.replace(/index\.html$/, '')}`;
    const name =
      rel === 'index.html'
        ? 'home'
        : rel === '404.html'
          ? 'not-found'
          : rel.replace(/\/index\.html$/, '').replace(/\//g, '-');
    pages[name] = path;
  }
  return pages;
}

const at = process.argv.indexOf('--only');
const only = at >= 0 ? (process.argv[at + 1] ?? null) : null;
/** @type {string[]} */
const problems = [];

/**
 * Serves the built lab, and nothing outside it.
 * @param {string} root
 * @returns {Promise<{ server: import('node:http').Server, origin: string }>}
 */
function serve(root, prefix = '') {
  const server = createServer((req, res) => {
    let pathname = decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname);
    if (prefix) {
      if (!pathname.startsWith(`${prefix}/`)) {
        res.writeHead(404).end();
        return;
      }
      pathname = pathname.slice(prefix.length);
    }
    // A directory's address serves its index.html, as GitHub Pages does.
    if (pathname.endsWith('/')) pathname += 'index.html';
    const path = normalize(pathname);
    const file = join(root, path);
    const inside = file === root || file.startsWith(root + sep);
    if (!inside || !existsSync(file) || !statSync(file).isFile()) {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
    res.end(readFileSync(file));
  });
  return new Promise((resolve) =>
    server.listen(0, '127.0.0.1', () => {
      const { port } = /** @type {import('node:net').AddressInfo} */ (server.address());
      resolve({ server, origin: `http://127.0.0.1:${port}` });
    }),
  );
}

/**
 * Watches one page for anything the shots must fail on.
 * @param {Page} page
 * @param {string} origin
 * @param {string} label
 */
function watch(page, origin, label) {
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') {
      problems.push(`${label}: console ${m.type()}: ${m.text()}`);
    }
  });
  page.on('pageerror', (e) => problems.push(`${label}: page error: ${e.message}`));
  page.on('request', (r) => {
    const url = r.url();
    if (!url.startsWith(`${origin}/`) && !url.startsWith('data:') && !url.startsWith('blob:')) {
      problems.push(`${label}: network request: ${url}`);
    }
  });
}

/**
 * Forces hover and active on every [data-force] cell and all it contains (a pointer hovers a
 * control and its ancestors), and focus-visible on each focus cell's first focusable element
 * (keyboard focus lands on one), through Chromium's CSS.forcePseudoState, the DevTools "force
 * state". Then checks it took: each forced button must compute differently from the default.
 * @param {BrowserContext} context
 * @param {Page} page
 * @param {string} label
 */
async function forceStates(context, page, label) {
  const cdp = await context.newCDPSession(page);
  await cdp.send('DOM.enable');
  await cdp.send('CSS.enable');
  const { root } = await cdp.send('DOM.getDocument', { depth: -1 });
  /** @param {number} nodeId @param {string} selector */
  const all = async (nodeId, selector) =>
    (await cdp.send('DOM.querySelectorAll', { nodeId, selector })).nodeIds;
  /** @param {number} nodeId @param {string} state */
  const force = (nodeId, state) =>
    cdp.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: [state] });
  for (const state of ['hover', 'active']) {
    for (const id of await all(root.nodeId, `[data-force="${state}"], [data-force="${state}"] *`)) {
      await force(id, state);
    }
  }
  for (const cell of await all(root.nodeId, '[data-force="focus-visible"]')) {
    const { nodeId } = await cdp.send('DOM.querySelector', {
      nodeId: cell,
      selector: 'button:not([disabled]), input:not([disabled]), a[href], [tabindex="0"]',
    });
    if (nodeId) await force(nodeId, 'focus-visible');
  }
  const looks = await page.evaluate(() => {
    /** @param {Element | undefined} cell */
    const style = (cell) => {
      const b = cell?.querySelector('button');
      if (!b) return '';
      const s = getComputedStyle(b);
      return `${s.backgroundColor} ${s.borderColor} ${s.outlineStyle} ${s.transform}`;
    };
    const cells = [...(document.querySelector('tbody tr')?.querySelectorAll('td') ?? [])];
    return { base: style(cells[0]), forced: [1, 2, 3].map((i) => style(cells[i])) };
  });
  ['hover', 'active', 'focus-visible'].forEach((state, i) => {
    const look = looks.forced[i];
    if (!look || look === looks.base) problems.push(`${label}: forcing ${state} changed nothing`);
  });
}

/**
 * The motion sheet's sequencer contract, on the real Web Animations engine.
 * @param {Browser} browser
 * @param {string} origin
 * @param {'reduce' | 'no-preference'} reducedMotion
 */
async function contract(browser, origin, reducedMotion) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    reducedMotion,
  });
  const page = await context.newPage();
  const label = `contract (${reducedMotion})`;
  watch(page, origin, label);
  await page.goto(`${origin}/index.html?page=motion&bare=1&theme=day`);
  await page.getByRole('button', { name: 'Run the sequencer contract' }).click();
  const result = await page
    .locator('[data-contract]')
    .getAttribute('data-contract', { timeout: 15_000 });
  const failed = await page.locator('.outcomes li', { hasText: 'FAIL' }).allTextContents();
  if (result !== 'pass') problems.push(`${label}: ${failed.join(' | ') || 'no result'}`);
  await context.close();
  return result;
}

/**
 * The contact sheet as HTML, every shot as a thumbnail; `srcOf` picks file or data URLs.
 * @param {Shot[]} shots
 * @param {string} chrome
 * @param {(shot: Shot) => string} srcOf
 */
function contactSheet(shots, chrome, srcOf) {
  const cells = shots
    .map((s) => `<figure><img src="${srcOf(s)}" alt=""><figcaption>${s.name}</figcaption></figure>`)
    .join('\n');
  return `<!doctype html><html><head><meta charset="utf-8"><title>PRScope shots</title>
<style>body{margin:16px;font:12px system-ui;background:white;color:black}
main{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;align-items:start}
img{display:block;width:100%;height:220px;object-fit:cover;object-position:top;border:1px solid silver}
figure{margin:0}figcaption{margin-top:4px}</style></head><body>
<p>PRScope lab shots · ${chrome} · playwright-core ${PLAYWRIGHT} · reduced motion on</p>
<main>${cells}</main></body></html>`;
}

/**
 * The per-sample smoke test (C10.7): every sample on the lab's explorer page at each width
 * in both themes, watched for console output, page errors and outside requests, and for
 * sideways scroll. At 1440 Day it also checks the main regions and that Tab reaches every
 * focusable control on the page and comes back round.
 * @param {Browser} browser
 * @param {string} origin
 * @param {string[]} samples
 * @returns {Promise<number>} the pages opened
 */
async function smoke(browser, origin, samples) {
  let opened = 0;
  for (const theme of THEMES) {
    for (const width of WIDTHS) {
      const context = await browser.newContext({
        viewport: { width, height: 900 },
        deviceScaleFactor: 1,
        colorScheme: theme === 'night' ? 'dark' : 'light',
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
      });
      for (const sample of samples) {
        const label = `smoke-${sample}-${theme}-${width}`;
        const page = await context.newPage();
        watch(page, origin, label);
        await page.goto(
          `${origin}/index.html?page=explorer&bare=1&theme=${theme}&sample=${sample}`,
        );
        await page.evaluate(() => document.fonts.ready);
        opened += 1;
        const extra = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        if (extra > 0) problems.push(`${label}: the page scrolls sideways by ${extra} px`);
        if (theme === 'day' && width === 1440) await regionsAndKeys(page, label);
        await page.close();
      }
      await context.close();
    }
  }
  return opened;
}

/**
 * The main regions are present, and Tab, from the top, reaches every visible focusable
 * element (roving groups count as their one tab stop) before it comes back round.
 * @param {Page} page
 * @param {string} label
 */
async function regionsAndKeys(page, label) {
  const missing = await page.evaluate(() => {
    const has = {
      'title block': '.title-block',
      toolbar: '[role="group"][aria-label="View and filters"]',
      score: 'section[aria-label="Potential change impact"]',
      findings: '#explorer-findings',
      'test impact': 'section[aria-label="Test impact"]',
      limits: '.cautions, [aria-labelledby] .cautions, section.cautions',
      'plot, list or no-Python message': '.main svg[role], .main [role="grid"], .main .no-python',
    };
    return Object.entries(has)
      .filter(([, selector]) => !document.querySelector(selector))
      .map(([name]) => name);
  });
  for (const name of missing) problems.push(`${label}: no ${name}`);
  const total = await page.evaluate(() => {
    const focusable = [
      ...document.querySelectorAll(
        'a[href], button:not([disabled]), input:not([disabled]), select, textarea, summary, [tabindex]',
      ),
    ].filter((el) =>
      el instanceof HTMLElement || el instanceof SVGElement
        ? /** @type {HTMLElement} */ (el).tabIndex >= 0 &&
          el.checkVisibility({ visibilityProperty: true }) &&
          !el.closest('[inert], [aria-hidden="true"]')
        : false,
    );
    focusable.forEach((el, i) => el.setAttribute('data-smoke', String(i)));
    return focusable.length;
  });
  /** @type {Set<string>} */
  const reached = new Set();
  await page.locator('body').focus();
  for (let i = 0; i < total * 2 + 10; i++) {
    await page.keyboard.press('Tab');
    const at = await page.evaluate(() => document.activeElement?.getAttribute('data-smoke'));
    if (at === null || at === undefined) {
      if (reached.size > 0) break; // back round, out of the page
      continue;
    }
    if (reached.has(at)) break;
    reached.add(at);
  }
  if (reached.size < total) {
    const names = await page.evaluate(
      (seen) => {
        return [...document.querySelectorAll('[data-smoke]')]
          .filter((el) => !seen.includes(el.getAttribute('data-smoke') ?? ''))
          .slice(0, 5)
          .map(
            (el) =>
              `${el.tagName.toLowerCase()} "${(el.getAttribute('aria-label') ?? el.textContent ?? '').trim().slice(0, 40)}"`,
          );
      },
      [...reached],
    );
    problems.push(
      `${label}: Tab reached ${reached.size} of ${total} controls; not: ${names.join(', ')}`,
    );
  }
}

/**
 * The site (C11): every page at each width in Day and Night from the production build, served
 * under its Pages base; then each page once at 1440 with JavaScript off, which must still show
 * its heading and must not show the theme switch.
 * @param {Browser} browser
 * @returns {Promise<Shot[]>}
 */
async function siteShots(browser) {
  console.log('shots: building the site (production)');
  const built = spawnSync(process.execPath, [join(WEB, 'scripts', 'astro.mjs'), 'build'], {
    stdio: ['ignore', 'ignore', 'inherit'],
  });
  if (built.status !== 0) {
    problems.push('site: astro build failed');
    return [];
  }
  const { server, origin } = await serve(SITE, SITE_BASE);
  /** @type {Shot[]} */
  const shots = [];
  try {
    for (const theme of THEMES) {
      for (const width of WIDTHS) {
        const context = await browser.newContext({
          viewport: { width, height: 900 },
          deviceScaleFactor: 1,
          colorScheme: theme === 'night' ? 'dark' : 'light',
          reducedMotion: 'reduce',
          serviceWorkers: 'block',
        });
        for (const [id, path] of Object.entries(sitePages())) {
          const name = `site-${id}-${theme}-${width}`;
          shots.push(await sitePage(context, origin, path, name));
        }
        await context.close();
      }
    }
    await demoSmoke(browser, origin);
    const off = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      javaScriptEnabled: false,
      reducedMotion: 'reduce',
    });
    for (const [id, path] of Object.entries(sitePages())) {
      const name = `site-${id}-nojs-1440`;
      shots.push(await sitePage(off, origin, path, name));
      const page = await off.newPage();
      await page.goto(`${origin}${SITE_BASE}${path}`);
      const seen = await page.evaluate(() => ({
        heading: document.querySelector('h1')?.textContent?.trim() ?? '',
        switchShown: [...document.querySelectorAll('.theme-switch')].some(
          (el) => getComputedStyle(el).display !== 'none',
        ),
      }));
      if (!seen.heading) problems.push(`${name}: no heading without JavaScript`);
      if (seen.switchShown) problems.push(`${name}: the theme switch shows without JavaScript`);
      await page.close();
    }
    await off.close();
  } finally {
    server.close();
  }
  return shots;
}

/**
 * The explorer's smoke test inside the site (C11.3): every demo sample page at each width in
 * both themes, watched for console output, page errors and outside requests; the explorer
 * must mount from the page's data block (its title block), never the error state, with no
 * sideways scroll. At 1440 Day the main regions and the full Tab walk are checked too, with
 * the site's own header, switcher and comment on the same page.
 * @param {Browser} browser
 * @param {string} origin
 */
async function demoSmoke(browser, origin) {
  for (const theme of THEMES) {
    for (const width of WIDTHS) {
      const context = await browser.newContext({
        viewport: { width, height: 900 },
        deviceScaleFactor: 1,
        colorScheme: theme === 'night' ? 'dark' : 'light',
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
      });
      for (const path of DEMO_PAGES) {
        const label = `demo-smoke-${path.replace(/\W+/g, '-')}${theme}-${width}`;
        const page = await context.newPage();
        watch(page, origin, label);
        await page.goto(`${origin}${SITE_BASE}${path}`);
        try {
          await page.waitForSelector('.explorer .title-block', { timeout: 15_000 });
        } catch {
          problems.push(`${label}: the explorer did not mount`);
          await page.close();
          continue;
        }
        await page.evaluate(() => document.fonts.ready);
        const state = await page.evaluate(() => document.querySelector('.page-state') !== null);
        if (state) problems.push(`${label}: the explorer shows a page state, not the report`);
        const extra = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        if (extra > 0) problems.push(`${label}: the page scrolls sideways by ${extra} px`);
        if (theme === 'day' && width === 1440) await regionsAndKeys(page, label);
        await page.close();
      }
      await context.close();
    }
  }
}

/**
 * One site page: watched, fonts loaded, no sideways scroll, a full-page shot.
 * @param {BrowserContext} context
 * @param {string} origin
 * @param {string} path
 * @param {string} name
 * @returns {Promise<Shot>}
 */
async function sitePage(context, origin, path, name) {
  const page = await context.newPage();
  watch(page, origin, name);
  // GitHub Pages answers a missing address with 404.html and status 404; so does this server
  // for /404.html itself, which is a real file here.
  await page.goto(`${origin}${SITE_BASE}${path}`);
  // A demo page is shot once its explorer island has mounted; without JavaScript it never does.
  if (
    path.startsWith('/demo/') &&
    (await page.evaluate(() => 'js' in document.documentElement.dataset))
  )
    await page.waitForSelector('.explorer .title-block', { timeout: 15_000 });
  await page.evaluate(() => document.fonts.ready);
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  if (extra > 0) problems.push(`${name}: the page scrolls sideways by ${extra} px`);
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true, animations: 'disabled' });
  await page.close();
  return { name, file: `${name}.png` };
}

async function main() {
  console.log('shots: building the lab (development mode)');
  await build({ configFile: join(WEB, 'vite.lab.config.ts'), logLevel: 'warn' });
  rmSync(OUT, { recursive: true, force: true });
  mkdirSync(OUT, { recursive: true });

  const { server, origin } = await serve(LAB);
  /** @type {Browser} */
  let browser;
  try {
    browser = await chromium.launch({ channel: 'chrome' });
  } catch (error) {
    server.close();
    const reason = error instanceof Error ? error.message : String(error);
    console.error(`shots FAIL: Google Chrome is needed (channel "chrome"): ${reason}`);
    process.exit(2);
  }
  const chrome = `Chrome ${browser.version()}`;
  console.log(`shots: ${chrome}, ${origin}`);

  const probe = await browser.newPage();
  await probe.goto(`${origin}/index.html`);
  /** @type {string[]} */
  const listed = await probe.evaluate(() => Reflect.get(window, '__labPages'));
  const pages = listed.filter((p) => !only || p === only);
  await probe.close();

  /** @type {Shot[]} */
  const shots = [];
  for (const theme of THEMES) {
    for (const width of WIDTHS) {
      const context = await browser.newContext({
        viewport: { width, height: 900 },
        deviceScaleFactor: 1,
        colorScheme: theme === 'night' ? 'dark' : 'light',
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
      });
      await context.addInitScript(() => {
        document.addEventListener('securitypolicyviolation', (e) =>
          console.error(`CSP violation: ${e.violatedDirective} ${e.blockedURI}`),
        );
      });
      for (const id of pages) {
        const name = `lab-${id}-${theme}-${width}`;
        const page = await context.newPage();
        watch(page, origin, name);
        await page.goto(`${origin}/index.html?page=${id}&bare=1&theme=${theme}`);
        await page.evaluate(() => document.fonts.ready);
        if (id === 'states') await forceStates(context, page, name);
        // design-review 8: no horizontal scroll at any width.
        const extra = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        if (extra > 0) problems.push(`${name}: the page scrolls sideways by ${extra} px`);
        await page.screenshot({
          path: join(OUT, `${name}.png`),
          fullPage: true,
          animations: 'disabled',
        });
        shots.push({ name, file: `${name}.png` });
        await page.close();
      }
      await context.close();
    }
  }

  /** @type {string[]} */
  const samples = await (async () => {
    const page = await browser.newPage();
    await page.goto(`${origin}/index.html`);
    const names = await page.evaluate(() => Reflect.get(window, '__labSamples'));
    await page.close();
    return names;
  })();
  const smoked = !only || only === 'explorer' ? await smoke(browser, origin, samples) : 0;
  if (!only || only === 'site') shots.push(...(await siteShots(browser)));

  /** @type {Record<string, string | null>} */
  const contracts = {};
  if (!only || only === 'motion') {
    contracts['reduce'] = await contract(browser, origin, 'reduce');
    contracts['no-preference'] = await contract(browser, origin, 'no-preference');
  }

  writeFileSync(
    join(OUT, 'contact-sheet.html'),
    contactSheet(shots, chrome, (s) => s.file),
  );
  const viewer = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const inline = (/** @type {Shot} */ s) =>
    `data:image/png;base64,${readFileSync(join(OUT, s.file)).toString('base64')}`;
  await viewer.setContent(contactSheet(shots, chrome, inline));
  await viewer.screenshot({ path: join(OUT, 'contact-sheet.png'), fullPage: true });
  const manifest = {
    chrome,
    playwright: PLAYWRIGHT,
    reducedMotion: 'reduce',
    contracts,
    shots: shots.map((s) => s.file),
  };
  writeFileSync(join(OUT, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
  await browser.close();
  server.close();

  if (problems.length) {
    console.error(`shots FAIL: ${problems.length} problem(s)`);
    for (const p of problems) console.error(`  ${p}`);
    process.exit(1);
  }
  const summary = `${shots.length} shots, smoke ${samples.length} samples on ${smoked} pages, contract ${JSON.stringify(contracts)}`;
  console.log(`shots OK: ${summary}, design/shots/contact-sheet.png`);
}

await main();
