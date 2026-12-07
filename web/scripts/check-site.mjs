// Checks the built site in web/dist/site (`npm run build:site` runs it after `astro build`). For
// every page:
// - the shell: lang, the OFL notice, the theme script in <head> before the body, the
//   no pre-release notice and only the release's action pins, and the skip link as the first focusable element;
// - no outside resource: every script, stylesheet, icon, image and font is a file of the site,
//   under its Pages base (HC6). Links to GitHub are anchors, never loaded;
// - every local resource the page names exists;
// - the JavaScript budget: the gzip size of every script the page loads, islands and their
//   imports included (home 60 KB, demo pages 81 KB, other pages 20 KB; see BUDGETS), each
//   page over its budget listed chunk by chunk, and the demo page's chunks always printed;
// - no absolute URL that would be requested at load: in the page (src, srcset, poster, data,
//   <link href>, url()), its CSS (url(), @import) and its scripts (import, fetch and the
//   other request APIs). A <meta> naming the social image and <a> links are not requests;
// - every <img> has alt text and every <svg role="img"> an accessible name;
// - no React and no demo code on any page (ADR-0050: the review demo ships as film, not code);
// - the review film's media (ADR-0050): every file the page's script can choose exists, each and
//   all within their byte budgets, and the film is not older than its sources (its manifest's
//   hash against site/src/demos/source-hash.mjs);
// - before the release (lib/release.ts): the release notice, and no real PRScope action pin
//   in any install snippet, only the placeholder.
// Page-specific facts (the home page's numbers against its sample) are checked by
// site-facts.mjs, imported below. Usage: node scripts/check-site.mjs
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';
import { demoSourceHash } from '../site/src/demos/source-hash.mjs';
import { siteFacts } from './site-facts.mjs';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const SITE = join(WEB, 'dist', 'site');
const BASE = '/PRScope/';
/** The live address (astro.config.mjs `site` + `base`). */
const SITE_URL = `https://asparagusd.github.io${BASE}`;
/** gzip bytes of JavaScript per page: the C11 brief's "home page under 60 KB, documentation
 *  pages under 20 KB", measured as the bytes a browser transfers (GitHub Pages serves gzip). */
const BUDGETS = { home: 60_000, demo: 81_600, other: 20_000 };
/** The demo's pages hold the whole explorer (C11.3): its island and the Svelte runtime. The same
 *  code as one offline file is held to its own budget (build-explorer.mjs, ADR-0045); this cap is
 *  what a demo page weighs when the explorer reaches that budget (ADR-0049), rounded down to the
 *  100 B (ADR-0059), so it keeps the island from growing unnoticed. */
const DEMO_PAGE = /^demo\/(?:[a-z0-9-]+\/)?index\.html$/;
/** The Stageshow kit's class prefix: a page script carrying it carries demo code (ADR-0050). */
const DEMO_CODE = /\bss-stage\b|__stageshow/;
/** The review film (ADR-0050): every name the page's script can pick, and the byte budgets. A
 *  visit loads one still and one film; the totals keep the repository's history in check. */
const FILM_NAMES = ['day', 'night'].flatMap((theme) =>
  ['wide', 'compact'].flatMap((layout) => [
    `review-${theme}-${layout}.jpg`,
    `review-${theme}-${layout}.webm`,
  ]),
);
const FILM_BUDGETS = { '.webm': 450_000, '.jpg': 150_000, total: 2_000_000 };
/** lib/release.ts PRE_RELEASE_NOTICE: off since v0.1.0 (C13.7), so no page may carry it. */
const PRE_RELEASE = 'PRScope is not released yet; the install steps work from v0.1.0.';
const REAL_PIN = /asparagusD\/PRScope\/actions\/[a-z-]+@([0-9a-f]{40})/g;
/** The release the examples pin: every install snippet on the site must show exactly this. */
const RELEASE_PINS = new Set(
  files(join(WEB, '..', 'examples')).flatMap((f) =>
    [...readFileSync(f, 'utf8').matchAll(REAL_PIN)].map((m) => m[1]),
  ),
);
/** React's runtime marks its elements with these symbols; any React build carries one. */
const REACT = /Symbol\.for\(\s*["'`]react\.|react-dom|renderer-url="[^"]*react/;
/** An absolute address a script would request: a static or dynamic import, or a request API
 *  called with a literal absolute URL. */
const SCRIPT_REQUEST =
  /(?:\bimport\s*\(?|\bfrom)\s*["'`](?:https?:)?\/\/|\b(?:fetch|sendBeacon|EventSource|WebSocket|importScripts)\s*\(\s*["'`](?:https?:|wss?:)?\/\//;
const OFL = 'Licensed under the SIL Open Font License, Version 1.1';

/** @param {string} dir @returns {string[]} */
function files(dir) {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

/** A site address ("/PRScope/_astro/x.js") as its file in dist/site, or null outside it.
 *  @param {string} url */
function fileOf(url) {
  if (!url.startsWith(BASE)) return null;
  const path = url.slice(BASE.length).split(/[?#]/)[0] ?? '';
  return join(SITE, path.endsWith('/') || path === '' ? `${path}index.html` : path);
}

/** Every script a page loads: module scripts, island components and renderers, and what they
 *  import, followed through the files. @param {string} html @returns {Set<string>} */
function scriptsOf(html) {
  const roots = [
    ...[...html.matchAll(/<script\b[^>]*\bsrc="([^"]+)"/g)].map((m) => m[1]),
    ...[...html.matchAll(/\b(?:component-url|renderer-url|before-hydration-url)="([^"]+)"/g)].map(
      (m) => m[1],
    ),
  ];
  const seen = new Set();
  const queue = roots.map((url) => fileOf(url ?? '')).filter((f) => f !== null);
  while (queue.length) {
    const file = /** @type {string} */ (queue.pop());
    if (seen.has(file) || !existsSync(file)) continue;
    seen.add(file);
    const code = readFileSync(file, 'utf8');
    // Quotes or backticks: Vite writes a dynamic import as import(`./chunk.js`) (C12.5).
    for (const m of code.matchAll(/(?:\bimport\s*\(?|\bfrom)\s*["'`]([^"'`]+\.js)["'`]/g)) {
      const target = m[1] ?? '';
      queue.push(target.startsWith('/') ? (fileOf(target) ?? '') : join(file, '..', target));
    }
  }
  return seen;
}

/** gzip bytes of every script a page runs: its script files (followed through their imports)
 *  and its inline scripts (the theme script, Astro's island loader, small bundled modules).
 *  JSON data blocks are not scripts. @param {string} html */
function jsBytes(html) {
  return jsParts(html).reduce((sum, part) => sum + part.bytes, 0);
}

/** Each script a page loads, by file name ("inline" for inline scripts), with its gzip size, so
 *  growth in a chunk several pages share shows where it came from (ADR-0049).
 * @param {string} html @returns {{ name: string, bytes: number }[]} */
function jsParts(html) {
  const files = [...scriptsOf(html)].map((f) => ({
    name: relative(SITE, f).split(sep).join('/'),
    bytes: gzipSync(readFileSync(f)).length,
  }));
  const inline = [...html.matchAll(/<script\b(?![^>]*\bsrc=)([^>]*)>([\s\S]*?)<\/script>/g)]
    .filter((m) => !/type="application\/(?:ld\+)?json"/.test(m[1] ?? ''))
    .map((m) => ({ name: 'inline', bytes: gzipSync(m[2] ?? '').length }));
  return [...files, ...inline];
}

/** @param {string} html */
const breakdown = (html) =>
  jsParts(html)
    .sort((a, b) => b.bytes - a.bytes)
    .map((p) => `${p.name} ${p.bytes} B`)
    .join(', ');

/** @param {string} rel @param {string} html @returns {string[]} */
function checkPage(rel, html) {
  const out = [];
  const head = html.slice(0, html.indexOf('<body'));
  if (!/<html lang="en"/.test(html)) out.push('no lang="en" on <html>');
  if (!head.includes(OFL)) out.push('no OFL notice in <head>');
  if (!/<script>\(function\(\)\{var r=document\.documentElement;/.test(head))
    out.push('the theme script is not in <head>');
  if (html.includes(PRE_RELEASE) || html.includes('&lt;v0.1.0-commit-sha&gt;'))
    out.push('a pre-release notice or pin placeholder after the release');
  for (const m of html.matchAll(REAL_PIN))
    if (!RELEASE_PINS.has(m[1] ?? '')) out.push(`a PRScope pin that is not the release: ${m[1]}`);
  // The social card (handoff X01): an absolute address for link previews, never loaded here.
  const card = head.match(/<meta property="og:image" content="([^"]*)"/)?.[1] ?? '';
  const cardFile = card.startsWith(SITE_URL) ? fileOf(BASE + card.slice(SITE_URL.length)) : null;
  if (!cardFile || !existsSync(cardFile)) out.push(`no social image the site holds: ${card}`);
  const body = html.slice(html.indexOf('<body'));
  const firstFocusable = body.match(/<(a|button|input|select|textarea)\b[^>]*>/);
  if (!firstFocusable || !/class="skip-link"/.test(firstFocusable[0]))
    out.push('the skip link is not the first focusable element');

  // Resources: <script src>, <link href> (stylesheet, icon, preload), <img src>, url(...) in
  // inline styles. Anchors (<a href>) are links, not requests, and are not checked here.
  const resources = [
    ...[
      ...html.matchAll(
        /<(?:script|img|source|iframe|video|audio|track|embed)\b[^>]*\bsrc="([^"]*)"/g,
      ),
    ].map((m) => m[1]),
    ...[...html.matchAll(/\b(?:srcset|imagesrcset)="([^"]*)"/g)].flatMap((m) =>
      (m[1] ?? '').split(',').map((part) => part.trim().split(/\s+/)[0]),
    ),
    ...[...html.matchAll(/<(?:video|object)\b[^>]*\b(?:poster|data)="([^"]*)"/g)].map((m) => m[1]),
    ...[...html.matchAll(/<link\b([^>]*)>/g)]
      .filter((m) => !/\brel="canonical"/.test(m[1] ?? ''))
      .map((m) => (m[1] ?? '').match(/\bhref="([^"]*)"/)?.[1]),
    ...[...html.matchAll(/url\(\s*['"]?([^'")]+)/g)].map((m) => m[1]),
    ...[...html.matchAll(/\b(?:component-url|renderer-url)="([^"]*)"/g)].map((m) => m[1]),
  ].filter((url) => url !== undefined);
  for (const url of resources) {
    // data: URIs and in-page fragments (an SVG's fill="url(#pattern)") are not requests.
    if (url.startsWith('data:') || url.startsWith('#')) continue;
    const file = fileOf(url);
    if (file === null) out.push(`a resource outside the site: ${url}`);
    else if (!existsSync(file)) out.push(`a missing resource: ${url}`);
  }

  for (const img of html.matchAll(/<img\b[^>]*>/g))
    if (!/\balt="/.test(img[0])) out.push(`an image without alt text: ${img[0].slice(0, 60)}`);
  for (const svg of html.matchAll(/<svg\b([^>]*\brole="img"[^>]*)>([\s\S]{0,400})/g)) {
    const named = /\baria-label(?:ledby)?="[^"]+"/.test(svg[1] ?? '');
    if (!named && !/^\s*<title\b/.test(svg[2] ?? ''))
      out.push(`an image (svg) without a name: ${svg[0].slice(0, 60)}`);
  }
  const scripts = [...scriptsOf(html)].map((f) => readFileSync(f, 'utf8'));
  for (const code of [html, ...scripts]) {
    const request = code.match(SCRIPT_REQUEST);
    if (request) out.push(`a script requests an absolute URL: ${request[0].slice(0, 60)}`);
  }
  if ([html, ...scripts].some((code) => REACT.test(code))) out.push('React on a page');
  if (scripts.some((code) => DEMO_CODE.test(code))) out.push('demo code in a page script');

  const bytes = jsBytes(html);
  const budget =
    rel === 'index.html' ? BUDGETS.home : DEMO_PAGE.test(rel) ? BUDGETS.demo : BUDGETS.other;
  if (bytes > budget) {
    out.push(`JavaScript ${bytes} B gzip, over the ${budget} B budget: ${breakdown(html)}`);
  }
  return out;
}

/** @type {string[]} */
const problems = [];
if (!existsSync(SITE)) {
  console.error('check-site FAIL: no web/dist/site; run astro build first');
  process.exit(1);
}
const pages = files(SITE).filter((f) => f.endsWith('.html'));
const sizes = [];
for (const path of pages) {
  const rel = relative(SITE, path).split(sep).join('/');
  const html = readFileSync(path, 'utf8');
  for (const p of checkPage(rel, html)) problems.push(`${rel}: ${p}`);
  const js = jsBytes(html);
  sizes.push(`${rel} ${js} B`);
}
// Every outside stylesheet or font would also show in the CSS files.
for (const css of files(SITE).filter((f) => f.endsWith('.css'))) {
  const text = readFileSync(css, 'utf8');
  for (const m of text.matchAll(/(?:url\(|@import)\s*['"]?([^'")\s;]+)/g)) {
    const url = m[1] ?? '';
    if (/^(?:https?:)?\/\//.test(url)) problems.push(`${relative(SITE, css)}: outside url ${url}`);
  }
}
// The same scan over every script file the build wrote, whether or not a page loads it.
for (const js of files(SITE).filter((f) => f.endsWith('.js'))) {
  const request = readFileSync(js, 'utf8').match(SCRIPT_REQUEST);
  if (request) problems.push(`${relative(SITE, js)}: requests ${request[0].slice(0, 60)}`);
}
problems.push(...siteFacts(SITE));
problems.push(...filmChecks());
// The README's media (docs/media, C12.6b) are for the repository page only.
for (const f of files(SITE)) {
  if (/explorer-(?:day|night)\.png$/.test(f))
    problems.push(`${relative(SITE, f)}: README media in the site`);
}

/** The review film's media in the build (ADR-0050). @returns {string[]} */
function filmChecks() {
  const dir = join(SITE, 'demos');
  const manifestPath = join(dir, 'manifest.json');
  if (!existsSync(manifestPath)) return ['demos/manifest.json is missing; run film-review.mjs'];
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
  const out = [];
  if (manifest.source !== demoSourceHash())
    out.push('the review film is older than its sources; run node site/src/demos/film-review.mjs');
  let total = 0;
  for (const name of FILM_NAMES) {
    const file = join(dir, name);
    if (!existsSync(file)) {
      out.push(`demos/${name} is missing`);
      continue;
    }
    const bytes = statSync(file).size;
    total += bytes;
    const budget =
      FILM_BUDGETS[/** @type {'.webm' | '.jpg'} */ (name.slice(name.lastIndexOf('.')))];
    if (bytes > budget) out.push(`demos/${name} is ${bytes} B, over its ${budget} B budget`);
    if (manifest.files?.[name] !== bytes) out.push(`demos/${name} does not match the manifest`);
  }
  if (total > FILM_BUDGETS.total)
    out.push(`the review film is ${total} B, over ${FILM_BUDGETS.total} B`);
  return out;
}

if (problems.length) {
  console.error(`check-site FAIL: ${problems.length} problem(s)`);
  for (const p of problems) console.error(`  ${p}`);
  process.exit(1);
}
console.log(`check-site OK: ${pages.length} pages; JavaScript (gzip): ${sizes.join(', ')}`);
const demo = pages.find((p) => relative(SITE, p).split(sep).join('/') === 'demo/index.html');
if (demo)
  console.log(`check-site: demo/index.html by chunk: ${breakdown(readFileSync(demo, 'utf8'))}`);
