// The explorer's findings, test relations and limitations say exactly what the comment says:
// every line under those headings in each golden comment.md is rebuilt from its report.json.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { parseReport } from './data/read';
import {
  BASIS_PHRASE,
  findingSentence,
  heuristicLines,
  limitationLines,
  relationSentence,
  untestedLine,
} from './words';

const GOLDEN = resolve(dirname(fileURLToPath(import.meta.url)), '../../../tests/golden');
const goldens = readdirSync(GOLDEN)
  .sort()
  .filter((d) => existsSync(join(GOLDEN, d, 'report.json')));

/** A golden Markdown line back to plain text: <code>, code marks and entities undone. */
const plain = (line: string) =>
  line
    .replace(/<\/?code>/g, '')
    .replace(/`/g, '') // Markdown code marks; a backtick in a path arrives as &#96;
    .replace(/&#(\d+);/g, (_, code: string) => String.fromCodePoint(Number(code)))
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, '&')
    .trim();

/** The "- " lines of one section, from its heading to the next heading. */
function section(comment: string, heading: RegExp): string[] {
  const lines = comment.split('\n');
  const start = lines.findIndex((l) => heading.test(l));
  if (start < 0) return [];
  const out: string[] = [];
  for (const line of lines.slice(start + 1)) {
    if (/^#{2,4} /.test(line)) break;
    if (line.startsWith('- ')) out.push(plain(line.slice(2)));
  }
  return out;
}

describe.each(goldens)('the words of golden %s', (name) => {
  const result = parseReport(readFileSync(join(GOLDEN, name, 'report.json'), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  const report = result.report;
  const comment = readFileSync(join(GOLDEN, name, 'comment.md'), 'utf8');

  it('words every finding as the comment does', () => {
    expect(report.findings.map(findingSentence)).toEqual(section(comment, /^### Findings \(/));
  });

  it('words every test relation and its basis as the comment does', () => {
    const imports = report.tests.filter((t) => t.relation !== 'name-match');
    expect(imports.map((t) => `${relationSentence(t)} · ${BASIS_PHRASE[t.basis]}`)).toEqual(
      section(comment, /^#### By import/).slice(0, imports.length),
    );
    const names = report.tests.filter((t) => t.relation === 'name-match');
    expect([
      ...names.map((t) => `${relationSentence(t)} · ${BASIS_PHRASE[t.basis]}`),
      ...heuristicLines(report).map((h) => `${h.text} · heuristic (${h.on})`),
    ]).toEqual(section(comment, /^#### By heuristic/));
  });

  it('words every changed module no test imports as the comment does', () => {
    expect(report.no_importing_test.map(untestedLine)).toEqual(
      section(comment, /^#### Changed modules no test imports/),
    );
  });

  it('words every limitation as the comment does', () => {
    expect(limitationLines(report)).toEqual(section(comment, /^### Limitations/));
  });
});

describe('the file cap (C13.2)', () => {
  it('says how many Python files were found and analysed, as the comment does', () => {
    const raw = JSON.parse(readFileSync(join(GOLDEN, 'pair', 'report.json'), 'utf8'));
    raw.diagnostics.push({
      code: 'too-many-files',
      detail: '50001',
      line: null,
      path: null,
      severity: 'warning',
    });
    raw.limitations = [...raw.limitations, { code: 'too-many-files', count: 1 }].sort(
      (a: { code: string }, b: { code: string }) => (a.code < b.code ? -1 : 1),
    );
    raw.stats.python_files = 20000;
    const parsed = parseReport(JSON.stringify(raw));
    if (!parsed.ok) throw new Error(parsed.problem.kind);
    expect(limitationLines(parsed.report)).toContain(
      'The Python file count passed the limit; the rest were not analysed (too-many-files): 50,001 Python files found, 20,000 analysed.',
    );
  });
});
