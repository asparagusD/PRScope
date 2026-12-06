// The List view's data (handoff E05): the plot's full equivalent as tables, one per tab. Every
// row is a report record; filters only hide rows, and every count is a count of rows, so a
// filtered number is always "shown of total" from the same records (honest-impact). Sorting is
// total and deterministic: ties fall back to the path in code-point order, then the row id.
import type { PlotInput } from '$web/plot/layout';
import { BASES, type Basis } from '$web/ui/marks/basis';
import type { Report } from './data/report.gen';
import type { PlotModule, View } from './data/view';
import { legsFor } from './inspect';

export const LIST_TABS = ['changed', 'direct', 'transitive', 'tests', 'findings'] as const;
export type ListTab = (typeof LIST_TABS)[number];

export const TAB_LABEL: Readonly<Record<ListTab, string>> = {
  changed: 'Changed files',
  direct: 'Direct',
  transitive: 'Transitive',
  tests: 'Tests',
  findings: 'Findings',
};

export type SortKey = 'path' | 'hops' | 'basis' | 'via' | 'origin' | 'change' | 'severity';
export interface Sort {
  readonly key: SortKey;
  readonly dir: 'asc' | 'desc';
}

/** Transitive dependents read deepest first (E05); every other table reads by path. */
export const DEFAULT_SORT: Readonly<Record<ListTab, Sort>> = {
  changed: { key: 'path', dir: 'asc' },
  direct: { key: 'path', dir: 'asc' },
  transitive: { key: 'hops', dir: 'desc' },
  tests: { key: 'hops', dir: 'asc' },
  findings: { key: 'path', dir: 'asc' },
};

export interface Column {
  readonly key: SortKey;
  readonly label: string;
  readonly numeric?: boolean;
}

export const COLUMNS: Readonly<Record<ListTab, readonly Column[]>> = {
  changed: [
    { key: 'path', label: 'File' },
    { key: 'change', label: 'Change' },
  ],
  direct: dependentColumns(),
  transitive: dependentColumns(),
  tests: [
    { key: 'path', label: 'Test' },
    { key: 'hops', label: 'Hops', numeric: true },
    { key: 'basis', label: 'Basis' },
    { key: 'via', label: 'Related by' },
    { key: 'origin', label: 'Origin' },
  ],
  findings: [
    { key: 'path', label: 'Subject' },
    { key: 'change', label: 'Finding' },
    { key: 'severity', label: 'Severity' },
  ],
};

function dependentColumns(): readonly Column[] {
  return [
    { key: 'path', label: 'Module' },
    { key: 'hops', label: 'Hops', numeric: true },
    { key: 'basis', label: 'Basis' },
    // E05: the chain ends at the changed file, so it needs no Origin column beside it.
    { key: 'via', label: 'Why it is here' },
  ];
}

export interface ListRow {
  /** The selection id the plot and the inspector share (m:path); findings use f:index. */
  readonly id: string;
  /** The selection this row makes (m:path), or null when nothing on the plot or in the
   *  inspector stands for it: a non-Python change, a finding about a file outside the graph. */
  readonly target: string | null;
  readonly path: string;
  readonly test: boolean;
  readonly changed: boolean;
  /** Null for a changed file (the origin) and for a test related by name only. */
  readonly hops: number | null;
  /** Null for a changed file: it is the change, not a claim about it. */
  readonly basis: Basis | null;
  /** The why-path after this row, as text ("line 16 → model/report.py:21"); "" for none. */
  readonly via: string;
  /** The changed file the path ends at. */
  readonly origin: string | null;
  /** Changed: "modified +25 −0". Findings: the finding in words. */
  readonly change: string;
  readonly severity: string | null;
}

export interface Filters {
  /** Bases switched off. Hiding a basis is a filter, never a claim about it. */
  readonly hidden: ReadonlySet<Basis>;
  readonly tests: boolean;
  /** Path substring, compared case-insensitively. */
  readonly query: string;
}

export const NO_FILTERS: Filters = { hidden: new Set(), tests: true, query: '' };

const byCodePoint = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);
const ARROW = ' → ';
const MINUS = '−';

export const FINDING_TITLE: Readonly<Record<Report['findings'][number]['code'], string>> = {
  'import-no-longer-resolves': 'An import no longer resolves',
  'import-dropped-in-change': 'An import was removed',
  'config-changed-in-pr': 'PRScope configuration changed',
  'dynamic-import-in-change': 'A dynamic import in the change',
  'init-changed': 'A package __init__ changed',
  'packaging-changed': 'Packaging changed',
  'parse-failed-in-change': 'A changed file could not be parsed',
};

/** "line 16 → model/report.py:21 → model/report_schema.py:23": the row's own import line,
 *  then each step before the changed file with its import line; "…" marks a cut path. */
/** The last two parts of a path ("model/report.py"), as the plot labels a mark. */
const short = (path: string) => path.split('/').slice(-2).join('/');

/** E05's "Why it is here": "line 21 → model/report.py:21 → model/policy.py", from the module's
 *  own import line to the changed file it reaches, in short names (the Module column and the
 *  inspector give the whole paths). */
function viaOf(report: Report, why: readonly string[], hops: number): string {
  const legs = legsFor(report, why, hops);
  if (legs.length === 0) return '';
  const own = legs[0]?.line;
  const parts = [own === null || own === undefined ? 'line ?' : `line ${own}`];
  for (const leg of legs.slice(1)) {
    if (leg.elided) parts.push(`… ${leg.elided} more`);
    else parts.push(short(leg.importer) + (leg.line === null ? '' : `:${leg.line}`));
  }
  const origin = why.at(-1);
  if (origin !== undefined) parts.push(short(origin));
  return parts.join(ARROW);
}

const RELATION: Readonly<Record<Report['tests'][number]['relation'], string>> = {
  'imports-changed': 'imports',
  'imports-affected': 'imports',
  'name-match': 'name matches',
};
const RELATION_RANK = { 'imports-changed': 0, 'imports-affected': 1, 'name-match': 2 } as const;
const basisRank = (b: Basis | null) => (b === null ? BASES.length : BASES.indexOf(b));

const cache = new WeakMap<View, Readonly<Record<ListTab, readonly ListRow[]>>>();

/** Every row of every tab, unfiltered, in path order. Built once per view. */
export function allRows(view: View): Readonly<Record<ListTab, readonly ListRow[]>> {
  const hit = cache.get(view);
  if (hit) return hit;
  const report = view.report;
  const roleOf = (path: string) => view.byPath.get(path)?.role ?? 'source';

  const changed = report.changed.map((file): ListRow => {
    const lines =
      file.lines_added === null || file.lines_removed === null
        ? ''
        : ` +${file.lines_added} ${MINUS}${file.lines_removed}`;
    return {
      id: `m:${file.path}`,
      target: file.is_python ? `m:${file.path}` : null,
      path: file.path,
      test: file.role === 'test',
      changed: true,
      hops: null,
      basis: null,
      via: '',
      origin: null,
      change: `${file.kind}${lines}`,
      severity: null,
    };
  });

  const dependent = report.affected.map((record): ListRow => ({
    id: `m:${record.path}`,
    target: `m:${record.path}`,
    path: record.path,
    test: roleOf(record.path) === 'test',
    changed: false,
    hops: record.hops,
    basis: record.basis,
    via: viaOf(report, record.why, record.hops),
    origin: record.why.at(-1) ?? null,
    change: '',
    severity: null,
  }));

  // One row per test file: its nearest, then strongest, record (as the plot places it).
  type TestRecord = Report['tests'][number];
  const hopsOf = (t: TestRecord) => t.hops ?? Number.MAX_SAFE_INTEGER;
  const nearer = (a: TestRecord, b: TestRecord) =>
    hopsOf(a) - hopsOf(b) ||
    basisRank(a.basis) - basisRank(b.basis) ||
    RELATION_RANK[a.relation] - RELATION_RANK[b.relation] ||
    byCodePoint(a.subject, b.subject);
  const best = new Map<string, TestRecord>();
  for (const test of report.tests) {
    const old = best.get(test.path);
    if (old === undefined || nearer(test, old) < 0) best.set(test.path, test);
  }
  const tests = [...best.values()].map((test): ListRow => ({
    id: `m:${test.path}`,
    // A test related by name only has no path to draw or explain.
    target: test.hops === null ? null : `m:${test.path}`,
    path: test.path,
    test: true,
    changed: false,
    hops: test.hops,
    basis: test.basis,
    via: `${RELATION[test.relation]} ${test.subject}`,
    origin: test.relation === 'name-match' ? null : (test.why.at(-1) ?? null),
    change: '',
    severity: null,
  }));

  const findings = report.findings.map((finding, index): ListRow => ({
    id: `f:${index}`,
    target: view.byPath.has(finding.subject) ? `m:${finding.subject}` : null,
    path: finding.subject,
    // Lettering a test needs its basis-drawn square; a finding has no basis, so its
    // subject is set upright and the finding names it.
    test: false,
    changed: false,
    hops: null,
    basis: null,
    via: '',
    origin: null,
    change: FINDING_TITLE[finding.code],
    severity: finding.severity,
  }));

  const byPath = (rows: ListRow[]) =>
    rows.sort((a, b) => byCodePoint(a.path, b.path) || byCodePoint(a.id, b.id));
  const result = {
    changed: byPath(changed),
    direct: byPath(dependent.filter((row) => row.hops === 1)),
    transitive: byPath(dependent.filter((row) => (row.hops ?? 0) > 1)),
    tests: byPath(tests),
    findings: byPath(findings),
  };
  cache.set(view, result);
  return result;
}

export const normalQuery = (query: string): string => query.trim().toLowerCase();

/** Whether a row survives the filters. Changed files and findings carry no basis, so basis
 *  chips never hide them; the tests chip hides test rows among dependents and tests. */
export function passes(row: ListRow, tab: ListTab, filters: Filters): boolean {
  const query = normalQuery(filters.query);
  if (query !== '' && !row.path.toLowerCase().includes(query)) return false;
  if (tab === 'changed' || tab === 'findings') return true;
  if (row.basis !== null && filters.hidden.has(row.basis)) return false;
  // The Tests table lists its test files whatever Show tests says (E05).
  return tab === 'tests' || filters.tests || !row.test;
}

export function rowsFor(view: View, tab: ListTab, filters: Filters, sort: Sort): ListRow[] {
  return sortRows(
    allRows(view)[tab].filter((row) => passes(row, tab, filters)),
    sort,
  );
}

const SEVERITY_RANK: Readonly<Record<string, number>> = { notice: 0, info: 1 };

function compareBy(key: SortKey, a: ListRow, b: ListRow): number {
  switch (key) {
    case 'path':
      return byCodePoint(a.path, b.path);
    case 'hops':
      return (a.hops ?? Infinity) - (b.hops ?? Infinity);
    case 'basis':
      return basisRank(a.basis) - basisRank(b.basis);
    case 'via':
      return byCodePoint(a.via, b.via);
    case 'origin':
      return byCodePoint(a.origin ?? '\u{10FFFF}', b.origin ?? '\u{10FFFF}');
    case 'change':
      return byCodePoint(a.change, b.change);
    case 'severity':
      return (SEVERITY_RANK[a.severity ?? ''] ?? 2) - (SEVERITY_RANK[b.severity ?? ''] ?? 2);
  }
}

/** Sorts by the key, then path, then id, so equal keys never depend on input order. Missing
 *  values (no hops, no origin) sort last in either direction. */
export function sortRows(rows: readonly ListRow[], sort: Sort): ListRow[] {
  const sign = sort.dir === 'asc' ? 1 : -1;
  const missing = (row: ListRow) =>
    (sort.key === 'hops' && row.hops === null) ||
    (sort.key === 'origin' && row.origin === null) ||
    (sort.key === 'basis' && row.basis === null);
  return [...rows].sort(
    (a, b) =>
      Number(missing(a)) - Number(missing(b)) ||
      sign * compareBy(sort.key, a, b) ||
      byCodePoint(a.path, b.path) ||
      byCodePoint(a.id, b.id),
  );
}

export interface Count {
  readonly shown: number;
  readonly total: number;
}

export function tabCounts(view: View, filters: Filters): Readonly<Record<ListTab, Count>> {
  const rows = allRows(view);
  const count = (tab: ListTab): Count => ({
    shown: rows[tab].filter((row) => passes(row, tab, filters)).length,
    total: rows[tab].length,
  });
  return {
    changed: count('changed'),
    direct: count('direct'),
    transitive: count('transitive'),
    tests: count('tests'),
    findings: count('findings'),
  };
}

/** A chip's count: the rows carrying its basis among dependents (and tests, when shown) that
 *  pass the search and tests filters. The chip's own switch does not change its count, so an
 *  off chip still says how many rows it hides. */
export function basisCounts(view: View, filters: Filters): Readonly<Record<Basis, number>> {
  const rows = allRows(view);
  const open: Filters = { ...filters, hidden: new Set() };
  const ids: Record<Basis, Set<string>> = {
    confirmed: new Set(),
    conditional: new Set(),
    heuristic: new Set(),
    'not-analysed': new Set(),
  };
  for (const tab of ['direct', 'transitive', 'tests'] as const) {
    if (tab === 'tests' && !filters.tests) continue;
    for (const row of rows[tab]) {
      if (row.basis !== null && passes(row, tab, open)) ids[row.basis].add(row.id);
    }
  }
  return {
    confirmed: ids.confirmed.size,
    conditional: ids.conditional.size,
    heuristic: ids.heuristic.size,
    'not-analysed': ids['not-analysed'].size,
  };
}

/** The tests chip's count: test files in the Tests table that pass the basis and search
 *  filters, whether or not tests are shown. */
export function testCount(view: View, filters: Filters): Count {
  const rows = allRows(view).tests;
  const shown = rows.filter((row) => passes(row, 'tests', { ...filters, tests: true })).length;
  return { shown, total: rows.length };
}

/** The plot's input with hidden bases and, when tests are off, test files removed. The change
 *  is never removed: it is the centre every other mark is measured from. Search does not
 *  remove marks; it dims them (Plot's `query`), so the sheet keeps its shape while typing. */
export function plotInputFor(view: View, filters: Filters): PlotInput {
  const keep = (m: PlotModule) =>
    m.changed ||
    ((m.basis === null || !filters.hidden.has(m.basis)) && (filters.tests || m.role !== 'test'));
  const keepTest = (t: { basis: Basis }) => filters.tests && !filters.hidden.has(t.basis);
  return {
    rings: view.rings.map((ring) => ({ modules: ring.modules.filter(keep) })),
    tests: {
      importsChanged: view.tests.importsChanged.filter(keepTest),
      importsAffected: view.tests.importsAffected.filter(keepTest),
      nameMatch: view.tests.nameMatch.filter(keepTest),
    },
  };
}
