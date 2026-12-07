// Page-specific facts about the built site, checked by check-site.mjs: the home page against
// its sample report. This reads the sample JSON itself, not the site's data module, so it is
// an independent check: if the sample changes and the page does not (or the page prints a
// number of its own), it fails.
// - The hero caption, the changed files, the counts by hop, the selected module's legs with
//   their lines, and one line per limitation come from the report.
// - Every number in the page's prose is one the report gives (code blocks and the plot's own
//   SVG text are left out: the plot is drawn from the same data by Plot.svelte).
// - The plot classes the site's "centre only" figure hides are still in the rendered plot.
// - Each demo page (demo/ and demo/<id>/, C11.3) embeds exactly its sample report, says it is
//   sample data and what to look for, marks itself in the switcher, and shows the golden
//   comment for that sample: its source byte for byte, rendered with only the tags GitHub's
//   comment renderer would keep.
// - No id is used twice on a page.
// - Every internal link resolves: to a built page under the base, and a #fragment to an id on
//   that page. Links to other sites are not followed (they are links, not requests).
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';

const WEB = fileURLToPath(new URL('..', import.meta.url));
const SAMPLE = join(WEB, 'samples', 'prscope-3541022.json');
const DEMO_LIST = join(WEB, 'site', 'src', 'data', 'demo.json');
const GOLDEN = join(WEB, '..', 'tests', 'golden');
/** Elements a rendered comment may hold: what the Markdown renderer writes for the comment's
 *  Markdown, plus the few tags PRScope's renderer writes itself (code, sub, details). */
/** Attributes those elements may carry, besides an aligned style and a checked href. */
const COMMENT_ATTRS = new Set(['id', 'class', 'open', 'data-language']);
const COMMENT_TAGS = new Set(
  'p h2 h3 h4 ul ol li a code pre span strong em blockquote table thead tbody tr th td sub details summary br hr div'.split(
    ' ',
  ),
);
/** Plot.svelte classes PlotFigure.astro's `show="centre"` relies on. */
const CENTRE_CLASSES = [
  'band',
  'tick',
  'sectors',
  'aggregates',
  'ring-labels',
  'marks',
  'mark-names',
  'rule',
  'place',
];

/** @param {string} dir @returns {string[]} */
function files(dir) {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : [path];
    });
}

/** @param {string} text */
const squash = (text) => text.replace(/\s+/g, ' ').trim();

/** What the home page must say, from the report alone. */
function expected() {
  const report = JSON.parse(readFileSync(SAMPLE, 'utf8'));
  const changed = report.changed
    .filter((/** @type {{is_python: boolean}} */ c) => c.is_python)
    .map((/** @type {{path: string}} */ c) => c.path)
    .sort();
  const changedTests = report.changed.filter(
    (/** @type {{is_python: boolean, role: string}} */ c) => c.is_python && c.role === 'test',
  ).length;
  const affected = /** @type {{path: string, hops: number, why: string[]}[]} */ (report.affected);
  const counts = new Map();
  for (const a of affected) counts.set(a.hops, (counts.get(a.hops) ?? 0) + 1);
  const deepest = Math.max(...affected.map((a) => a.hops));
  const selected = affected
    .filter((a) => a.hops === deepest)
    .sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0))[0];
  if (!selected) throw new Error('site-facts: the sample has no affected module');
  const paths = report.graph.nodes.map((/** @type {{path: string}} */ n) => n.path);
  const lineOf = new Map(
    report.graph.edges.map(
      (/** @type {[number, number, string, string, unknown, number[]]} */ e) => [
        `${paths[e[0]]}\0${paths[e[1]]}`,
        e[5][0],
      ],
    ),
  );
  const legLines = selected.why
    .slice(0, -1)
    .map((importer, i) => lineOf.get(`${importer}\0${selected.why[i + 1]}`));
  const legs = selected.why
    .slice(0, -1)
    .map((importer, i) => (legLines[i] === undefined ? importer : `${importer}:${legLines[i]}`));
  const limitationCounts = report.limitations.map((/** @type {{count: number}} */ l) => l.count);
  const extraLines =
    (report.stats.not_analysed ? 1 : 0) + (Object.keys(report.truncation).length ? 1 : 0);
  return {
    base: report.pull_request.merge_base.slice(0, 7),
    head: report.pull_request.head.slice(0, 7),
    changed,
    changedTests,
    reached: report.stats.direct + report.stats.transitive,
    counts: [...counts.entries()].sort((a, b) => a[0] - b[0]),
    selected,
    legs,
    limitationLines: report.limitations.length + extraLines,
    numbers: new Set([
      changed.length,
      changed.length - changedTests,
      changedTests,
      report.stats.direct + report.stats.transitive,
      ...counts.keys(),
      ...counts.values(),
      // Only the listed legs' lines: any other import line would let a stray number pass.
      ...legLines.filter((line) => line !== undefined),
      ...limitationCounts,
      report.stats.not_analysed,
    ]),
  };
}

/** @param {string} rel @param {Document} doc @returns {string[]} */
function duplicateIds(rel, doc) {
  const seen = new Map();
  for (const el of doc.querySelectorAll('[id]')) seen.set(el.id, (seen.get(el.id) ?? 0) + 1);
  return [...seen]
    .filter(([, n]) => n > 1)
    .map(([id, n]) => `${rel}: id "${id}" is used ${n} times`);
}

/** @param {Document} doc @returns {string[]} */
function homeFacts(doc) {
  const want = expected();
  const out = [];
  const main = doc.querySelector('main');
  if (!main) return ['index.html: no main'];
  const text = squash(main.textContent ?? '');
  const has = (/** @type {string} */ s, /** @type {string} */ what) => {
    if (!text.includes(s)) out.push(`index.html: ${what}: "${s}" not on the page`);
  };

  has(`${want.base}..${want.head}`, 'the commits');
  has(
    `${want.changed.length} Python files changed, ${want.reached} modules reached`,
    'hero caption',
  );
  // Each file's path only (a test row also carries its mark and the word "test"), in path
  // order whatever the grouping (sources first, then tests: CRITIQUE-2 #23).
  const listed = [...main.querySelectorAll('.changed-files li .path')]
    .map((path) => squash(path.textContent ?? '').replace(/ /g, ''))
    .sort();
  if (JSON.stringify(listed) !== JSON.stringify(want.changed))
    out.push(
      `index.html: changed files ${JSON.stringify(listed)} are not the report's ${JSON.stringify(want.changed)}`,
    );
  has(`${want.reached} modules here:`, 'reach sentence');
  for (const [hops, count] of want.counts) {
    if (!new RegExp(`\\b${count} at \\w+`).test(text))
      out.push(`index.html: no "${count} at" for ${hops} hops`);
  }
  const legs = [...main.querySelectorAll('.legs li')].map((li) => squash(li.textContent ?? ''));
  if (legs.length !== want.legs.length)
    out.push(`index.html: ${legs.length} legs listed, the report's path has ${want.legs.length}`);
  // Listed by hop from the change, as the plot's badges number them: the report's why runs
  // from the module back to the change, so the list is its reverse.
  [...want.legs].reverse().forEach((leg, i) => {
    if (!legs[i]?.startsWith(`${leg} imports `))
      out.push(`index.html: leg ${i + 1} is not "${leg} imports …"`);
  });
  const cautions = main.querySelectorAll('.cautions li').length;
  if (cautions !== want.limitationLines)
    out.push(`index.html: ${cautions} limitation lines, the report has ${want.limitationLines}`);

  // Every number in the prose is the report's (or a step numeral, or a short commit name).
  const prose = /** @type {Element} */ (main.cloneNode(true));
  for (const el of prose.querySelectorAll('svg, pre, script, style, .lines, .numeral, .code-block'))
    el.remove();
  const allowed = new Set([...want.numbers].map(String));
  for (const n of ['1', '2', '3']) allowed.add(n);
  for (const sha of [want.base, want.head]) if (/^\d+$/.test(sha)) allowed.add(sha);
  for (const m of squash(prose.textContent ?? '').matchAll(/(?<![\w.])\d+(?![\w])/g)) {
    if (!allowed.has(m[0])) out.push(`index.html: the number ${m[0]} is not from the report`);
  }

  for (const cls of CENTRE_CLASSES) {
    if (!main.querySelector(`svg .${cls}`))
      out.push(`index.html: the plot has no .${cls} (PlotFigure "centre" hides it)`);
  }
  // The change itself stays visible: its centre caption ("12 changed") and any ring-0 marks.
  if (!main.querySelector('svg .caption'))
    out.push('index.html: the plot has no centre caption (PlotFigure "centre" keeps it)');
  return out;
}

/**
 * The demo's pages against their samples and golden comments.
 * @param {Map<string, Document>} docs built pages by address
 * @returns {string[]}
 */
function demoFacts(docs) {
  /** @type {string[]} */
  const out = [];
  /** @type {{ id: string, sample: string, golden: string, label: string, look: string }[]} */
  const list = JSON.parse(readFileSync(DEMO_LIST, 'utf8'));
  list.forEach((entry, i) => {
    const address = i === 0 ? 'demo/' : `demo/${entry.id}/`;
    const doc = docs.get(address);
    if (!doc) {
      out.push(`${address}: no demo page for ${entry.id}`);
      return;
    }
    const block = doc.getElementById('prscope-report');
    if (block?.getAttribute('type') !== 'application/json')
      out.push(`${address}: no report data block`);
    else {
      const want = JSON.parse(readFileSync(join(WEB, 'samples', `${entry.sample}.json`), 'utf8'));
      if (JSON.stringify(JSON.parse(block.textContent ?? '')) !== JSON.stringify(want))
        out.push(`${address}: the embedded report is not ${entry.sample}.json`);
    }
    if (doc.querySelectorAll('script[type="application/json"]').length !== 1)
      out.push(`${address}: not exactly one data block`);
    const text = squash(doc.querySelector('main')?.textContent ?? '');
    if (!text.includes('Sample data.') || !text.includes('fixture repositories'))
      out.push(`${address}: no sample-data banner`);
    if (!text.includes(squash(entry.look))) out.push(`${address}: no "what to look for" line`);
    const links = [...doc.querySelectorAll('nav[aria-label="Samples"] a')];
    const current = links.filter((a) => a.getAttribute('aria-current') === 'page');
    if (links.length !== list.length) out.push(`${address}: ${links.length} sample links`);
    if (current.length !== 1 || !current[0]?.getAttribute('href')?.endsWith(`/${address}`))
      out.push(`${address}: the switcher does not mark this page`);
    const golden = readFileSync(join(GOLDEN, entry.golden, 'comment.md'), 'utf8');
    if (doc.querySelector('.comment-source pre')?.textContent !== golden)
      out.push(`${address}: the comment source is not tests/golden/${entry.golden}/comment.md`);
    const frame = doc.querySelector('.comment-frame');
    if (!frame) out.push(`${address}: no rendered comment`);
    for (const el of frame?.querySelectorAll('*') ?? []) {
      if (!COMMENT_TAGS.has(el.localName)) out.push(`${address}: <${el.localName}> in the comment`);
      for (const attr of el.getAttributeNames()) {
        const value = el.getAttribute(attr) ?? '';
        // A table column's alignment ("---:") is the only style the renderer writes; a link
        // may only go to a fragment, a relative path or https.
        const ok =
          COMMENT_ATTRS.has(attr) ||
          (attr === 'style' && /^text-align: (?:left|right|center)$/.test(value)) ||
          // https, or no scheme at all and not protocol-relative (a fragment or a path).
          (attr === 'href' &&
            (/^https:\/\//.test(value) || !/^(?:[a-z][\w+.-]*:|\/\/)/i.test(value)));
        if (!ok) out.push(`${address}: ${attr}="${value.slice(0, 40)}" in the comment`);
      }
    }
    // The verdict line is bold in the Markdown: rendered, its words are text in the frame.
    const verdict = golden.match(/\*\*(Potential change impact: [^*]+)\*\*/)?.[1];
    if (verdict && !squash(frame?.textContent ?? '').includes(verdict))
      out.push(`${address}: the rendered comment lost its verdict line`);
  });
  return out;
}

/** The site's Pages base (astro.config.mjs). */
const BASE = '/PRScope/';
/** Pages linked before they exist, each with the subchunk that builds it. Empty once C11
 *  is complete; C11.4 checks that it is. */
export const PENDING = new Map();

/** A page's address (under the base) for a built file: "docs/cli/index.html" -> "docs/cli/". */
const addressOf = (/** @type {string} */ rel) => rel.replace(/(^|\/)index\.html$/, '$1');

/**
 * Every internal link on every page, resolved against the page's own address.
 * @param {Map<string, Document>} docs built pages by address
 * @returns {string[]}
 */
function brokenLinks(docs) {
  const out = [];
  for (const [address, doc] of docs) {
    const page = new URL(`${BASE}${address}`, 'https://site.invalid');
    for (const a of doc.querySelectorAll('a[href]')) {
      const raw = a.getAttribute('href') ?? '';
      const url = new URL(raw, page);
      if (url.origin !== page.origin) continue; // another site: a link, not checked
      if (!url.pathname.startsWith(BASE)) {
        out.push(`${address || 'index.html'}: link outside the base: ${raw}`);
        continue;
      }
      const target = url.pathname.slice(BASE.length);
      const doc2 = docs.get(target) ?? docs.get(`${target}`.replace(/\/?$/, '/'));
      if (!doc2) {
        if (!PENDING.has(target)) out.push(`${address || 'index.html'}: broken link ${raw}`);
        continue;
      }
      const id = decodeURIComponent(url.hash.slice(1));
      if (id && !doc2.getElementById(id))
        out.push(`${address || 'index.html'}: link to a missing #${id}: ${raw}`);
    }
  }
  return out;
}

/** @param {string} site the built site's directory @returns {string[]} problems */
export function siteFacts(site) {
  const out = [];
  const docs = new Map();
  for (const path of files(site).filter((f) => f.endsWith('.html'))) {
    const rel = relative(site, path).split(sep).join('/');
    const doc = new JSDOM(readFileSync(path, 'utf8')).window.document;
    out.push(...duplicateIds(rel, doc));
    if (rel === 'index.html') out.push(...homeFacts(doc));
    if (rel !== '404.html') docs.set(addressOf(rel), doc);
  }
  out.push(...brokenLinks(docs));
  out.push(...demoFacts(docs));
  return out;
}
