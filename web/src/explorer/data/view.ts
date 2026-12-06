// The view-model: what the explorer's screens need, derived from a checked Report only. It is
// the only thing components read. It adds no claim: every count is a count of report records,
// and a basis is copied, never combined (HC3). Everything is sorted (HC4).
import type { Report } from './report.gen';

export type Affected = Report['affected'][number];
export type TestImpact = Report['tests'][number];
export type Basis = Affected['basis'];
export type Role = Report['changed'][number]['role'];
type GraphNode = Report['graph']['nodes'][number];

/** Strongest first, the order every key and filter uses. */
export const BASES: readonly Basis[] = ['confirmed', 'conditional', 'heuristic', 'not-analysed'];

export interface PlotModule {
  readonly path: string;
  /** 0 for a changed file; otherwise the affected record's hops. */
  readonly hops: number;
  readonly changed: boolean;
  /** The affected record's basis. A changed file is the origin of the change and has none. */
  readonly basis: Basis | null;
  /** How far the file itself was analysed; null when the report's graph does not hold it. */
  readonly status: GraphNode['status'] | null;
  readonly role: Role;
  /** The module's package as dotted parts (["app", "api"]); [] at the top level. */
  readonly packagePath: readonly string[];
  /** The module's sector: its package path joined by "/", as deep as `sectorsOf` splits
   *  ("prscope/analysis"); "" for top-level modules. */
  readonly sector: string;
}

export interface Ring {
  readonly hops: number;
  readonly modules: readonly PlotModule[];
}

export interface Sector {
  readonly name: string;
  readonly modules: number;
  readonly changed: number;
}

export interface View {
  readonly report: Report;
  /** Rings that hold a module, by hops; ring 0 is the changed Python files. */
  readonly rings: readonly Ring[];
  readonly sectors: readonly Sector[];
  readonly byPath: ReadonlyMap<string, PlotModule>;
  readonly counts: {
    readonly changedPython: number;
    readonly changedOther: number;
    readonly direct: number;
    readonly transitive: number;
    readonly packageInitOnly: number;
    readonly relatedTests: number;
    readonly noImportingTest: number;
    readonly noRelatedTest: number;
    readonly affectedByBasis: Readonly<Record<Basis, number>>;
    readonly edgesByBasis: { readonly confirmed: number; readonly conditional: number };
  };
  readonly tests: {
    readonly importsChanged: readonly TestImpact[];
    readonly importsAffected: readonly TestImpact[];
    readonly nameMatch: readonly TestImpact[];
    readonly conftest: Report['conftest_scopes'];
    readonly ambiguous: Report['ambiguous_name_matches'];
    readonly noImportingTest: Report['no_importing_test'];
  };
  /** Lists the writer cut, with their true totals, and whether the graph was cut. */
  readonly truncation: Report['truncation'];
  readonly graphTruncated: boolean;
}

const byCodePoint = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

/** A file has one module name per source root that holds it ("src.users" and "users"); the
 * name under the nearest root has the fewest parts. Ties go to code-point order. */
function nearestModule(modules: readonly string[]): string | undefined {
  const parts = (name: string) => name.split('.').length;
  return [...modules].sort((a, b) => parts(a) - parts(b) || byCodePoint(a, b))[0];
}

function packageOf(node: GraphNode | undefined, path: string): readonly string[] {
  const module = node ? nearestModule(node.modules) : undefined;
  if (module !== undefined) {
    const parts = module.split('.');
    return node?.is_init ? parts : parts.slice(0, -1);
  }
  return path.split('/').slice(0, -1); // not in the graph: its directories stand in
}

/** Sectors by package, split where one package holds most of the change (G7, E01). Each
 *  source module starts in its top-level package. While one sector holds more than half of the
 *  source modules and some of them sit deeper, it splits one level: each subpackage becomes a
 *  sector and the package's own modules keep its name. A test keeps its top-level package; the
 *  layout groups tests by directory. */
function sectorsOf(modules: readonly PlotModule[]): Map<string, string> {
  const depth = new Map<string, number>();
  for (const m of modules) depth.set(m.path, Math.min(1, m.packagePath.length));
  const source = modules.filter((m) => m.role !== 'test');
  const keyOf = (m: PlotModule) => m.packagePath.slice(0, depth.get(m.path)).join('/');
  for (;;) {
    const counts = new Map<string, number>();
    for (const m of source) counts.set(keyOf(m), (counts.get(keyOf(m)) ?? 0) + 1);
    const [big] = [...counts].filter(([, n]) => n * 2 > source.length).map(([k]) => k);
    if (big === undefined) break;
    const members = source.filter((m) => keyOf(m) === big);
    const level = big === '' ? 0 : big.split('/').length;
    if (!members.some((m) => m.packagePath.length > level)) break;
    for (const m of members) depth.set(m.path, Math.min(level + 1, m.packagePath.length));
  }
  return new Map(modules.map((m) => [m.path, keyOf(m)]));
}

export function buildView(report: Report): View {
  const nodes = new Map(report.graph.nodes.map((node) => [node.path, node]));
  const plot = (path: string, hops: number, basis: Basis | null, role: Role): PlotModule => {
    const node = nodes.get(path);
    const packagePath = packageOf(node, path);
    const status = node?.status ?? null;
    return {
      path,
      hops,
      changed: hops === 0,
      basis,
      status,
      role,
      packagePath,
      sector: packagePath[0] ?? '',
    };
  };

  const byPath = new Map<string, PlotModule>();
  for (const file of report.changed) {
    if (file.is_python && !byPath.has(file.path))
      byPath.set(file.path, plot(file.path, 0, null, file.role));
  }
  for (const record of report.affected) {
    const role = nodes.get(record.path)?.role ?? 'source';
    byPath.set(record.path, plot(record.path, record.hops, record.basis, role));
  }

  const sectorOf = sectorsOf([...byPath.values()]);
  for (const [path, module] of byPath)
    byPath.set(path, { ...module, sector: sectorOf.get(path) ?? module.sector });

  const ringMap = new Map<number, PlotModule[]>();
  const sectorMap = new Map<string, { modules: number; changed: number }>();
  for (const module of byPath.values()) {
    const ring = ringMap.get(module.hops) ?? [];
    ring.push(module);
    ringMap.set(module.hops, ring);
    const sector = sectorMap.get(module.sector) ?? { modules: 0, changed: 0 };
    sector.modules += 1;
    sector.changed += module.changed ? 1 : 0;
    sectorMap.set(module.sector, sector);
  }
  const rings = [...ringMap]
    .sort(([a], [b]) => a - b)
    .map(([hops, modules]) => ({
      hops,
      modules: modules.sort((a, b) => byCodePoint(a.path, b.path)),
    }));
  const sectors = [...sectorMap]
    .sort(([a], [b]) => byCodePoint(a, b))
    .map(([name, counts]) => ({ name, ...counts }));

  const affectedByBasis = { confirmed: 0, conditional: 0, heuristic: 0, 'not-analysed': 0 };
  for (const record of report.affected) affectedByBasis[record.basis] += 1;
  const edgesByBasis = { confirmed: 0, conditional: 0 };
  for (const edge of report.graph.edges) edgesByBasis[edge[3]] += 1;
  const relation = (name: TestImpact['relation']) =>
    report.tests.filter((t) => t.relation === name);

  return {
    report,
    rings,
    sectors,
    byPath,
    counts: {
      changedPython: report.changed.filter((file) => file.is_python).length,
      changedOther: report.changed.filter((file) => !file.is_python).length,
      direct: report.affected.filter((record) => record.hops === 1).length,
      transitive: report.affected.filter((record) => record.hops > 1).length,
      packageInitOnly: report.affected.filter((record) => record.package_init_only).length,
      relatedTests: new Set(report.tests.map((test) => test.path)).size,
      noImportingTest: report.no_importing_test.length,
      noRelatedTest: report.no_related_test.length,
      affectedByBasis,
      edgesByBasis,
    },
    tests: {
      importsChanged: relation('imports-changed'),
      importsAffected: relation('imports-affected'),
      nameMatch: relation('name-match'),
      conftest: report.conftest_scopes,
      ambiguous: report.ambiguous_name_matches,
      noImportingTest: report.no_importing_test,
    },
    truncation: report.truncation,
    graphTruncated: report.graph.truncated,
  };
}
