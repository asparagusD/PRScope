// What the review film is drawn from (ADR-0050): the scene, the vendored kit, the site's tokens
// and fonts. film.mjs writes this hash into public/demos/manifest.json; check-site recomputes it
// and fails when a source changed after the last film, so the home page never shows a stale one.
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB = fileURLToPath(new URL('../../../', import.meta.url));
const SOURCES = [
  'site/src/demos/review',
  'site/src/demos/kit',
  'src/styles/tokens.css',
  'src/styles/fonts.css',
];

/** @param {string} path @returns {string[]} */
function walk(path) {
  if (!statSync(path).isDirectory()) return [path];
  return readdirSync(path)
    .sort()
    .flatMap((name) => walk(join(path, name)));
}

/** sha256 over every source file's relative path and bytes, in sorted order; line endings are
 *  normalised so a checkout with CRLF gives the same hash. @returns {string} */
export function demoSourceHash() {
  const hash = createHash('sha256');
  const files = SOURCES.flatMap((s) => walk(join(WEB, s)))
    .map((f) => relative(WEB, f).split(sep).join('/'))
    .sort();
  for (const rel of files) {
    hash.update(`${rel}\0`);
    hash.update(readFileSync(join(WEB, rel), 'utf8').replace(/\r\n/g, '\n'));
    hash.update('\0');
  }
  return hash.digest('hex');
}
