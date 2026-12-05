// Checks the built site in web/dist/site (run by `npm run build` after `astro build`). For
// every page:
// - the shell: lang, the OFL notice, the theme script in <head> before the body, the
//   pre-release notice, and the skip link as the first focusable element;
// - no outside resource: every script, stylesheet, icon, image and font is a file of the site,
//   under its Pages base (HC6). Links to GitHub are anchors, never loaded;
// - every local resource the page names exists;
// - the JavaScript budget: the gzip size of every script the page loads, islands and their
//   imports included (home 60 KB, demo pages 75 KB, other pages 20 KB; see BUDGETS).
// Page-specific facts (the home page's numbers against its sample) are checked by
// site-facts.mjs, imported below. Usage: node scripts/check-site.mjs
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';
import { siteFacts } from './site-facts.mjs';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const SITE = join(WEB, 'dist', 'site');
const BASE = '/PRScope/';
/** gzip bytes of JavaScript per page: the C11 brief's "home page under 60 KB, documentation
 *  pages under 20 KB", measured as the bytes a browser transfers (GitHub Pages serves gzip). */
const BUDGETS = { home: 60_000, demo: 75_000, other: 20_000 };
/** The demo's pages hold the whole explorer (C11.3): its island and the Svelte runtime are
 *  about 70 KB gzip. The same code as one offline file is held to its own budget
 *  (build-explorer.mjs); here the cap keeps the island from growing unnoticed. */
const DEMO_PAGE = /^demo\/(?:[a-z0-9-]+\/)?index\.html$/;
const PRE_RELEASE = 'Pre-release: not ready for use yet.';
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
    for (const m of code.matchAll(/(?:\bimport\s*\(?|\bfrom)\s*["']([^"']+\.js)["']/g)) {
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
  const files = [...scriptsOf(html)].reduce((sum, f) => sum + gzipSync(readFileSync(f)).length, 0);
  const inline = [...html.matchAll(/<script\b(?![^>]*\bsrc=)([^>]*)>([\s\S]*?)<\/script>/g)]
    .filter((m) => !/type="application\/(?:ld\+)?json"/.test(m[1] ?? ''))
    .reduce((sum, m) => sum + gzipSync(m[2] ?? '').length, 0);
  return files + inline;
}

/** @param {string} rel @param {string} html @returns {string[]} */
function checkPage(rel, html) {
  const out = [];
  const head = html.slice(0, html.indexOf('<body'));
  if (!/<html lang="en"/.test(html)) out.push('no lang="en" on <html>');
  if (!head.includes(OFL)) out.push('no OFL notice in <head>');
  if (!/<script>\(function\(\)\{var r=document\.documentElement;/.test(head))
    out.push('the theme script is not in <head>');
  if (!html.includes(PRE_RELEASE)) out.push('no pre-release notice');
  const body = html.slice(html.indexOf('<body'));
  const firstFocusable = body.match(/<(a|button|input|select|textarea)\b[^>]*>/);
  if (!firstFocusable || !/class="skip-link"/.test(firstFocusable[0]))
    out.push('the skip link is not the first focusable element');

  // Resources: <script src>, <link href> (stylesheet, icon, preload), <img src>, url(...) in
  // inline styles. Anchors (<a href>) are links, not requests, and are not checked here.
  const resources = [
    ...[...html.matchAll(/<(?:script|img|source|iframe)\b[^>]*\bsrc="([^"]*)"/g)].map((m) => m[1]),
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

  const bytes = jsBytes(html);
  const budget =
    rel === 'index.html' ? BUDGETS.home : DEMO_PAGE.test(rel) ? BUDGETS.demo : BUDGETS.other;
  if (bytes > budget) out.push(`JavaScript ${bytes} B gzip, over the ${budget} B budget`);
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
  for (const m of readFileSync(css, 'utf8').matchAll(/url\(\s*['"]?([^'")]+)/g)) {
    const url = m[1] ?? '';
    if (/^(?:https?:)?\/\//.test(url)) problems.push(`${relative(SITE, css)}: outside url ${url}`);
  }
}
problems.push(...siteFacts(SITE));

if (problems.length) {
  console.error(`check-site FAIL: ${problems.length} problem(s)`);
  for (const p of problems) console.error(`  ${p}`);
  process.exit(1);
}
console.log(`check-site OK: ${pages.length} pages; JavaScript (gzip): ${sizes.join(', ')}`);
