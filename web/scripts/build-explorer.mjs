// Finishes the one-file explorer after `vite build` (ADR-0013, ADR-0046):
// 1. replaces the CSP placeholder with the policy, hashing this file's own inline <script> and
//    <style> elements (sha256, base64 of their UTF-8 text, as the browser hashes them);
// 2. checks the result (scripts/check-explorer.mjs: one file, the CSP, the empty data block,
//    the budgets);
// 3. --write copies it to the Python package (src/prscope/reporting/assets/explorer.html);
//    --check fails when the committed copy differs by one byte (the drift check).
// Exit 1 on any failure.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { checkExplorer } from './check-explorer.mjs';

const BUILT = fileURLToPath(new URL('../dist/explorer/explorer.html', import.meta.url));
const PACKAGED = fileURLToPath(
  new URL('../../src/prscope/reporting/assets/explorer.html', import.meta.url),
);
const PLACEHOLDER = '<meta http-equiv="Content-Security-Policy" content="prscope-csp" />';
/** Executable inline scripts and every style element; the JSON data block is never run. */
const INLINE = /<(script|style)\b([^>]*)>([\s\S]*?)<\/\1>/gi;

/** @param {string} text */
const sha256 = (text) => `'sha256-${createHash('sha256').update(text, 'utf8').digest('base64')}'`;

/** The policy for this file's own inline code (ADR-0046). @param {string} html */
export function policyFor(html) {
  const scripts = [];
  const styles = [];
  for (const [, tag, attrs, body] of html.matchAll(INLINE)) {
    if (tag?.toLowerCase() === 'style') styles.push(sha256(body ?? ''));
    else if (!/\btype\s*=\s*["']?application\/json/i.test(attrs ?? ''))
      scripts.push(sha256(body ?? ''));
  }
  return [
    "default-src 'none'",
    `script-src ${scripts.join(' ')}`,
    `style-src ${styles.join(' ')}`,
    'font-src data:',
    'img-src data:',
    "connect-src 'none'",
    "frame-src 'none'",
    "form-action 'none'",
    "base-uri 'none'",
  ].join('; ');
}

const mode = process.argv[2];
if (mode !== '--write' && mode !== '--check') {
  console.log('usage: node scripts/build-explorer.mjs --write | --check');
  process.exit(2);
}
const built = readFileSync(BUILT, 'utf8');
const parts = built.split(PLACEHOLDER);
if (parts.length !== 2) {
  console.log(`build-explorer FAIL: ${parts.length - 1} CSP placeholders, expected 1`);
  process.exit(1);
}
const html = parts.join(
  `<meta http-equiv="Content-Security-Policy" content="${policyFor(built)}" />`,
);
writeFileSync(BUILT, html);
const result = checkExplorer(html);
for (const problem of result.problems) console.log(`check-explorer: ${problem}`);
console.log(result.line);
if (result.problems.length) process.exit(1);

if (mode === '--write') {
  writeFileSync(PACKAGED, html);
  console.log(`build-explorer: wrote src/prscope/reporting/assets/explorer.html`);
} else {
  let committed;
  try {
    committed = readFileSync(PACKAGED);
  } catch {
    committed = Buffer.alloc(0);
  }
  if (!committed.equals(Buffer.from(html, 'utf8'))) {
    // The Linux CI build is the authority (ADR-0046): CI uploads its build when this fails.
    console.log(
      'build-explorer FAIL: src/prscope/reporting/assets/explorer.html differs from this build; ' +
        'run `npm --prefix web run build:explorer` and commit it (on a mismatch between ' +
        'operating systems, commit the explorer-build artifact of the CI web job)',
    );
    process.exit(1);
  }
  console.log('build-explorer OK: the packaged explorer matches this build byte for byte');
}
