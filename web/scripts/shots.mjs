// `python tools/dev.py shots` (ADR-0041): screenshots of every lab page, later every explorer
// and site screen, at 1440, 1024 and 390 px in Day and Night with reduced motion on, into
// design/shots/ (git-ignored) with a contact sheet. Fails on any console error or warning, page
// error, CSP violation, sideways scroll, or request outside the harness's own server.
// Usage: node scripts/shots.mjs [--only <page> | explorer | site | narrative | film | motion]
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

/** The sounding's frames (C12.2): milliseconds into the sequence, pinned, not timed. */
const SOUNDING_FRAMES = [0, 60, 120, 180, 240, 300, 360, 420, 480];
const SOUNDING_SAMPLES = ['chain', 'large-synthetic-2000'];
/** What the sequencer may move (MOTION.md); the rest of a keyframe is timing. */
const MOVABLE = new Set(['opacity', 'transform', 'strokeDashoffset']);
const TIMING = new Set(['offset', 'computedOffset', 'easing', 'composite']);

/**
 * The sounding in Chrome with motion on (ADR-0048, MOTION_PLAN row 1), on a small and the
 * 2,000-module sample. With playback held, each frame is pinned by time and shot into
 * design/shots/frames/. Checks: only opacity, transform and stroke-dashoffset move; ring k starts
 * after ring k-1 and the whole lasts 480 ms; a key press and a click on a module skip it to the
 * same sheet as finishing; nothing is left animating; no long animation frame over 50 ms after
 * it starts. Then the selected and ring-focused sheets (the C10 shots follow-up).
 * @param {Browser} browser
 * @param {string} origin
 * @returns {Promise<Shot[]>}
 */
async function soundingFrames(browser, origin) {
  /** @type {Shot[]} */
  const shots = [];
  mkdirSync(join(OUT, 'frames'), { recursive: true });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    reducedMotion: 'no-preference',
  });
  await context.addInitScript(() => {
    // Held: the engine creates its animations and asks them to play; they wait to be pinned.
    const play = Animation.prototype.play;
    Animation.prototype.play = function () {
      if (Reflect.get(window, '__soundStart') === undefined) {
        Reflect.set(window, '__soundStart', performance.now());
      }
      if (Reflect.get(window, '__hold')) return;
      play.call(this);
    };
    /** @type {PerformanceEntry[]} */
    const long = [];
    Reflect.set(window, '__long', long);
    new PerformanceObserver((list) => long.push(...list.getEntries())).observe({
      type: 'long-animation-frame',
      buffered: true,
    });
  });
  const open = async (/** @type {string} */ sample, /** @type {boolean} */ hold) => {
    const page = await context.newPage();
    watch(page, origin, `sounding ${sample}`);
    if (hold) await page.addInitScript(() => Reflect.set(window, '__hold', true));
    await page.goto(`${origin}/index.html?page=explorer&bare=1&theme=day&sample=${sample}`);
    await page.waitForSelector('svg.plot');
    return page;
  };
  /** The sheet with the per-instance id taken out. */
  const sheet = (/** @type {Page} */ page) =>
    page.evaluate(() => {
      const svg = /** @type {SVGSVGElement} */ (document.querySelector('svg.plot'));
      const id = (svg.getAttribute('aria-labelledby') ?? '').replace(/-title$/, '');
      return svg.outerHTML.replaceAll(id, 'ID');
    });
  const settled = (/** @type {Page} */ page) =>
    page.evaluate(() => ({
      // The sounding's own targets only: a click also starts the course line (C12.3).
      animating: document.getAnimations().filter((a) => {
        const t = a.effect instanceof KeyframeEffect ? a.effect.target : null;
        return t?.hasAttribute('data-sound');
      }).length,
      hidden: [...document.querySelectorAll('[data-sound]')].filter(
        (el) => getComputedStyle(el).opacity !== '1',
      ).length,
    }));

  for (const sample of SOUNDING_SAMPLES) {
    const label = `sounding ${sample}`;
    const held = await open(sample, true);
    const timing = await held.evaluate(
      ({ movable, timing }) => {
        const animations = document.getAnimations().filter((a) => {
          const t = a.effect instanceof KeyframeEffect ? a.effect.target : null;
          return t?.hasAttribute('data-sound');
        });
        const keys = new Set();
        const starts = new Map();
        let end = 0;
        for (const a of animations) {
          const effect = /** @type {KeyframeEffect} */ (a.effect);
          for (const k of effect.getKeyframes()) for (const key of Object.keys(k)) keys.add(key);
          const t = effect.getTiming();
          const ring = Number(/** @type {Element} */ (effect.target).getAttribute('data-sound'));
          starts.set(ring, Number(t.delay));
          end = Math.max(end, Number(t.delay) + Number(t.duration));
        }
        const order = [...starts].sort(([a], [b]) => a - b).map(([, start]) => start);
        return {
          count: animations.length,
          bad: [...keys].filter((k) => !movable.includes(k) && !timing.includes(k)),
          increasing: order.every((s, i) => i === 0 || s > order[i - 1]),
          end,
        };
      },
      { movable: [...MOVABLE], timing: [...TIMING] },
    );
    if (timing.count === 0) problems.push(`${label}: no sounding animation`);
    if (timing.bad.length) problems.push(`${label}: animates ${timing.bad.join(', ')}`);
    if (!timing.increasing) problems.push(`${label}: rings do not start in hop order`);
    if (timing.end !== 480) problems.push(`${label}: lasts ${timing.end} ms, not 480`);
    for (const ms of SOUNDING_FRAMES) {
      await held.evaluate((t) => {
        for (const a of document.getAnimations()) {
          a.pause();
          a.currentTime = t;
        }
      }, ms);
      const name = `frames/sounding-${sample}-${String(ms).padStart(3, '0')}`;
      await held.locator('svg.plot').screenshot({ path: join(OUT, `${name}.png`) });
      shots.push({ name, file: `${name}.png` });
    }
    // Skip by a key, then by a click on a module: both end on the finished sheet.
    await held.keyboard.press('Shift');
    await held.waitForTimeout(50);
    const keyed = await settled(held);
    const skippedSheet = await sheet(held);
    const natural = await open(sample, false);
    await natural.waitForTimeout(900);
    const finished = await settled(natural);
    const finishedSheet = await sheet(natural);
    const longest = await natural.evaluate(() => {
      const start = Number(Reflect.get(window, '__soundStart') ?? 0);
      /** @type {PerformanceEntry[]} */
      const entries = Reflect.get(window, '__long');
      return Math.max(0, ...entries.filter((e) => e.startTime > start).map((e) => e.duration));
    });
    const clicked = await open(sample, true);
    // Aggregate hit circles overlap on the 2,000 plot (C10 follow-up): the top one takes it.
    // The first ring-1 module a click can reach: a stop under a ring label (a sector at north on
    // the 2,000 plot, CRITIQUE-2 #8) would pin the ring instead, which cross-fades its bands.
    const reachable = await clicked.evaluate(() =>
      [...document.querySelectorAll('svg.plot [data-sound="1"] .stop')].findIndex((stop) => {
        const hit = stop.querySelector('.hit') ?? stop;
        const r = hit.getBoundingClientRect();
        const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return top !== null && stop.contains(top);
      }),
    );
    await clicked
      .locator('svg.plot [data-sound="1"] .stop')
      .nth(Math.max(0, reachable))
      .click({ force: true });
    const afterClick = await settled(clicked);
    /** @type {[string, { animating: number, hidden: number }][]} */
    const ends = [
      ['a key', keyed],
      ['finishing', finished],
      ['a click', afterClick],
    ];
    for (const [how, state] of ends) {
      if (state.animating || state.hidden) {
        problems.push(
          `${label}: after ${how}, ${state.animating} animating, ${state.hidden} hidden`,
        );
      }
    }
    if (skippedSheet !== finishedSheet) problems.push(`${label}: skipping ends on another sheet`);
    if (longest > 50) problems.push(`${label}: a ${Math.round(longest)} ms frame after it started`);
    console.log(
      `shots: ${label}: ${timing.count} animations, longest frame after start ${Math.round(longest)} ms`,
    );
    if (sample === 'chain') {
      // The selected sheet (its course line) and a focused ring, shot calm.
      const name = 'frames/explorer-chain-selected';
      await clicked.locator('svg.plot').screenshot({ path: join(OUT, `${name}.png`) });
      shots.push({ name, file: `${name}.png` });
      await clicked.keyboard.press('Escape');
      await clicked.locator('svg.plot .ring-stop').first().click();
      await clicked.waitForTimeout(250); // the bands' cross-fade (ring-focus, C12.4c)
      const ring = 'frames/explorer-chain-ring-focus';
      await clicked.locator('svg.plot').screenshot({ path: join(OUT, `${ring}.png`) });
      shots.push({ name: ring, file: `${ring}.png` });
    }
    for (const page of [held, natural, clicked]) await page.close();
  }
  await context.close();
  return shots;
}

/**
 * The score assembling in Chrome (C12.4a): held, then pinned frames of the side column's
 * scale; only opacity and transform move, it ends within 700 ms, and once released it settles
 * with nothing animating and every fill whole.
 * @param {Browser} browser
 * @param {string} origin
 * @returns {Promise<Shot[]>}
 */
async function scoreFrames(browser, origin) {
  /** @type {Shot[]} */
  const shots = [];
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    reducedMotion: 'no-preference',
  });
  await context.addInitScript(() => {
    const play = Animation.prototype.play;
    Animation.prototype.play = function () {
      if (Reflect.get(window, '__hold')) return;
      play.call(this);
    };
    Reflect.set(window, '__hold', true);
  });
  const page = await context.newPage();
  const label = 'score chain';
  watch(page, origin, label);
  await page.goto(`${origin}/index.html?page=explorer&bare=1&theme=day&sample=chain`);
  await page.waitForSelector('.score .scale');
  const timing = await page.evaluate(() => {
    const live = document.getAnimations().filter((a) => {
      const t = a.effect instanceof KeyframeEffect ? a.effect.target : null;
      return t?.closest('.score .bar');
    });
    const keys = new Set();
    let end = 0;
    for (const a of live) {
      const effect = /** @type {KeyframeEffect} */ (a.effect);
      for (const k of effect.getKeyframes()) for (const key of Object.keys(k)) keys.add(key);
      const t = effect.getTiming();
      end = Math.max(end, Number(t.delay) + Number(t.duration));
    }
    return { count: live.length, keys: [...keys].map(String), end };
  });
  const allowed = ['offset', 'computedOffset', 'easing', 'composite', 'opacity', 'transform'];
  const bad = timing.keys.filter((k) => !allowed.includes(k));
  if (timing.count === 0) problems.push(`${label}: nothing assembles`);
  if (bad.length) problems.push(`${label}: animates ${bad.join(', ')}`);
  if (timing.end >= 700) problems.push(`${label}: lasts ${timing.end} ms`);
  for (const ms of [0, 60, 120, 170, 250, 370]) {
    await page.evaluate((t) => {
      for (const a of document.getAnimations()) {
        a.pause();
        a.currentTime = t;
      }
    }, ms);
    const name = `frames/score-chain-${String(ms).padStart(3, '0')}`;
    await page
      .locator('.score')
      .first()
      .screenshot({ path: join(OUT, `${name}.png`) });
    shots.push({ name, file: `${name}.png` });
  }
  await page.evaluate(() => {
    Reflect.set(window, '__hold', false);
    for (const a of document.getAnimations()) a.play();
  });
  await page.waitForTimeout(900);
  const settled = await page.evaluate(() => ({
    animating: document.getAnimations().length,
    hidden: [...document.querySelectorAll('.score .fill, .score .label, .score .marker')].filter(
      (el) => getComputedStyle(el).opacity !== '1' || getComputedStyle(el).transform !== 'none',
    ).length,
  }));
  if (settled.animating || settled.hidden) {
    problems.push(
      `${label}: settled with ${settled.animating} animating, ${settled.hidden} not whole`,
    );
  }
  console.log(`shots: ${label}: ${timing.count} animations over ${timing.end} ms`);
  await context.close();
  return shots;
}

/** The course line's samples: two confirmed legs, one dashed leg, five legs. */
const COURSE_CASES = [
  { sample: 'chain', path: 'src/main.py', other: 'src/users.py' },
  { sample: 'conditional-imports', path: 'src/users/user_000.py', other: 'src/mid.py' },
  { sample: 'large-synthetic-150', path: 'pkg0/mod84.py', other: null },
];

/**
 * The course line in Chrome with motion on (C12.3, storyboard 2 as ADR-0048 amends it). Held
 * frames are pinned by time into design/shots/frames/. Checks: only the masks' dash offset and
 * opacity move; no leg's dash pattern changes while it draws; legs start in path order within
 * 500 ms; a second click mid-draw and a deselect mid-draw leave no animation or extra leg
 * behind; arrow keys and Enter draw nothing by motion; no long animation frame. Then the Key
 * popover shot (the C10 shots follow-up).
 * @param {Browser} browser
 * @param {string} origin
 * @returns {Promise<Shot[]>}
 */
async function courseFrames(browser, origin) {
  /** @type {Shot[]} */
  const shots = [];
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    reducedMotion: 'no-preference',
  });
  await context.addInitScript(() => {
    const play = Animation.prototype.play;
    Animation.prototype.play = function () {
      if (Reflect.get(window, '__hold')) return;
      play.call(this);
    };
    /** @type {PerformanceEntry[]} */
    const long = [];
    Reflect.set(window, '__long', long);
    new PerformanceObserver((list) => long.push(...list.getEntries())).observe({
      type: 'long-animation-frame',
      buffered: true,
    });
  });
  const open = async (/** @type {string} */ sample) => {
    const page = await context.newPage();
    watch(page, origin, `course ${sample}`);
    await page.goto(`${origin}/index.html?page=explorer&bare=1&theme=day&sample=${sample}`);
    await page.waitForSelector('svg.plot');
    await page.waitForTimeout(700); // the sounding ends
    return page;
  };
  const motion = (/** @type {Page} */ page) =>
    page.evaluate(() => {
      const live = document.getAnimations().filter((a) => {
        const t = a.effect instanceof KeyframeEffect ? a.effect.target : null;
        return t?.closest('[data-leg-reveal], [data-leg-detail], [data-leg-row], .select-ring');
      });
      const keys = new Set();
      /** @type {number[]} */
      const starts = [];
      let end = 0;
      for (const a of live) {
        const effect = /** @type {KeyframeEffect} */ (a.effect);
        // Only the inspector's rows may rise (C12.7 review); nothing on the plot moves.
        const row = effect.target?.hasAttribute('data-leg-row') ?? false;
        for (const k of effect.getKeyframes())
          for (const key of Object.keys(k)) if (!(row && key === 'transform')) keys.add(key);
        const t = effect.getTiming();
        end = Math.max(end, Number(t.delay) + Number(t.duration));
        if (effect.target?.hasAttribute('data-leg-reveal')) starts.push(Number(t.delay));
      }
      return {
        count: live.length,
        keys: [...keys],
        increasing: starts.every((s, i) => i === 0 || s > (starts[i - 1] ?? -1)),
        end,
        legs: document.querySelectorAll('svg.plot [data-leg-reveal]').length,
        patterns: [...document.querySelectorAll('svg.plot line.leg')].map(
          (l) => `${l.getAttribute('stroke-dasharray')}`,
        ),
      };
    });
  const pin = (/** @type {Page} */ page, /** @type {number} */ ms) =>
    page.evaluate((t) => {
      for (const a of document.getAnimations()) {
        a.pause();
        a.currentTime = t;
      }
    }, ms);

  for (const { sample, path, other } of COURSE_CASES) {
    const label = `course ${sample}`;
    const page = await open(sample);
    const mark = page.locator(`svg.plot [data-path="${path}"]`);
    // Arrow keys move focus and draw nothing; Enter selects with the line at once.
    await page.locator('svg.plot [tabindex="0"]').focus();
    await page.keyboard.press('ArrowUp');
    await page.keyboard.press('ArrowRight');
    const keyed = await motion(page);
    if (keyed.count || keyed.legs) problems.push(`${label}: arrow keys drew ${keyed.legs} legs`);
    await page.keyboard.press('Escape');

    await page.evaluate(() => {
      Reflect.set(window, '__hold', true);
      Reflect.set(window, '__clickAt', performance.now());
    });
    await mark.click({ force: true });
    await page.waitForTimeout(50);
    const held = await motion(page);
    const allowed = [
      'offset',
      'computedOffset',
      'easing',
      'composite',
      'opacity',
      'strokeDashoffset',
    ];
    const bad = held.keys.filter((k) => !allowed.includes(String(k)));
    if (held.count === 0) problems.push(`${label}: a click drew nothing`);
    if (bad.length) problems.push(`${label}: animates ${bad.join(', ')}`);
    if (!held.increasing) problems.push(`${label}: legs do not start in path order`);
    if (held.end > 500) problems.push(`${label}: lasts ${held.end} ms, over 500`);
    for (const ms of [0, 45, 90, 135, 180, 270, 360, 450]) {
      if (ms > held.end + 45) break;
      await pin(page, ms);
      const during = await motion(page);
      if (during.patterns.join() !== held.patterns.join()) {
        problems.push(`${label}: a leg's dash pattern changed at ${ms} ms`);
      }
      const name = `frames/course-${sample}-${String(ms).padStart(3, '0')}`;
      await page.locator('svg.plot').screenshot({ path: join(OUT, `${name}.png`) });
      shots.push({ name, file: `${name}.png` });
    }
    // Mid-draw: another module takes over, then a pointer deselect plays back; both settle.
    await pin(page, Math.round(held.end / 2));
    await page.evaluate(() => Reflect.set(window, '__hold', false));
    if (other) {
      await page.locator(`svg.plot [data-path="${other}"]`).click({ force: true });
      await page.waitForTimeout(40);
    }
    await page.getByRole('button', { name: 'Clear the selection' }).first().click();
    await page.waitForTimeout(600);
    const settled = await motion(page);
    if (settled.count || settled.legs) {
      problems.push(`${label}: after deselect, ${settled.count} animating, ${settled.legs} legs`);
    }
    // Frames from the first click on: the draw, the take-over and the play-back.
    const longest = await page.evaluate(() => {
      const from = Number(Reflect.get(window, '__clickAt') ?? 0);
      /** @type {PerformanceEntry[]} */
      const entries = Reflect.get(window, '__long');
      return Math.max(0, ...entries.filter((e) => e.startTime > from).map((e) => e.duration));
    });
    if (longest > 50) problems.push(`${label}: a ${Math.round(longest)} ms frame while it moved`);
    console.log(
      `shots: ${label}: ${held.count} animations over ${held.end} ms, longest frame ${Math.round(longest)} ms`,
    );
    if (sample === 'chain') {
      await page.getByRole('button', { name: 'Key' }).click();
      const name = 'frames/explorer-chain-key-popover';
      await page.screenshot({ path: join(OUT, `${name}.png`) });
      shots.push({ name, file: `${name}.png` });
    }
    await page.close();
  }
  await context.close();
  return shots;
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
      'related tests': 'section[aria-label="Related tests"]',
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

/** Pixels two PNGs of one size differ by (any channel by more than 24 of 255), read in Chrome.
 * @param {Browser} browser @param {Buffer} a @param {Buffer} b */
async function pixelDiff(browser, a, b) {
  const page = await browser.newPage();
  const result = await page.evaluate(
    async ([x64, y64]) => {
      const load = async (/** @type {string} */ b64) => {
        const img = new Image();
        img.src = `data:image/png;base64,${b64}`;
        await img.decode();
        return img;
      };
      const [x, y] = await Promise.all([load(x64 ?? ''), load(y64 ?? '')]);
      if (x.width !== y.width || x.height !== y.height) return { total: 0, off: -1 };
      const canvas = new OffscreenCanvas(x.width, x.height);
      const g = /** @type {OffscreenCanvasRenderingContext2D} */ (canvas.getContext('2d'));
      g.drawImage(x, 0, 0);
      const p = g.getImageData(0, 0, x.width, x.height).data;
      g.clearRect(0, 0, x.width, x.height);
      g.drawImage(y, 0, 0);
      const q = g.getImageData(0, 0, x.width, x.height).data;
      let off = 0;
      for (let i = 0; i < p.length; i += 4) {
        if ([0, 1, 2].some((c) => Math.abs((p[i + c] ?? 0) - (q[i + c] ?? 0)) > 24)) off++;
      }
      return { total: p.length / 4, off };
    },
    [a.toString('base64'), b.toString('base64')],
  );
  await page.close();
  return result;
}

/** Scrolls so step `i`'s shown plot is centred in the viewport (0, 50 and 100 % of the
 *  narrative), waits for frames, and returns the plot's box in the viewport.
 * @param {Page} page @param {number} i */
async function centreStep(page, i) {
  return page.evaluate(async (i) => {
    const drawing = () =>
      [...([...document.querySelectorAll('.step .plot-figure')][i]?.children ?? [])].find(
        (d) => d.classList.contains('drawing') && d.getBoundingClientRect().height > 0,
      );
    const before = drawing()?.getBoundingClientRect();
    if (!before) return null;
    window.scrollTo(0, window.scrollY + before.top + before.height / 2 - window.innerHeight / 2);
    for (let k = 0; k < 3; k++) await new Promise((r) => requestAnimationFrame(r));
    const r = /** @type {Element} */ (drawing()).getBoundingClientRect();
    return { x: r.left, y: r.top, width: r.width, height: r.height };
  }, i);
}

/** The narrative's progress as the page reports it, and as its plots' centres give it now. */
const NARRATIVE_STATE = () => {
  const mid = (/** @type {Element} */ el) => {
    const d = [...el.children].find(
      (x) => x.classList.contains('drawing') && x.getBoundingClientRect().height > 0,
    );
    const r = d ? d.getBoundingClientRect() : { top: 0, height: 0 };
    return r.top + r.height / 2;
  };
  const [a = 0, b = 0, c = 0] = [...document.querySelectorAll('.step .plot-figure')].map(mid);
  const y = window.innerHeight / 2;
  const expected =
    y <= a ? 0 : y >= c ? 1 : y < b ? (0.5 * (y - a)) / (b - a) : 0.5 + (0.5 * (y - b)) / (c - b);
  return {
    scrubbing: document.querySelector('.narrative')?.classList.contains('scrubbing') ?? false,
    reported: Number(document.querySelector('.narrative .track')?.getAttribute('data-progress')),
    expected,
    hidden: [...document.querySelectorAll('.step .drawing')].some(
      (d) => getComputedStyle(d).opacity !== '1',
    ),
  };
};

const NARRATIVE_CHUNK = /\/narrative\.[\w-]+\.js$/;

/**
 * The home page's narrative (C12.5, ADR-0051). With motion, at 1440 (wide plot) and 1024
 * (narrow): at 0, 50 and 100 % (each step's plot centred) the stage matches that step's static
 * plot pixel for pixel; scrolling back rewinds to the same pixels; wheel scrolling fast and slow
 * and a jump by anchor leave the stage at the progress its position gives; no layout shift and
 * no long frame while scrolling. Then the fallbacks: reduced motion, JavaScript off, 390 px and
 * a viewport too short for the plot stay static (the narrative never loads); crossing 1280 px and
 * the height threshold mid-scroll keep the stage right, and nothing stays hidden.
 * @param {Browser} browser
 * @param {string} origin
 * @returns {Promise<Shot[]>}
 */
async function narrativeChecks(browser, origin) {
  /** @type {Shot[]} */
  const shots = [];
  mkdirSync(join(OUT, 'frames'), { recursive: true });
  const home = `${origin}${SITE_BASE}/`;
  /** @param {import('playwright-core').BrowserContextOptions} options */
  const open = async (options) => {
    const context = await browser.newContext({
      deviceScaleFactor: 1,
      serviceWorkers: 'block',
      ...options,
    });
    const page = await context.newPage();
    /** @type {string[]} */
    const requested = [];
    page.on('request', (r) => requested.push(r.url()));
    return { context, page, requested };
  };
  /** @param {Page} page */
  const settle = (page) =>
    page.evaluate(
      () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(0)))),
    );
  /** @param {Page} page @param {{ x: number, y: number, width: number, height: number }} clip */
  const shoot = (page, clip) => page.screenshot({ clip, animations: 'disabled' });

  for (const { width, height } of [
    { width: 1440, height: 900 },
    { width: 1024, height: 800 },
  ]) {
    const label = `narrative-${width}`;
    const motion = await open({ viewport: { width, height }, reducedMotion: 'no-preference' });
    const still = await open({ viewport: { width, height }, reducedMotion: 'reduce' });
    watch(motion.page, origin, label);
    watch(still.page, origin, `${label} (reduced)`);
    await motion.page.addInitScript(() => {
      const w = /** @type {Record<string, number>} */ (/** @type {unknown} */ (window));
      w['__shift'] = 0;
      w['__long'] = 0;
      new PerformanceObserver((l) => {
        for (const e of l.getEntries())
          w['__shift'] = (w['__shift'] ?? 0) + Reflect.get(e, 'value');
      }).observe({ type: 'layout-shift', buffered: true });
      new PerformanceObserver((l) => {
        for (const e of l.getEntries()) w['__long'] = Math.max(w['__long'] ?? 0, e.duration);
      }).observe({ type: 'long-animation-frame' });
    });
    for (const p of [motion.page, still.page]) {
      await p.goto(home);
      await p.evaluate(() => document.fonts.ready);
    }
    // From here on: the hero's font swap on load is not the narrative's.
    await motion.page.evaluate(() => {
      Reflect.set(window, '__shift', 0);
      Reflect.set(window, '__long', 0);
    });
    /** @type {Buffer[]} */
    const frames = [];
    for (const i of [0, 1, 2]) {
      await centreStep(motion.page, i);
      const box = await centreStep(motion.page, i);
      const fixed = await centreStep(still.page, i);
      const state = await motion.page.evaluate(NARRATIVE_STATE);
      if (!box || !fixed || !state.scrubbing) {
        problems.push(`${label}: the narrative did not run at step ${i + 1}`);
        continue;
      }
      if (Math.abs(state.reported - i / 2) > 0.002) {
        problems.push(`${label}: step ${i + 1} centred gives progress ${state.reported}`);
      }
      const shot = await shoot(motion.page, box);
      const truth = await shoot(still.page, fixed);
      frames.push(shot);
      const name = `narrative-${width}-${i * 50}`;
      writeFileSync(join(OUT, 'frames', `${name}.png`), shot);
      shots.push({ name, file: `frames/${name}.png` });
      const diff = await pixelDiff(browser, shot, truth);
      if (diff.off !== 0) {
        problems.push(
          `${label}: at ${i * 50} % the stage differs from step ${i + 1}'s plot by ${diff.off} of ${diff.total} px`,
        );
      }
      console.log(`shots: ${label}: ${i * 50} % against step ${i + 1}: ${diff.off} px differ`);
    }
    // Rewind: back to step 1 from step 3, the same pixels as on the way down.
    const back = await centreStep(motion.page, 0);
    if (back && frames[0]) {
      const diff = await pixelDiff(browser, await shoot(motion.page, back), frames[0]);
      if (diff.off !== 0) problems.push(`${label}: scrolling back left ${diff.off} px different`);
    }
    // Wheel scrolling, fast and slow, both ways: the stage follows the position, never time.
    // Long frames count from here: the step shots above stall frames while Chrome captures
    // them (seen in C12.7: 55-94 ms frames with no script, no rendering and no blocking time,
    // right at a screenshot, in some runs only), which is the harness, not the reader's scroll.
    await motion.page.evaluate(() => Reflect.set(window, '__long', 0));
    await motion.page.mouse.move(width / 2, height / 2);
    for (const [delta, steps, pause] of [
      [1200, 3, 0],
      [-60, 40, 16],
      [90, 30, 0],
      [-2400, 2, 0],
    ]) {
      for (let k = 0; k < (steps ?? 0); k++) {
        await motion.page.mouse.wheel(0, delta ?? 0);
        if (pause) await motion.page.waitForTimeout(pause);
      }
      await settle(motion.page);
      const s = await motion.page.evaluate(NARRATIVE_STATE);
      if (s.scrubbing && Math.abs(s.reported - s.expected) > 0.002) {
        problems.push(
          `${label}: after wheel ${delta}x${steps} progress ${s.reported}, position gives ${s.expected.toFixed(3)}`,
        );
      }
    }
    const [shift, longest] = await motion.page.evaluate(() => [
      Number(Reflect.get(window, '__shift')),
      Number(Reflect.get(window, '__long')),
    ]);
    if (shift !== 0) problems.push(`${label}: layout shift ${shift} while scrolling the narrative`);
    if ((longest ?? 0) > 50) {
      problems.push(`${label}: a ${Math.round(longest ?? 0)} ms frame while scrolling`);
    }
    const below = (/** @type {Page} */ p) =>
      p.evaluate(() => {
        window.scrollTo(0, 0);
        return document.querySelector('#install')?.getBoundingClientRect().top ?? 0;
      });
    if ((await below(motion.page)) !== (await below(still.page))) {
      problems.push(`${label}: the page below the narrative moved`);
    }
    console.log(
      `shots: ${label}: layout shift ${shift}, longest frame ${Math.round(longest ?? 0)} ms`,
    );
    // A jump by anchor lands at the progress its position gives.
    for (const anchor of ['#step-3', '#step-2', '#install']) {
      await motion.page.goto(`${home}${anchor}`);
      await motion.page.waitForTimeout(400);
      const s = await motion.page.evaluate(NARRATIVE_STATE);
      if (s.scrubbing && Math.abs(s.reported - s.expected) > 0.002) {
        problems.push(
          `${label}: after ${anchor} progress ${s.reported}, position gives ${s.expected.toFixed(3)}`,
        );
      }
    }
    // Reduced motion: the static steps, and the narrative never loads.
    const quiet = await still.page.evaluate(NARRATIVE_STATE);
    if (quiet.scrubbing || quiet.hidden)
      problems.push(`${label}: reduced motion is not the static page`);
    if (still.requested.some((u) => NARRATIVE_CHUNK.test(u))) {
      problems.push(`${label}: reduced motion loaded the narrative`);
    }
    await motion.context.close();
    await still.context.close();
  }

  /** @type {[string, import('playwright-core').BrowserContextOptions][]} */
  const fallbacks = [
    ['JavaScript off', { viewport: { width: 1440, height: 900 }, javaScriptEnabled: false }],
    ['390 px', { viewport: { width: 390, height: 844 } }],
    ['a short viewport', { viewport: { width: 1440, height: 560 } }],
  ];
  for (const [what, options] of fallbacks) {
    const { context, page, requested } = await open({ reducedMotion: 'no-preference', ...options });
    watch(page, origin, `narrative (${what})`);
    await page.goto(home);
    await page.evaluate(() => document.querySelector('#step-2')?.scrollIntoView());
    await page.waitForTimeout(300);
    const s = await page.evaluate(NARRATIVE_STATE);
    if (s.scrubbing || s.hidden) problems.push(`narrative (${what}): not the static page`);
    if (requested.some((u) => NARRATIVE_CHUNK.test(u)) && what !== 'a short viewport') {
      problems.push(`narrative (${what}): loaded the narrative`);
    }
    await context.close();
  }

  // Crossing 1280 px (the wide drawing to the narrow) and the height threshold mid-scroll.
  const moving = await open({
    viewport: { width: 1300, height: 900 },
    reducedMotion: 'no-preference',
  });
  const fixed = await open({ viewport: { width: 1279, height: 900 }, reducedMotion: 'reduce' });
  watch(moving.page, origin, 'narrative (resized)');
  for (const p of [moving.page, fixed.page]) {
    await p.goto(home);
    await p.evaluate(() => document.fonts.ready);
  }
  await centreStep(moving.page, 1);
  await moving.page.setViewportSize({ width: 1279, height: 900 });
  await centreStep(moving.page, 1);
  const box = await centreStep(moving.page, 1);
  const truth = await centreStep(fixed.page, 1);
  if (box && truth) {
    const diff = await pixelDiff(
      browser,
      await shoot(moving.page, box),
      await shoot(fixed.page, truth),
    );
    if (diff.off !== 0)
      problems.push(`narrative (1300 to 1279 px): the stage differs by ${diff.off} px`);
  }
  await moving.page.setViewportSize({ width: 1279, height: 380 });
  await moving.page.waitForTimeout(300);
  const short = await moving.page.evaluate(NARRATIVE_STATE);
  if (short.scrubbing || short.hidden)
    problems.push('narrative (900 to 380 px tall): did not fall back');
  await moving.page.setViewportSize({ width: 1279, height: 900 });
  await moving.page.waitForTimeout(300);
  await centreStep(moving.page, 2);
  const tall = await moving.page.evaluate(NARRATIVE_STATE);
  if (!tall.scrubbing || Math.abs(tall.reported - 1) > 0.002) {
    problems.push('narrative (380 to 900 px tall): did not come back at the right progress');
  }
  await moving.context.close();
  await fixed.context.close();
  return shots;
}

/**
 * The review film on the home page (C12.6a, ADR-0050). Under reduced motion only the still is in
 * the page and no film is requested; with motion the film arrives on screen and plays, stops off
 * screen and while the tab is hidden, and picks the compact film at 390 px and Night's film in
 * the dark scheme. Saves a shot of each case into design/shots/frames/.
 * @param {Browser} browser
 * @param {string} origin
 * @returns {Promise<Shot[]>}
 */
async function reviewFilmChecks(browser, origin) {
  /** @type {Shot[]} */
  const shots = [];
  const home = `${origin}${SITE_BASE}/`;
  /** @param {Page} page */
  const show = (page) =>
    page.evaluate(() =>
      document.querySelector('[data-review-film]')?.scrollIntoView({ block: 'center' }),
    );
  /** @param {Page} page */
  const state = (page) =>
    page.evaluate(() => {
      const figure = document.querySelector('[data-review-film]');
      const video = figure?.querySelector('video');
      const still = [...(figure?.querySelectorAll('img') ?? [])].find(
        (img) => img.classList.contains('still') && getComputedStyle(img).display !== 'none',
      );
      return {
        video: video
          ? { src: video.getAttribute('src'), paused: video.paused, time: video.currentTime }
          : null,
        playing: figure?.hasAttribute('data-playing') ?? false,
        still: still ? { src: still.getAttribute('src'), loaded: still.naturalWidth > 0 } : null,
      };
    });
  /** @param {string} label @param {import('playwright-core').BrowserContextOptions} options */
  const open = async (label, options) => {
    const context = await browser.newContext({
      deviceScaleFactor: 1,
      serviceWorkers: 'block',
      ...options,
    });
    const page = await context.newPage();
    /** @type {string[]} */
    const films = [];
    page.on('request', (r) => {
      if (r.url().endsWith('.webm')) films.push(r.url());
    });
    watch(page, origin, label);
    await page.goto(home);
    await show(page);
    return { context, page, films };
  };
  /** @param {Page} page @param {string} name */
  const shoot = async (page, name) => {
    const file = `frames/${name}.png`;
    await page
      .locator('[data-review-film]')
      .screenshot({ path: join(OUT, file), animations: 'disabled' });
    shots.push({ name, file });
  };

  // Reduced motion: the still alone, loaded, and no film requested.
  const still = await open('review-film (reduced)', {
    viewport: { width: 1440, height: 900 },
    reducedMotion: 'reduce',
  });
  await still.page.waitForTimeout(800);
  const quiet = await state(still.page);
  if (quiet.video) problems.push('review-film: a video is in the page under reduced motion');
  if (!quiet.still?.loaded)
    problems.push('review-film: the still did not load under reduced motion');
  if (still.films.length) problems.push('review-film: a film was requested under reduced motion');
  await shoot(still.page, 'review-film-reduced-1440');
  await still.context.close();

  // Motion: plays on screen, pauses off screen and while the tab is hidden.
  const moving = await open('review-film', {
    viewport: { width: 1440, height: 900 },
    reducedMotion: 'no-preference',
  });
  try {
    await moving.page.waitForSelector('[data-review-film][data-playing]', { timeout: 10_000 });
  } catch {
    problems.push('review-film: the film did not start on screen');
  }
  const first = await state(moving.page);
  await moving.page.waitForTimeout(1000);
  const later = await state(moving.page);
  if (!first.video || first.video.src !== `${SITE_BASE}/demos/review-day-wide.webm`)
    problems.push(`review-film: the film at 1440 Day is ${first.video?.src}`);
  if (!later.video || later.video.time <= (first.video?.time ?? 0))
    problems.push('review-film: the film does not advance while on screen');
  await shoot(moving.page, 'review-film-playing-1440');
  await moving.page.evaluate(() => window.scrollTo(0, 0));
  await moving.page.waitForTimeout(400);
  if (!(await state(moving.page)).video?.paused)
    problems.push('review-film: the film plays off screen');
  await show(moving.page);
  await moving.page.waitForTimeout(400);
  if ((await state(moving.page)).video?.paused)
    problems.push('review-film: the film did not resume on screen');
  await moving.page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await moving.page.waitForTimeout(200);
  if (!(await state(moving.page)).video?.paused)
    problems.push('review-film: the film plays in a hidden tab');
  await moving.context.close();

  // Width and theme pick the film.
  for (const [label, options, want] of /** @type {const} */ ([
    ['390 Day', { viewport: { width: 390, height: 844 } }, 'review-day-compact.webm'],
    [
      '1440 Night',
      { viewport: { width: 1440, height: 900 }, colorScheme: 'dark' },
      'review-night-wide.webm',
    ],
  ])) {
    const { context, page } = await open(`review-film (${label})`, {
      reducedMotion: 'no-preference',
      ...options,
    });
    try {
      await page.waitForSelector('[data-review-film][data-playing]', { timeout: 10_000 });
    } catch {
      problems.push(`review-film (${label}): the film did not start`);
    }
    const s = await state(page);
    if (!s.video?.src?.endsWith(want))
      problems.push(`review-film (${label}): film ${s.video?.src}, not ${want}`);
    await shoot(page, `review-film-${label.replace(' ', '-').toLowerCase()}`);
    await context.close();
  }
  console.log(
    `shots: review-film: ${problems.filter((p) => p.startsWith('review-film')).length} problem(s)`,
  );
  return shots;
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
    if (only === 'narrative') return await narrativeChecks(browser, origin);
    if (only === 'film') return await reviewFilmChecks(browser, origin);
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
    shots.push(...(await narrativeChecks(browser, origin)));
    shots.push(...(await reviewFilmChecks(browser, origin)));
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
  if (!only || only === 'site' || only === 'narrative' || only === 'film')
    shots.push(...(await siteShots(browser)));

  /** @type {Record<string, string | null>} */
  const contracts = {};
  if (!only || only === 'motion') {
    contracts['reduce'] = await contract(browser, origin, 'reduce');
    contracts['no-preference'] = await contract(browser, origin, 'no-preference');
    shots.push(...(await soundingFrames(browser, origin)));
    shots.push(...(await courseFrames(browser, origin)));
    shots.push(...(await scoreFrames(browser, origin)));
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
