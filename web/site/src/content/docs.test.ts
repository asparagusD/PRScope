// @vitest-environment node
// The docs' Markdown sources and the build-time treatment of their HTML (lib/docs.ts).
// - No raw HTML in a page: the only markup is what the Markdown renderer writes.
// - Every figure a page embeds is one the docs route renders.
// - Every `prscope` command and option a page shows exists in the CLI (generated/cli.json,
//   made from `prscope <command> --help`), and every TOML key exists in the loader
//   (generated/config.json, made from its key lists).
// - No workflow YAML is typed into a page: workflows come only from examples/ through the
//   workflow figure, and `python tools/dev.py workflows` audits those files.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import cli from '../generated/cli.json';
import config from '../generated/config.json';
import {
  calloutIcon,
  callouts,
  FIGURES,
  navigation,
  neighbours,
  splitFigures,
  wrapCode,
  type DocMeta,
} from '../lib/docs';

const DOCS = fileURLToPath(new URL('./docs/', import.meta.url));
const pages = readdirSync(DOCS)
  .filter((name) => name.endsWith('.md'))
  .sort()
  .map((name) => ({ name, text: readFileSync(join(DOCS, name), 'utf8').replace(/\r\n/g, '\n') }));

interface Fence {
  readonly lang: string;
  readonly body: string;
}

/** A page's fenced code blocks, and its prose with fences and inline code removed. */
function split(text: string): { fences: Fence[]; prose: string } {
  const body = text.replace(/^---\n[\s\S]*?\n---\n/, '');
  const fences: Fence[] = [];
  const prose = body
    .replace(/^```([a-z]*)\n([\s\S]*?)^```$/gm, (_all, lang: string, code: string) => {
      fences.push({ lang, body: code });
      return '';
    })
    .replace(/`[^`\n]*`/g, '');
  return { fences, prose };
}

/** Every inline code span and fenced line of a page. */
function codeOf(text: string): string[] {
  const { fences } = split(text);
  const inline = [...text.matchAll(/`([^`\n]+)`/g)].map((m) => m[1] ?? '');
  return [...inline, ...fences.flatMap((f) => f.body.split('\n'))];
}

const COMMANDS = new Map(cli.commands.map((c) => [c.name, c.help]));
const TOP_OPTIONS = new Set(cli.usage.match(/--?[a-z][a-z-]*/g) ?? []);
const KEYS = {
  'tool.prscope': new Set(config.keys.filter((k) => k.table === 'tool.prscope').map((k) => k.key)),
  'tool.prscope.risk': new Set(
    config.keys.filter((k) => k.table === 'tool.prscope.risk').map((k) => k.key),
  ),
} as const;

test('there are docs pages', () => {
  expect(pages.length).toBeGreaterThan(0);
});

describe.each(pages)('$name', ({ text }) => {
  test('has no raw HTML', () => {
    expect(split(text).prose).not.toMatch(/<[a-zA-Z!/?]/);
  });

  test('embeds only figures the docs route renders', () => {
    for (const m of text.matchAll(/\[\[figure:([a-z-]+)/g))
      expect(FIGURES as readonly string[]).toContain(m[1]);
  });

  test('every prscope command and option it shows exists', () => {
    for (const line of codeOf(text)) {
      for (const m of line.matchAll(/\bprscope\s+([a-z][a-z-]*)((?:\s+[^\s|;&]+)*)/g)) {
        const name = m[1] ?? '';
        const help = COMMANDS.get(name);
        expect(help, `prscope ${name}`).toBeDefined();
        for (const option of (m[2] ?? '').match(/(?<!\S)--?[a-z][a-z-]*/g) ?? [])
          expect(help, `prscope ${name} ${option}`).toMatch(
            new RegExp(`(?<![\\w-])${option}(?![\\w-])`),
          );
      }
      for (const m of line.matchAll(/\bprscope\s+(--?[a-z][a-z-]*)/g))
        expect(TOP_OPTIONS.has(m[1] ?? ''), `prscope ${m[1]}`).toBe(true);
    }
  });

  test('every TOML key it shows is read by the loader', () => {
    for (const fence of split(text).fences.filter((f) => f.lang === 'toml')) {
      let table: keyof typeof KEYS | null = null;
      for (const raw of fence.body.split('\n')) {
        const line = raw.trim();
        const header = /^\[([a-z.]+)\]$/.exec(line);
        if (header) {
          expect(Object.keys(KEYS), `[${header[1]}]`).toContain(header[1]);
          table = header[1] as keyof typeof KEYS;
          continue;
        }
        const key = /^([a-z_]+)\s*=/.exec(line);
        if (key && table) expect(KEYS[table].has(key[1] ?? ''), `${table}.${key[1]}`).toBe(true);
      }
    }
  });

  test('types no workflow YAML (workflows come from examples/)', () => {
    for (const fence of split(text).fences.filter((f) => /^(ya?ml)$/.test(f.lang)))
      expect(fence.body).not.toMatch(/^\s*(on|jobs|uses|permissions)\s*:/m);
  });
});

describe('the docs treatment', () => {
  test('figures split the page and keep their argument', () => {
    const parts = splitFigures(
      '<p>a</p><p>[[figure:workflow:examples/simple/prscope.yml]]</p><p>b</p>',
    );
    expect(parts).toEqual([
      { kind: 'html', html: '<p>a</p>' },
      { kind: 'figure', name: 'workflow', arg: 'examples/simple/prscope.yml' },
      { kind: 'html', html: '<p>b</p>' },
    ]);
    expect(() => splitFigures('<p>[[figure:nope]]</p>')).toThrow(/unknown figure/);
  });

  test('a code block gets a header and a hidden Copy', () => {
    const out = wrapCode(
      '<pre class="language-toml" data-language="toml"><code>a = 1</code></pre>',
    );
    expect(out).toContain('<span class="code-lang">TOML</span>');
    expect(out).toMatch(/<button type="button" class="copy-code" data-copy="1" hidden>/);
    expect(out).toContain('<pre tabindex="0" data-code="1" class="language-toml"');
  });

  test('a quote that starts with Note: becomes a callout; others stay quotes', () => {
    expect(callouts('<blockquote>\n<p><strong>Note:</strong> x.</p>\n</blockquote>')).toBe(
      `<aside class="callout" data-kind="note">${calloutIcon('note')}<div><p><strong>Note:</strong> x.</p>\n</div></aside>`,
    );
    expect(calloutIcon('note')).toContain('<circle');
    expect(callouts('<blockquote><p>Plain.</p></blockquote>')).toContain('<blockquote>');
  });

  test('navigation orders by order and refuses a repeated order', () => {
    const page = (id: string, order: number, section: DocMeta['section']): DocMeta => ({
      id,
      title: id,
      order,
      summary: id,
      section,
    });
    const docs = [page('b', 20, 'Reference'), page('a', 10, 'Getting started')];
    expect(navigation(docs).map((s) => s.pages.map((p) => p.id))).toEqual([['a'], ['b']]);
    expect(neighbours(docs, 'a').next?.id).toBe('b');
    expect(() => navigation([...docs, page('c', 10, 'Reference')])).toThrow(/order 10/);
  });
});
