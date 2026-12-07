// Films the review demo into the home page's media (C12.6a, ADR-0050). Development only:
//   node site/src/demos/film-review.mjs          (from web/; or `python tools/dev.py demos`)
// It builds the scene's film page with Vite, opens it in Chrome with Stageshow's virtual clock,
// steps the clock one frame at a time and pipes each frame, a JPEG at 2x (3x for the compact
// design), into Playwright's own ffmpeg, which encodes VP9 WebM. One loop per file, from the
// script's 'start' mark, past 'payoff', to its next 'start', so the video loops without a seam. The poster is
// the stage under reduced motion, which shows its poster state. Day and Night, wide and compact.
// Writes web/site/public/demos/ and its manifest (source hash, sizes); check-site reads both.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { homedir } from 'node:os';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { build } from 'vite';
import { demoSourceHash } from './source-hash.mjs';

const HERE = fileURLToPath(new URL('.', import.meta.url));
const WEB = fileURLToPath(new URL('../../../', import.meta.url));
const PAGE = join(WEB, 'dist', 'demos', 'review');
const OUT = join(WEB, 'site', 'public', 'demos');
const FPS = 30;
/** Stage frames per video frame: the virtual clock runs at 60 fps. */
const STEP = 60 / FPS;
/** Longest loop accepted, so a broken script cannot record forever. */
const MAX_FRAMES = FPS * 30;
const DESIGNS = [
  { layout: 'wide', width: 720, height: 420, scale: 2 },
  { layout: 'compact', width: 358, height: 590, scale: 3 },
];
const THEMES = ['day', 'night'];
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.woff2': 'font/woff2',
};

/** Playwright's bundled ffmpeg (VP9 only), the one encoder this machine is known to have. */
function ffmpegPath() {
  const root =
    process.env['PLAYWRIGHT_BROWSERS_PATH'] ?? join(homedir(), 'AppData', 'Local', 'ms-playwright');
  const dirs = existsSync(root) ? readdirSync(root).filter((d) => d.startsWith('ffmpeg-')) : [];
  for (const dir of dirs.sort().reverse()) {
    for (const exe of ['ffmpeg-win64.exe', 'ffmpeg-linux', 'ffmpeg-mac']) {
      const path = join(root, dir, exe);
      if (existsSync(path)) return path;
    }
  }
  throw new Error(`film: Playwright's ffmpeg was not found under ${root}`);
}

/** @param {string} root */
function serve(root) {
  const server = createServer((req, res) => {
    let path = decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname);
    if (path.endsWith('/')) path += 'index.html';
    const file = join(root, normalize(path));
    if (!file.startsWith(root + sep) || !existsSync(file) || !statSync(file).isFile()) {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, {
      'content-type':
        TYPES[/** @type {keyof TYPES} */ (extname(file))] ?? 'application/octet-stream',
    });
    res.end(readFileSync(file));
  });
  return new Promise((resolve) =>
    server.listen(0, '127.0.0.1', () => {
      const { port } = /** @type {import('node:net').AddressInfo} */ (server.address());
      resolve({ server, origin: `http://127.0.0.1:${port}` });
    }),
  );
}

/** One VP9 encode fed JPEG frames on stdin. @param {string} out */
function encoder(out) {
  const args = [
    '-y',
    '-loglevel',
    'error',
    '-f',
    'image2pipe',
    '-framerate',
    String(FPS),
    '-c:v',
    'mjpeg',
    '-i',
    'pipe:0',
    '-c:v',
    'libvpx-vp9',
    '-pix_fmt',
    'yuv420p',
    '-crf',
    '38',
    '-b:v',
    '0',
    '-deadline',
    'good',
    '-cpu-used',
    '2',
    '-threads',
    '1',
    '-an',
    out,
  ];
  const child = spawn(ffmpegPath(), args, { stdio: ['pipe', 'ignore', 'inherit'] });
  const done = new Promise((resolve, reject) =>
    child.on('close', (code) =>
      code === 0 ? resolve(undefined) : reject(new Error(`ffmpeg exited ${code}`)),
    ),
  );
  return { stdin: child.stdin, done };
}

/** @param {import('playwright-core').Page} page */
const markOf = (page) =>
  page.evaluate(() => document.querySelector('.ss-stage')?.getAttribute('data-mark') ?? '');
/** Steps the clock one frame at a time; the stage's measurements run between frames, as
 *  Stageshow's own playback does (flushLayout while layoutPending), or its script stalls.
 * @param {import('playwright-core').Page} page @param {number} frames */
const step = (page, frames) =>
  page.evaluate(async (n) => {
    const clock = Reflect.get(window, '__stageshow').clock;
    const place = async () => {
      for (let i = 0; clock.layoutPending && i < 8; i++) await clock.flushLayout();
    };
    for (let i = 0; i < n; i++) {
      await place();
      await clock.step(1);
    }
    await place();
  }, frames);

async function main() {
  await build({ configFile: join(HERE, 'vite.config.ts'), logLevel: 'warn' });
  mkdirSync(OUT, { recursive: true });
  const { server, origin } = /** @type {{ server: import('node:http').Server, origin: string }} */ (
    await serve(PAGE)
  );
  const browser = await chromium.launch({ channel: 'chrome' });
  /** @type {Record<string, number>} */
  const files = {};
  try {
    for (const theme of THEMES) {
      for (const d of DESIGNS) {
        const name = `review-${theme}-${d.layout}`;
        const viewport = { width: d.width, height: d.height };
        // The poster: reduced motion shows the stage's poster state, complete and still.
        const still = await browser.newContext({
          viewport,
          deviceScaleFactor: d.scale,
          reducedMotion: 'reduce',
        });
        const posterPage = await still.newPage();
        await posterPage.goto(`${origin}/?theme=${theme}`);
        await posterPage.evaluate(() => document.fonts.ready);
        await posterPage.waitForTimeout(400);
        const stage = posterPage.locator('.ss-stage');
        await stage.screenshot({
          path: join(OUT, `${name}.jpg`),
          type: 'jpeg',
          quality: 90,
          animations: 'disabled',
        });
        await still.close();

        const context = await browser.newContext({
          viewport,
          deviceScaleFactor: d.scale,
          reducedMotion: 'no-preference',
        });
        const page = await context.newPage();
        await page.goto(`${origin}/?theme=${theme}&film`);
        await page.evaluate(() => document.fonts.ready);
        await page.waitForSelector('.ss-stage');
        // Run to the start of a loop, then record until the next one begins.
        let guard = 0;
        while ((await markOf(page)) !== 'start' && guard++ < MAX_FRAMES) await step(page, 1);
        const clip = await page.locator('.ss-stage').boundingBox();
        if (!clip) throw new Error(`${name}: no stage`);
        const out = join(OUT, `${name}.webm`);
        const enc = encoder(out);
        let seenEnd = false;
        let frames = 0;
        for (; frames < MAX_FRAMES; frames++) {
          const jpeg = await page.screenshot({
            clip,
            type: 'jpeg',
            quality: 95,
            animations: 'allow',
          });
          if (!enc.stdin.write(jpeg)) await new Promise((r) => enc.stdin.once('drain', r));
          await step(page, STEP);
          const mark = await markOf(page);
          if (mark === 'payoff') seenEnd = true;
          if (seenEnd && mark === 'start') break;
        }
        enc.stdin.end();
        await enc.done;
        await context.close();
        if (!seenEnd || frames >= MAX_FRAMES)
          throw new Error(`${name}: no complete loop in ${MAX_FRAMES} frames`);
        console.log(`film: ${name}: ${frames + 1} frames, ${((frames + 1) / FPS).toFixed(2)} s`);
      }
    }
  } finally {
    await browser.close();
    server.close();
  }
  for (const f of readdirSync(OUT)
    .filter((f) => /^review-.*\.(webm|jpg)$/.test(f))
    .sort()) {
    files[f] = statSync(join(OUT, f)).size;
  }
  const manifest = { source: demoSourceHash(), fps: FPS, files };
  writeFileSync(join(OUT, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
  console.log(
    `film OK: ${Object.keys(files).length} files, ${Object.values(files).reduce((a, b) => a + b, 0)} B`,
  );
}

await main();
