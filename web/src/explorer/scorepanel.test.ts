// The score panel in jsdom: what the score is not is always in view; the full panel lists
// all six factors, zero points included; the drawn segments add up to the score; a floor is
// a named lift; repository weights are said.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { SCORE_STATEMENT, scoreModel } from './score';
import ScorePanel from './ScorePanel.svelte';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};
const NAMES = readdirSync(SAMPLES)
  .filter((f) => f.endsWith('.json'))
  .sort();

const drawn = (container: HTMLElement) =>
  [...container.querySelectorAll<HTMLElement>('.segment, .lift')].reduce(
    (sum, el) => sum + Number(el.dataset['points']),
    0,
  );

describe.each(NAMES)('the score panel for %s', (name) => {
  const report = read(name);
  const model = scoreModel(report);

  it('keeps what the score is not in view, beside the number and level', () => {
    const { container } = render(ScorePanel, { model });
    expect(container.textContent).toContain(
      'It is not the chance that the change contains a defect',
    );
    if (model && !model.unscored) {
      expect(container.querySelector('.number')?.textContent).toBe(String(model.score));
      expect(screen.getByRole('img', { name: /^Level / })).toBeInTheDocument();
      expect(drawn(container)).toBe(model.score);
    }
  });

  it('in full lists all six factors, the statement and the configuration', () => {
    const { container } = render(ScorePanel, { model, full: true });
    expect(container.textContent).toContain(SCORE_STATEMENT);
    if (!model || model.unscored) return;
    const rows = container.querySelectorAll('tbody tr[data-factor]');
    expect(rows).toHaveLength(6);
    const points = [...rows].reduce(
      (sum, r) => sum + Number((r as HTMLElement).dataset['points']),
      0,
    );
    expect(points).toBe(model.preFloor);
    expect(container.textContent).toContain(`Configuration: ${model.configuration}.`);
    expect(drawn(container)).toBe(model.score);
  });
});

describe('the floor and the configuration', () => {
  const base = read('deleted-module.json');
  const risk = base.risk as NonNullable<Report['risk']>;

  it('draws a floor as a named lift and lists it under the sum', () => {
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
    const { container } = render(ScorePanel, { model: scoreModel(lifted), full: true });
    const lift = container.querySelector<HTMLElement>('.lift');
    expect(lift?.dataset['points']).toBe('18');
    expect(lift?.textContent).toBe('floor');
    const foot = container.querySelector('tfoot') as HTMLElement;
    expect(within(foot).getByRole('rowheader', { name: 'Floor lift' })).toBeInTheDocument();
    expect(container.textContent).toContain(
      'An import no longer resolves, so the score is at least 30 (medium).',
    );
  });

  it("says when the weights are the repository's own", () => {
    const custom = {
      ...base,
      config: { ...base.config, source: 'merge-base:pyproject.toml' as const },
      risk: {
        ...risk,
        factors: risk.factors.map((f) => ({
          ...f,
          weight: f.id === 'direct_reach' ? 35 : f.id === 'test_gap' ? 5 : f.weight,
        })),
      },
    } as Report;
    const { container } = render(ScorePanel, { model: scoreModel(custom), full: true });
    expect(container.textContent).toContain('Configuration: pyproject.toml at the merge-base.');
    expect(container.textContent).toContain(
      "These weights come from the repository's configuration",
    );
  });

  it('says plainly when the report has no score', () => {
    render(ScorePanel, { model: null });
    expect(screen.getByText('This report has no score.')).toBeInTheDocument();
  });
});

describe('segment labels say what is in view (CRITIQUE-2 #4)', () => {
  const model = scoreModel(read('prscope-c8.json'));
  const labels = (container: HTMLElement) =>
    [...container.querySelectorAll<HTMLElement>('.segment')].map((el) => ({
      text: el.querySelector('.label')?.textContent?.trim() ?? '',
      points: el.dataset['points'] ?? '',
    }));

  it('the side column labels each segment wide enough for one with its points', () => {
    const { container } = render(ScorePanel, { model });
    const shown = labels(container).filter((l) => l.text !== '');
    expect(shown.length).toBeGreaterThan(0);
    for (const l of shown) expect(l.text).toBe(l.points);
  });

  it('the full panel, beside the factor table, labels them with factor numbers', () => {
    const { container } = render(ScorePanel, { model, full: true });
    const numbers = new Set(model?.rows.map((r) => String(r.index)));
    for (const l of labels(container).filter((x) => x.text !== ''))
      expect(numbers.has(l.text)).toBe(true);
  });
});
