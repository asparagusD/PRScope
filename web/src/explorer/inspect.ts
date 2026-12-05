// What the inspector says about one selected stop, as plain data (handoff E02), and the course
// line the plot draws for it. Everything comes from the report: the legs are the record's own
// why-path, each leg's basis and line come from the report's graph (never guessed), and a gap
// in the report is said, not filled (honest-impact).
import type { Basis } from '$web/ui/marks/basis';
import { courseLine, type Layout, type Leg } from '$web/plot/layout';
import type { Report } from './data/report.gen';
import type { View } from './data/view';
import { githubFileUrl } from './link';

type Note = Report['affected'][number]['why_notes'][number];
type EdgeBasis = 'confirmed' | 'conditional';

export interface LegRow {
  /** Hops from the change at the importer; null across a cut in a long path. */
  readonly hop: number | null;
  readonly importer: string;
  readonly imported: string;
  /** The imported file's module name, under its nearest root, when the graph has it. */
  readonly module: string | null;
  readonly line: number | null;
  readonly basis: EdgeBasis | null;
  readonly kind: 'import' | 'package-init' | null;
  /** The steps the report left out of a long path (ADR-0028); 0 for an ordinary leg. */
  readonly elided: number;
}

export interface Inspection {
  readonly id: string;
  readonly kind: 'module' | 'test' | 'changed';
  readonly path: string;
  readonly role: 'source' | 'test' | 'other';
  readonly hops: number;
  /** The record's basis: the strongest evidence over its paths. Null for the change. */
  readonly basis: Basis | null;
  /** One sentence on the shown path's basis, in plain words. */
  readonly reason: string;
  /** From the module to the change, as E02 lists them. */
  readonly legs: readonly LegRow[];
  /** The changed file the path ends at. */
  readonly origin: {
    readonly path: string;
    readonly kind: Report['changed'][number]['kind'];
    readonly added: number | null;
    readonly removed: number | null;
  } | null;
  /** Changed files this one reaches (the record's origin_count). */
  readonly reaches: number;
  /** Distinct files that import this one directly in the report's graph. */
  readonly importers: number;
  readonly diagnostics: readonly {
    readonly code: string;
    readonly line: number | null;
    readonly detail: string;
  }[];
  /** A stronger path at a greater distance, when the report gives one. */
  readonly strongest: {
    readonly basis: Basis;
    readonly hops: number;
    readonly path: readonly string[];
  } | null;
  /** Every followed path runs through package __init__ files or type-checking imports. */
  readonly notScored: 'package-init' | 'type-checking' | null;
  readonly link: string | null;
  /** The repository the link points into, shown in its words (ADR-0044). */
  readonly repository: string | null;
  readonly notices: readonly string[];
}

const NOTE_WORDS: Readonly<Record<Note, string>> = {
  'type-checking': 'is inside TYPE_CHECKING',
  guarded: 'is inside a try or if block',
  local: 'is inside a function',
  lazy: 'is a lazy import',
  ambiguous: 'may resolve to more than one module',
  'dynamic-literal': 'is made by importlib with a literal name',
  'attribute-or-submodule': 'may import an attribute rather than the submodule',
  'package-init': 'passes through a package __init__',
};
const RANK: Readonly<Record<EdgeBasis, number>> = { confirmed: 1, conditional: 0 };

interface EdgeInfo {
  readonly basis: EdgeBasis;
  readonly line: number | null;
  readonly kind: 'import' | 'package-init';
}

const edgeCache = new WeakMap<Report, ReadonlyMap<string, EdgeInfo>>();
const key = (importer: string, imported: string) => `${importer}\u0000${imported}`;

/** The step between two files: the strongest edge, an import edge before a package-init edge
 *  of the same basis (DATA_MODEL §6). */
function edgesOf(report: Report): ReadonlyMap<string, EdgeInfo> {
  const cached = edgeCache.get(report);
  if (cached) return cached;
  const nodes = report.graph.nodes;
  const map = new Map<string, EdgeInfo>();
  for (const [src, dst, kind, basis, , lines] of report.graph.edges) {
    const k = key(nodes[src]?.path ?? '', nodes[dst]?.path ?? '');
    const old = map.get(k);
    const better =
      !old ||
      RANK[basis] > RANK[old.basis] ||
      (RANK[basis] === RANK[old.basis] && kind === 'import' && old.kind !== 'import');
    if (better) map.set(k, { basis, line: lines[0] ?? null, kind });
  }
  edgeCache.set(report, map);
  return map;
}

function nearestModule(modules: readonly string[]): string | null {
  const parts = (m: string) => m.split('.').length;
  return (
    [...modules].sort((a, b) => parts(a) - parts(b) || (a < b ? -1 : a > b ? 1 : 0))[0] ?? null
  );
}

const moduleCache = new WeakMap<Report, ReadonlyMap<string, string | null>>();

function modulesOf(report: Report): ReadonlyMap<string, string | null> {
  const cached = moduleCache.get(report);
  if (cached) return cached;
  const map = new Map(report.graph.nodes.map((n) => [n.path, nearestModule(n.modules)]));
  moduleCache.set(report, map);
  return map;
}

/** The legs of a why-path, from the module to the change; the List view's "via" reads them. */
export function legsFor(report: Report, why: readonly string[], hops: number): LegRow[] {
  const edges = edgesOf(report);
  const modules = modulesOf(report);
  const cut = why.length < hops + 1 ? Math.floor(why.length / 2) : -1;
  const trueIndex = (i: number) => (cut >= 0 && i >= cut ? i + hops + 1 - why.length : i);
  return why.slice(0, -1).map((importer, i) => {
    const imported = why[i + 1] as string;
    const elided = i + 1 === cut ? hops + 1 - why.length : 0;
    const edge = elided ? undefined : edges.get(key(importer, imported));
    return {
      hop: elided ? null : hops - trueIndex(i),
      importer,
      imported,
      module: modules.get(imported) ?? null,
      line: edge?.line ?? null,
      basis: edge?.basis ?? null,
      kind: edge?.kind ?? null,
      elided,
    };
  });
}

function reasonOf(record: Report['affected'][number] | null, whyBasis: Basis): string {
  if (whyBasis === 'confirmed')
    return 'Every step is a confirmed import, so the path is confirmed.';
  const edge = record?.limiting_edge;
  const notes = (record?.why_notes ?? []).map((n) => NOTE_WORDS[n]);
  const word =
    whyBasis === 'not-analysed' ? 'Not analysed' : whyBasis[0]?.toUpperCase() + whyBasis.slice(1);
  if (!edge) return `${word}: the weakest step on this path is ${whyBasis}.`;
  const why = notes.length ? notes.join(' and ') : `is ${edge.basis}`;
  return `${word}: the import at ${edge.src} line ${edge.line} ${why}.`;
}

const commitFor = (report: Report, status: string | null): string | null =>
  status === 'ghost' ? report.pull_request.merge_base : report.pull_request.head;

export function inspect(view: View, id: string): Inspection | null {
  if (!id.startsWith('m:')) return null;
  const path = id.slice(2);
  const report = view.report;
  const module = view.byPath.get(path);
  const node = report.graph.nodes.find((n) => n.path === path);
  const nodeIndex = report.graph.nodes.indexOf(node as (typeof report.graph.nodes)[number]);
  const importers =
    nodeIndex < 0
      ? 0
      : new Set(report.graph.edges.filter((e) => e[1] === nodeIndex).map((e) => e[0])).size;
  const diagnostics = report.diagnostics
    .filter((d) => d.path === path)
    .map((d) => ({ code: d.code, line: d.line, detail: d.detail }));
  const notices: string[] = [];
  if (report.graph.truncated) {
    notices.push(
      "The report's graph was cut to its size limit; a step outside it is listed but its import is not shown.",
    );
  }
  const link = githubFileUrl(
    report.pull_request.repository,
    commitFor(report, node?.status ?? null),
    path,
  );
  const changedFile = report.changed.find((c) => c.path === path);
  const repository = link ? report.pull_request.repository : null;
  const base = { id, path, importers, diagnostics, link, repository };

  if (module?.changed && changedFile) {
    return {
      ...base,
      kind: 'changed',
      role: changedFile.role,
      hops: 0,
      basis: null,
      reason: 'Changed in this pull request: the plot measures every other file from here.',
      legs: [],
      origin: {
        path,
        kind: changedFile.kind,
        added: changedFile.lines_added,
        removed: changedFile.lines_removed,
      },
      reaches: 0,
      strongest: null,
      notScored: null,
      notices,
    };
  }

  const record = report.affected.find((a) => a.path === path) ?? null;
  const test = record
    ? null
    : (report.tests.find((t) => t.path === path && t.hops !== null) ?? null);
  if (!record && !test) return null;
  const why = record?.why ?? test?.why ?? [];
  const hops = record?.hops ?? test?.hops ?? 0;
  const whyBasis = record?.why_basis ?? test?.basis ?? 'not-analysed';
  const legs = legsFor(report, why, hops);
  if (legs.some((l) => l.elided))
    notices.push(
      'The report keeps the first and last 16 files of a long path; the steps between are not listed.',
    );
  if (legs.some((l) => !l.elided && l.basis === null))
    notices.push(
      "A step's import is not in the report's graph, so its line and basis are not shown.",
    );
  const end = why.at(-1);
  const originFile = report.changed.find((c) => c.path === end || c.old_path === end);
  return {
    ...base,
    kind: record ? 'module' : 'test',
    role: module?.role ?? (record ? 'source' : 'test'),
    hops,
    basis: record?.basis ?? test?.basis ?? null,
    reason: reasonOf(record, whyBasis),
    legs,
    origin: originFile
      ? {
          path: end as string,
          kind: originFile.kind,
          added: originFile.lines_added,
          removed: originFile.lines_removed,
        }
      : null,
    reaches: record?.origin_count ?? 1,
    strongest:
      record?.strongest_why && record.strongest_hops !== null
        ? { basis: record.basis, hops: record.strongest_hops, path: record.strongest_why }
        : null,
    notScored: record?.package_init_only
      ? 'package-init'
      : record?.type_checking_only
        ? 'type-checking'
        : null,
    notices,
  };
}

/** The plot's course line for a selected stop: the inspector's legs, placed on the layout. */
export function courseFor(view: View, layout: Layout, id: string): Leg[] {
  const inspection = inspect(view, id);
  if (!inspection || inspection.kind === 'changed') return [];
  const edges = edgesOf(view.report);
  const why = [
    ...inspection.legs.map((l) => l.importer),
    inspection.legs.at(-1)?.imported ?? inspection.path,
  ];
  return courseLine(layout, why, inspection.hops, (importer, imported) => {
    const edge = edges.get(key(importer, imported));
    return edge && edge.line !== null ? { basis: edge.basis, line: edge.line } : null;
  });
}
