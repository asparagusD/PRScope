// The explorer's content states (handoff E09, E10a-c): what is unusual about this report and
// what the page says about it. Every sentence is built from report records; each says what
// was found and what was not analysed, never more (honest-impact 5, 8).
import { byCodePoint, plural } from '$web/ui/text';
import { DEFAULTS, type Layout } from '$web/plot/layout';
import type { View } from './data/view';

export interface Note {
  readonly title: string;
  readonly body: string;
}

export interface Unparsed {
  readonly path: string;
  /** The diagnostic code the finding names, e.g. "syntax-error". */
  readonly diagnostic: string;
  /** Modules that import it, when the finding says how many. */
  readonly dependents: number | null;
  readonly sentence: string;
}

export interface ContentState {
  /** No Python file changed: there is no graph to draw (E10a). */
  readonly noPython: boolean;
  readonly otherFiles: readonly { readonly path: string; readonly kind: string }[];
  /** Only test files changed among the Python files: nothing was scored. */
  readonly testsOnly: Note | null;
  /** Python changed but nothing imports it (E10b). */
  readonly nothingAffected: Note | null;
  /** Changed files the analysis could not parse (E10c). */
  readonly unparsed: readonly Unparsed[];
  /** The report's graph was cut at its size limit. */
  readonly truncated: string | null;
}

export function contentState(view: View): ContentState {
  const report = view.report;
  const python = report.changed.filter((c) => c.is_python);
  const tests = python.filter((c) => c.role === 'test');
  const onlyTests = python.length > 0 && tests.length === python.length;
  const nothing = python.length > 0 && report.affected.length === 0;
  const subject = python.length === 1 && python[0] ? python[0].path : 'the changed files';

  const unparsed = report.findings
    .filter((f) => f.code === 'parse-failed-in-change')
    .map((f): Unparsed => {
      const evidence = new Map<string, string>(f.evidence.map(([k, v]) => [k, v]));
      const diagnostic = evidence.get('diagnostic') ?? 'not parsed';
      const raw = evidence.get('dependents');
      const dependents = raw !== undefined && /^[0-9]+$/.test(raw) ? Number(raw) : null;
      const found =
        dependents === null
          ? 'Modules that import it are still found from their own imports'
          : `Its ${plural(dependents, 'dependent is', 'dependents are')} still found from their own imports`;
      return {
        path: f.subject,
        diagnostic,
        dependents,
        sentence: `${f.subject} changed and could not be parsed (${diagnostic}). ${found}; what ${f.subject} itself imports is not known.`,
      };
    });

  return {
    noPython: python.length === 0,
    otherFiles: report.changed
      .filter((c) => !c.is_python)
      .map((c) => ({ path: c.path, kind: c.kind })),
    testsOnly: onlyTests
      ? {
          title: 'Only test files changed',
          body: `${plural(tests.length, 'test file', 'test files')} changed and no source module, so no impact was scored. The changed tests are drawn at the centre.`,
        }
      : null,
    nothingAffected:
      nothing && !onlyTests
        ? {
            title: 'Nothing affected',
            body: `No other module imports ${subject}, directly or through other modules. Code outside this repository, dynamic imports and plugins are not traced, so this is not proof that nothing depends on it.`,
          }
        : null,
    unparsed,
    truncated: report.graph.truncated
      ? `The report's import graph was cut at its size limit of ${plural(report.graph.nodes.length, 'file', 'files')}. Every affected module is still listed and plotted; the import lines of files outside the graph are not shown.`
      : null,
  };
}

/** "49 modules plotted · 12 changed · 29 at 1 hop · 5 at 2 hops" (E01's line over the plot). */
export function plotCaption(layout: Layout, changed: number, unreached = 0, unparsed = 0): string {
  return plotCaptionParts(layout, changed, unreached, unparsed).join(' · ');
}

/** Modules the change does not reach by any import: the report's module count less the
 *  changed Python files, the affected modules and the tests that import the change or an
 *  affected module (E01's "not reached"). A test matched by file name only is not reached:
 *  a name is not an import. Never below 0. */
export function notReached(report: View['report']): number {
  const reached = new Set<string>([
    ...report.changed.filter((c) => c.is_python).map((c) => c.path),
    ...report.affected.map((a) => a.path),
    ...report.tests.filter((t) => t.relation !== 'name-match').map((t) => t.path),
  ]);
  return Math.max(0, report.stats.modules - reached.size);
}

/** The changed phrase; changed files that could not be parsed are named as such (E10c). */
function changedPhrase(changed: number, unparsed: number): string {
  const n = changed.toLocaleString('en-US');
  if (unparsed <= 0) return `${n} changed`;
  if (unparsed >= changed) return `${n} changed, not parsed`;
  return `${n} changed, ${unparsed.toLocaleString('en-US')} not parsed`;
}

/** The caption's counts, each one phrase that is never broken across lines. */
export function plotCaptionParts(
  layout: Layout,
  changed: number,
  unreached = 0,
  unparsed = 0,
  /** An opened sector's name: "sector pkg7 opened" (E09). */
  open = '',
): string[] {
  const plotted =
    layout.marks.filter((m) => !m.changed).length +
    layout.aggregates.filter((a) => a.ring > 0).reduce((sum, a) => sum + a.count, 0);
  const parts = [
    `${plural(plotted + changed, 'module', 'modules')} plotted`,
    changedPhrase(changed, unparsed),
    // E09's line: an opened sector takes the place of the counts by hop (the rings keep them).
    ...(open
      ? [`sector ${open} opened`]
      : layout.rings.map(
          (r) =>
            `${r.count.toLocaleString('en-US')} at ${r.label} ${r.label === '1' ? 'hop' : 'hops'}`,
        )),
  ];
  if (unreached > 0) parts.push(`${unreached.toLocaleString('en-US')} not reached`);
  if (layout.unplotted.length > 0)
    parts.push(`${layout.unplotted.length.toLocaleString('en-US')} listed, not plotted`);
  return parts;
}

export interface LargeGuide {
  readonly sentence: string;
  /** Modules by hop, as the plot's rings count them. */
  readonly byHop: readonly { readonly hops: number; readonly count: number }[];
}

/** The guide for a plot drawn in groups (E09), or null when every module is a named mark. */
export function largeGuide(view: View, layout: Layout): LargeGuide | null {
  // A large report: more affected modules than the plot names (its mark cap). A small report
  // drawn narrow may group a few marks; that needs no guide.
  const groups = layout.aggregates.filter((a) => a.ring > 0);
  if (groups.length === 0 || view.report.affected.length <= DEFAULTS.maxMarks) return null;
  const affected = view.report.affected.length;
  const deepest = view.rings.reduce((m, r) => Math.max(m, r.hops), 0);
  const sectors = layout.sectors.filter((s) => s.group === 'source').length;
  const longest = groups.reduce((m, a) => Math.max(m, a.count), 0);
  return {
    sentence: `${plural(view.report.stats.modules, 'module', 'modules')}, ${affected.toLocaleString('en-US')} potentially affected over ${plural(deepest, 'hop', 'hops')}. Each of the ${plural(sectors, 'package', 'packages')} is a sector. A bar in a sector is the number of its modules at that hop, linear: the longest is ${longest.toLocaleString('en-US')}. Open a sector from the plot to name its modules, or use the list.`,
    byHop: view.rings
      .filter((r) => r.hops > 0)
      .map((r) => ({ hops: r.hops, count: r.modules.length })),
  };
}

export interface OpenSector {
  readonly key: string;
  readonly name: string;
  /** Its modules, nearest first, then by path. */
  readonly modules: readonly { readonly path: string; readonly hops: number }[];
}

/** The sector a selected group belongs to (stop id "a:ring:sector"), with every module the
 *  plot holds for it, named or counted. */
export function openSector(view: View, layout: Layout, selected: string | null): OpenSector | null {
  if (selected === null || !selected.startsWith('a:')) return null;
  const key = selected.slice(selected.indexOf(':', 2) + 1);
  const sector = layout.sectors.find((s) => s.key === key);
  if (!sector) return null;
  const paths = new Set([
    ...layout.marks.filter((m) => m.sector === key && !m.changed).map((m) => m.path),
    ...layout.aggregates.filter((a) => a.sector === key && a.ring > 0).flatMap((a) => a.members),
  ]);
  const modules = [...paths]
    .map((path) => ({ path, hops: view.byPath.get(path)?.hops ?? 0 }))
    .sort((a, b) => a.hops - b.hops || (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
  return { key, name: sector.name, modules };
}

export interface RingPanel {
  readonly ring: number;
  /** "Ring 2: two hops from the change". */
  readonly title: string;
  /** What every module on the ring has in common, from the report's hops. */
  readonly sentence: string;
  /** Each module on the ring and its path back to the change (the report's own `why`). */
  readonly modules: readonly {
    readonly path: string;
    readonly test: boolean;
    readonly via: readonly string[];
  }[];
}

const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight'];

/** A pinned ring (E03): its modules by path, with the report's import path to the change. */
export function ringPanel(view: View, layout: Layout, ring: number | null): RingPanel | null {
  const band = ring === null ? undefined : layout.rings.find((r) => r.ring === ring);
  if (!band) return null;
  const deeper = band.label.endsWith('+');
  const hops = WORDS[band.ring] ?? String(band.ring);
  const paths = new Set([
    ...layout.marks.filter((m) => m.ring === band.ring && !m.changed).map((m) => m.path),
    ...layout.aggregates.filter((a) => a.ring === band.ring).flatMap((a) => a.members),
  ]);
  const why = new Map(view.report.affected.map((a) => [a.path, a.why]));
  // A test's path is its test record's (it is related, not affected): the shortest one, then
  // the first by subject, so one test shows one path.
  const tests = view.report.tests
    .filter((t) => t.relation !== 'name-match')
    .sort((a, b) => a.why.length - b.why.length || byCodePoint(a.subject, b.subject));
  for (const t of tests) if (!why.has(t.path)) why.set(t.path, t.why);
  const modules = [...paths].sort(byCodePoint).map((path) => ({
    path,
    test: tests.some((t) => t.path === path),
    via: (why.get(path) ?? []).slice(1),
  }));
  const title = `Ring ${band.label}: ${hops}${deeper ? ' or more' : ''} ${
    band.ring === 1 && !deeper ? 'hop' : 'hops'
  } from the change`;
  // E03's words for rings 1 and 2; further out, the count of imports.
  const sentence = `Each ${
    band.ring === 1 && !deeper
      ? 'imports a changed file'
      : band.ring === 2 && !deeper
        ? 'imports a module that imports a changed file'
        : `is ${hops}${deeper ? ' or more' : ''} imports from a changed file`
  }. Esc returns to the whole plot.`;
  return { ring: band.ring, title, sentence, modules };
}
