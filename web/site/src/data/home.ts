// The home page's figures, all read from one real report: web/samples/prscope-3541022.json,
// PRScope's own change 50edf97..3541022, read once in data/sample.ts. The report goes
// through the explorer's own contract (checkReport) and view (buildView), so the site and the
// explorer read it the same way. Nothing here is typed in by hand: change the sample and
// every number on the page changes with it (scripts/site-facts.mjs checks that it does).
import type { View } from '$web/explorer/data/view';
import { courseFor, legsFor, type LegRow } from '$web/explorer/inspect';
import { limitationLines } from '$web/explorer/words';
import type { Layout, Leg, PlotInput } from '$web/plot/layout';
import { layoutPlot } from '$web/plot/layout';
import { summaryOf } from '$web/plot/names';
import { sample } from './sample';

/** The two sizes each plot is drawn at, never scaled (its text stays at 12 px, DESIGN.md):
 *  wide from 600 px of content, narrow below (a 390 px phone less its gutters). */
export const PLOT_SIZES = { wide: 600, narrow: 358 } as const;
export type PlotSize = keyof typeof PLOT_SIZES;

/** The site's plots are inert figures (PlotFigure.astro), so the change's marks need no 24 px
 *  hit target between them: they keep about the handoff's pitch at the centre (S01), and the
 *  wide plot draws each changed file. The narrow disc (r0 38 px) still holds a counted mark. */
export const CENTRE_SPACING = 18;

/** One drawing of the plot, ready for Plot.svelte. */
export interface Drawing {
  readonly layout: Layout;
  readonly course: readonly Leg[];
  readonly selected: string | null;
  /** The plot's own summary sentence (names.ts), for the figure's text alternative. */
  readonly summary: string;
}

/** A plot in one state, at both sizes. */
export type PlotState = Readonly<Record<PlotSize, Drawing>>;

const view: View = sample.view;
const report = view.report;

/** The selected module: the first, by path, of those furthest from the change, so the
 *  course line is the longest the report has. */
function selectedModule(): { path: string; hops: number; why: readonly string[] } {
  const deepest = Math.max(...report.affected.map((a) => a.hops));
  const record = report.affected
    .filter((a) => a.hops === deepest)
    .sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0))[0];
  if (!record) throw new Error('site: the home page sample has no affected module');
  return { path: record.path, hops: record.hops, why: record.why };
}

const chosen = selectedModule();
const selectedId = `m:${chosen.path}`;

function draw(input: PlotInput, size: number, select: boolean): Drawing {
  const layout = layoutPlot(input, { size, centreSpacing: CENTRE_SPACING });
  const course = select ? courseFor(view, layout, selectedId) : [];
  const summary = summaryOf({
    changed: view.counts.changedPython,
    rings: layout.rings,
    tests: 0,
    aggregated: layout.aggregates.reduce((sum, a) => (a.ring > 0 ? sum + a.count : sum), 0),
    unplotted: layout.unplotted.length,
  });
  return { layout, course, selected: select ? selectedId : null, summary };
}

function state(input: PlotInput, select: boolean): PlotState {
  return {
    wide: draw(input, PLOT_SIZES.wide, select),
    narrow: draw(input, PLOT_SIZES.narrow, select),
  };
}

/** Hop counts in ring order: [1, 29], [2, 5], [3, 3] for the sample. */
const byHop = view.rings
  .filter((ring) => ring.hops > 0)
  .map((ring) => ({ hops: ring.hops, count: ring.modules.length }));

export const home = {
  base: sample.base,
  head: sample.head,
  changedPython: view.counts.changedPython,
  changedFiles: report.changed
    .filter((c) => c.is_python)
    .map((c) => c.path)
    .sort(),
  /** The same files split by role, so tests are lettered as tests (CRITIQUE-2 #23). */
  changedTests: report.changed
    .filter((c) => c.is_python && c.role === 'test')
    .map((c) => c.path)
    .sort(),
  reached: view.counts.direct + view.counts.transitive,
  byHop,
  selected: chosen,
  legs: legsFor(report, chosen.why, chosen.hops) satisfies readonly LegRow[],
  limitations: limitationLines(report),
  plots: {
    hero: state(view, true),
    rings: state(view, false),
    course: state(view, true),
  },
  notAnalysed: report.stats.not_analysed,
} as const;
