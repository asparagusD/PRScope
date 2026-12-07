// The score as the explorer draws it: segment lengths are factor points and add up to the
// score on every sample and golden; a floor is a visible lift; the thresholds and the words
// are the Python reporter's own (policy.py, reporting/risk.py, as the goldens print them).
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import {
  DEFAULT_WEIGHTS,
  FACTOR_TITLE,
  LEVEL_FROM,
  levelOf,
  SCORE_STATEMENT,
  scoreModel,
} from './score';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '../../..');
const SAMPLES = join(ROOT, 'web/samples');
const GOLDEN = join(ROOT, 'tests/golden');

const parse = (text: string, name: string): Report => {
  const result = parseReport(text);
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};
const samples = readdirSync(SAMPLES)
  .filter((f) => f.endsWith('.json'))
  .sort()
  .map((f) => [f, parse(readFileSync(join(SAMPLES, f), 'utf8'), f)] as const);
const goldens = readdirSync(GOLDEN)
  .sort()
  .filter((d) => existsSync(join(GOLDEN, d, 'report.json')))
  .map((d) => ({
    name: d,
    report: parse(readFileSync(join(GOLDEN, d, 'report.json'), 'utf8'), d),
    comment: readFileSync(join(GOLDEN, d, 'comment.md'), 'utf8'),
  }));

describe.each([...samples, ...goldens.map((g) => [`golden ${g.name}`, g.report] as const)])(
  'the score of %s',
  (_, report) => {
    const model = scoreModel(report);
    const risk = report.risk;

    it('has segments as long as their points, adding up to the score', () => {
      if (risk === null || model === null) return expect(model).toBeNull();
      for (const segment of model.segments) {
        const factor = risk.factors.find((f) => f.id === segment.id);
        expect(segment.end - segment.start).toBe(factor?.points);
        expect(segment.points).toBe(factor?.points);
      }
      const sum = model.segments.reduce((total, s) => total + s.points, 0);
      expect(sum).toBe(risk.factors.reduce((total, f) => total + f.points, 0));
      expect(sum).toBe(risk.pre_floor);
      expect(sum + (model.lift ? model.lift.to - model.lift.from : 0)).toBe(risk.score);
      expect(model.segments.at(-1)?.end ?? 0).toBe(sum);
    });

    it('orders segments largest first, ties in factor order, and drops none with points', () => {
      if (model === null) return;
      for (let i = 1; i < model.segments.length; i++) {
        const [a, b] = [model.segments[i - 1], model.segments[i]];
        expect(
          a && b && (a.points > b.points || (a.points === b.points && a.index < b.index)),
        ).toBe(true);
      }
      expect(model.segments).toHaveLength(model.rows.filter((r) => r.points > 0).length);
    });

    it('lists all six factors in order, including those that scored nothing', () => {
      if (model === null) return;
      expect(model.rows.map((r) => r.index)).toEqual([1, 2, 3, 4, 5, 6]);
    });

    it("puts the score in the report's own level", () => {
      if (risk === null || risk.note !== null) return;
      expect(levelOf(risk.score)).toBe(risk.level);
    });
  },
);

describe('a floor', () => {
  const base = samples.find(([name]) => name === 'deleted-module.json')?.[1] as Report;
  const risk = base.risk as NonNullable<Report['risk']>;
  // The factors reach 12; the import-no-longer-resolves floor lifts the score to 30.
  const lifted = {
    ...base,
    risk: {
      ...risk,
      factors: risk.factors.map((f) => ({
        ...f,
        points: f.id === 'direct_reach' ? 8 : f.id === 'change_breadth' ? 4 : 0,
      })),
      pre_floor: 12,
      score: 30,
      level: 'medium' as const,
    },
  } as Report;

  it('is a lift from the factors to the score, with its reason', () => {
    const model = scoreModel(lifted);
    expect(model?.lift).toEqual({ from: 12, to: 30 });
    expect(model?.floors).toEqual([
      'An import no longer resolves, so the score is at least 30 (medium).',
    ]);
  });

  it('draws no lift when the factors already pass it, but still says it applied', () => {
    const model = scoreModel(base);
    expect(model?.lift).toBeNull();
    expect(model?.floors).toHaveLength(1);
  });
});

describe('parity with the Python reporter', () => {
  const policy = readFileSync(join(ROOT, 'src/prscope/model/policy.py'), 'utf8');

  it('uses the fixed thresholds and default weights of RiskPolicy', () => {
    expect(policy).toMatch(new RegExp(`medium_at: int = ${LEVEL_FROM.medium}\\b`));
    expect(policy).toMatch(new RegExp(`high_at: int = ${LEVEL_FROM.high}\\b`));
    for (const [id, weight] of Object.entries(DEFAULT_WEIGHTS))
      expect(policy).toContain(`("${id}", ${weight}),`);
  });

  /** A golden table cell back to plain text: <code> and HTML entities undone. */
  const plain = (cell: string) =>
    cell
      .replace(/<\/?code>/g, '')
      .replace(/&#(\d+);/g, (_, code: string) => String.fromCodePoint(Number(code)))
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&quot;/g, '"')
      .replace(/&amp;/g, '&')
      .trim();

  it.each(goldens)(
    'words each factor and floor as the $name comment does',
    ({ report, comment }) => {
      const model = scoreModel(report);
      if (model === null || model.unscored) return;
      const titles = new Set(Object.values(FACTOR_TITLE));
      const rows = comment
        .split('\n')
        .map((line) => line.split(' | ').map((c) => c.replace(/^\| ?| ?\|$/g, '')))
        .filter((cells) => cells.length === 4 && titles.has(cells[0] ?? ''));
      expect(rows).toHaveLength(6);
      // Each factor's reason is in the collapsed "Why each factor scored" list (ADR-0064).
      const reasons = new Map(
        comment
          .split('\n')
          .filter((line) => line.startsWith('- '))
          .map((line) => line.slice(2).split(': '))
          .filter(([title]) => titles.has(title ?? ''))
          .map(([title, ...rest]) => [title ?? '', rest.join(': ')]),
      );
      expect(reasons.size).toBe(6);
      for (const [title, , weight, points] of rows) {
        const row = model.rows.find((r) => r.title === title);
        expect(row?.reason).toBe(plain(reasons.get(title ?? '') ?? ''));
        expect(String(row?.weight)).toBe(weight);
        expect(String(row?.points)).toBe(points);
      }
      for (const sentence of model.floors) expect(comment).toContain(sentence);
      expect(comment).toContain(`> ${SCORE_STATEMENT}`);
    },
  );
});
