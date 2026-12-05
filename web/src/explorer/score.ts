// Potential change impact as the explorer shows it (handoff E06): the scale's segments, the
// floor's lift, the bands and the factor table, all from the report's risk record. The words
// are reporting/risk.py's, kept equal by score-words.test.ts against the goldens; nothing here
// adds a claim the report does not make (honest-impact 7).
import type { Report } from './data/report.gen';

type Risk = NonNullable<Report['risk']>;
type Factor = Risk['factors'][number];
type Floor = Risk['floors'][number];
export type FactorId = Factor['id'];
export type Level = Risk['level'];

/** The six factors in RISK_MODEL order; the table and the factor numbers follow it. */
export const FACTOR_ORDER: readonly FactorId[] = [
  'direct_reach',
  'transitive_reach',
  'hub_position',
  'change_breadth',
  'test_gap',
  'structural_flags',
];

export const FACTOR_TITLE: Readonly<Record<FactorId, string>> = {
  direct_reach: 'Direct reach',
  transitive_reach: 'Transitive reach',
  hub_position: 'Hub position',
  change_breadth: 'Change breadth',
  test_gap: 'Test gap',
  structural_flags: 'Structural flags',
};

/** Level thresholds: medium from 30, high from 60. Fixed by SPEC §5 F5 and not configurable
 *  (RiskPolicy.medium_at, high_at; score.test.ts reads them from policy.py), and every
 *  sample's level is checked against them, so these are the report's own thresholds. */
export const LEVEL_FROM = { medium: 30, high: 60 } as const;

/** PRScope's default weights (RiskPolicy.weights), to say when a repository changed them. */
export const DEFAULT_WEIGHTS: Readonly<Record<FactorId, number>> = {
  direct_reach: 25,
  transitive_reach: 20,
  hub_position: 15,
  change_breadth: 10,
  test_gap: 15,
  structural_flags: 15,
};

/** RISK_MODEL §1, verbatim, as every report prints it. */
export const SCORE_STATEMENT =
  "Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.";

export const NO_SOURCE_CHANGE = 'No Python source module changed; no impact was scored.';

/** How each factor's points grow (analysis/risk.py `_fraction`), as one note. */
export const METHOD_NOTE =
  "Direct reach and change breadth grow in log steps (bit length) up to their caps, so half the raw value earns more than half the points. Transitive reach, hub position, test gap and structural flags grow in a straight line up to their caps. Each factor's points are rounded down once.";

const CONFIG_WORDS: Readonly<Record<Report['config']['source'], string>> = {
  'merge-base:pyproject.toml': 'pyproject.toml at the merge-base',
  defaults: 'defaults',
  cli: 'a local file (--config)',
};

const n = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** One sentence per factor, from its id and details: reporting/risk.py `reason_sentence`. */
export function reasonSentence(factor: Factor): string {
  const d: Record<string, number> = {};
  for (const [key, value] of Object.entries(factor.detail)) {
    if (value !== undefined && /^[0-9]+$/.test(value)) d[key] = Number(value);
  }
  const verb = factor.raw === 1 ? 'imports' : 'import';
  switch (factor.id) {
    case 'direct_reach': {
      const conditional = d['conditional'] ?? 0;
      const extra = conditional ? ` (${conditional} of them conditionally)` : '';
      return `${n(factor.raw, 'module', 'modules')} ${verb} a changed module directly${extra}.`;
    }
    case 'transitive_reach': {
      const through = d['through_package_init'] ?? 0;
      const extra = through ? ` (${through} of them only through package initialisation)` : '';
      return `${factor.raw} of ${n(d['population'] ?? 0, 'source module', 'source modules')} ${verb} a changed module directly or through other modules${extra}.`;
    }
    case 'hub_position': {
      const [subject] = factor.subjects;
      if (subject === undefined) return 'No changed source module to rank.';
      const also = d['also_changed'] ?? 0;
      return (
        `${subject} is imported by ${n(d['fan_in'] ?? 0, 'module', 'modules')}; ` +
        `${factor.raw} of the ${d['others'] ?? 0} other source modules are imported by fewer` +
        (also ? ` or changed with it (${also} of them counted as changed).` : '.')
      );
    }
    case 'change_breadth':
      return `${n(factor.raw, 'Python source module', 'Python source modules')} changed.`;
    case 'test_gap':
      if ((d['live'] ?? 0) === 0)
        return 'No changed source module is left at head for a test to import.';
      if (factor.raw === 0) return 'Every changed source module has a test file that imports it.';
      if (factor.raw === 1) return '1 changed source module has no test file that imports it.';
      return `${factor.raw} changed source modules have no test file that imports them.`;
    case 'structural_flags':
      if (factor.subjects.length === 0) return 'No structural flags.';
      return `Flags: ${factor.subjects.map((s) => s.replaceAll('_', '-')).join(', ')}.`;
  }
}

/** reporting/risk.py `_floor_sentence`. */
export function floorSentence(floor: Floor): string {
  const atLeast = `at least ${floor.minimum} (${floor.minimum_level})`;
  if (floor.id === 'analysis-truncated')
    return `Analysis truncated: the score is a lower bound, and ${atLeast}.`;
  return `An import no longer resolves, so the score is ${atLeast}.`;
}

export const levelOf = (score: number): Level =>
  score >= LEVEL_FROM.high ? 'high' : score >= LEVEL_FROM.medium ? 'medium' : 'low';

export interface Segment {
  readonly id: FactorId;
  /** The factor's number in the table, 1 to 6. */
  readonly index: number;
  readonly title: string;
  readonly points: number;
  /** Where it starts and ends on the 0-100 scale. */
  readonly start: number;
  readonly end: number;
}

export interface FactorRow {
  readonly id: FactorId;
  readonly index: number;
  readonly title: string;
  readonly raw: number;
  /** The raw value at which the factor reaches its weight ("full at"). */
  readonly saturation: number;
  readonly weight: number;
  readonly points: number;
  readonly reason: string;
  /** The factor's inputs as the report gives them ("population 73"), sorted by name. */
  readonly inputs: readonly string[];
}

export interface Band {
  readonly level: Level;
  readonly from: number;
  readonly to: number;
}

export interface ScoreModel {
  readonly score: number;
  /** The factors' sum before any floor. */
  readonly preFloor: number;
  readonly level: Level;
  readonly lowerBound: boolean;
  /** Set when no Python source module changed: nothing was scored. */
  readonly unscored: boolean;
  /** Factors with points, largest first, ties in factor order; lengths are their points. */
  readonly segments: readonly Segment[];
  /** A floor that raised the score: the hollow lift from the factors' sum to the score. */
  readonly lift: { readonly from: number; readonly to: number } | null;
  /** One sentence per applied floor; empty when none applied. */
  readonly floors: readonly string[];
  readonly rows: readonly FactorRow[];
  readonly bands: readonly Band[];
  /** Where the configuration came from, and whether the weights are the defaults. */
  readonly configuration: string;
  readonly customWeights: boolean;
}

export const BANDS: readonly Band[] = [
  { level: 'low', from: 0, to: LEVEL_FROM.medium },
  { level: 'medium', from: LEVEL_FROM.medium, to: LEVEL_FROM.high },
  { level: 'high', from: LEVEL_FROM.high, to: 100 },
];

/** The score as data, or null when the report has no risk record. */
export function scoreModel(report: Report): ScoreModel | null {
  const risk = report.risk;
  if (risk === null) return null;
  const byId = new Map(risk.factors.map((f) => [f.id, f]));
  const rows = FACTOR_ORDER.flatMap((id, i): FactorRow[] => {
    const f = byId.get(id);
    if (!f) return [];
    return [
      {
        id,
        index: i + 1,
        title: FACTOR_TITLE[id],
        raw: f.raw,
        saturation: f.saturation,
        weight: f.weight,
        points: f.points,
        reason: reasonSentence(f),
        inputs: Object.entries(f.detail)
          .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
          .map(([key, value]) => `${key.replaceAll('_', ' ')} ${value ?? ''}`.trim()),
      },
    ];
  });
  const ordered = rows
    .filter((r) => r.points > 0)
    .sort((a, b) => b.points - a.points || a.index - b.index);
  let at = 0;
  const segments = ordered.map((r): Segment => {
    const start = at;
    at += r.points;
    return { id: r.id, index: r.index, title: r.title, points: r.points, start, end: at };
  });
  const lift = risk.score > at ? { from: at, to: risk.score } : null;
  const customWeights = rows.some((r) => r.weight !== DEFAULT_WEIGHTS[r.id]);
  return {
    score: risk.score,
    preFloor: risk.pre_floor,
    level: risk.level,
    lowerBound: risk.lower_bound,
    unscored: risk.note === 'no-python-source-change',
    segments,
    lift,
    floors: risk.floors.filter((f) => f.applied).map(floorSentence),
    rows,
    bands: BANDS,
    configuration: CONFIG_WORDS[report.config.source],
    customWeights,
  };
}
