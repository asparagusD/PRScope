// The README's still of the explorer (C12.6b): `node scripts/readme-media.mjs` from web/.
// Development only: it writes docs/media/, which neither the explorer nor the site bundles.
// It builds the lab, opens the explorer on PRScope's own report (samples/prscope-3541022.json,
// the home page's sample), lets the sounding finish, selects the module furthest from the change
// by pointer so its course line draws, waits for it to settle, and shoots Day and Night at 1440 x
// 900. The README shows the theme that matches the reader's (a <picture> with a dark source).
// No animation: the README animation is cut (PROGRESS "Cuts", C7), and Stageshow's filming tools
// produce stills and contact sheets, not animated images.
import { existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { build } from 'vite';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const LAB = join(WEB, 'dist', 'lab');
const OUT = join(WEB, '..', 'docs', 'media');
const SAMPLE = 'prscope-3541022';
/** The furthest module from the change, by path, as the home page picks it (data/home.ts). */
const SELECTED = 'src/prscope/reporting/changes.py';
/** @type {Record<string, string>} */
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.woff2': 'font/woff2',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
};

/** @returns {Promise<{ server: import('node:http').Server, origin: string }>} */
function serve() {
  const server = createServer((req, res) => {
    let path = decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname);
    if (path.endsWith('/')) path += 'index.html';
    const file = join(LAB, normalize(path));
    if (!file.startsWith(LAB + sep) || !existsSync(file) || !statSync(file).isFile()) {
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

await build({ configFile: join(WEB, 'vite.lab.config.ts'), logLevel: 'warn' });
mkdirSync(OUT, { recursive: true });
const { server, origin } = await serve();
const browser = await chromium.launch({ channel: 'chrome' });
try {
  for (const theme of ['day', 'night']) {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 1,
      colorScheme: theme === 'night' ? 'dark' : 'light',
      reducedMotion: 'no-preference',
    });
    const page = await context.newPage();
    await page.goto(`${origin}/index.html?page=explorer&bare=1&theme=${theme}&sample=${SAMPLE}`);
    await page.waitForSelector('svg.plot');
    // The lab sheet's own heading is not the explorer's; the README shows the explorer alone.
    await page.evaluate(() => document.getElementById('sheet-list')?.remove());
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(900);
    await page.locator(`svg.plot [data-path="${SELECTED}"]`).click();
    await page.mouse.move(4, 4);
    await page.waitForTimeout(1200);
    const left = await page.evaluate(
      () => document.getAnimations().filter((a) => a.playState === 'running').length,
    );
    if (left) throw new Error(`readme-media: ${left} animation(s) still running at the shot`);
    const file = join(OUT, `explorer-${theme}.png`);
    await page.screenshot({ path: file, animations: 'disabled' });
    console.log(`readme-media: ${file} ${statSync(file).size} B`);
    await context.close();
  }
} finally {
  await browser.close();
  server.close();
}
