// The demo's samples (C11.3): real reports from web/samples (`python tools/dev.py samples`),
// each with the golden comment the real renderer made for it (tests/golden/<case>/comment.md,
// tests/tools/test_demo_samples.py ties the two). The list and its "what to look for" lines
// are data/demo.json, which the Python test reads too. Every report goes through the
// explorer's own contract (checkReport) here, so a sample the explorer would refuse fails
// the build instead of shipping.
import { checkReport } from '$web/explorer/data/read';
import type { Report } from '$web/explorer/data/report.gen';
import list from './demo.json';
import pair from '../../../samples/pair.json?raw';
import fanIn from '../../../samples/fan-in.json?raw';
import deleted from '../../../samples/deleted-module.json?raw';
import large from '../../../samples/large-synthetic-2000.json?raw';
import pr11 from '../../../samples/prscope-pr11.json?raw';

const RAW: Readonly<Record<string, string>> = {
  pair,
  'fan-in': fanIn,
  'deleted-module': deleted,
  'large-synthetic-2000': large,
  'prscope-pr11': pr11,
};

export interface DemoSample {
  /** The page's address under demo/; the first sample is also demo/ itself. */
  readonly id: string;
  /** The report's name in web/samples. */
  readonly sample: string;
  /** The golden case whose comment.md is this report's comment. */
  readonly golden: string;
  readonly label: string;
  /** One line: what to look for in this sample. */
  readonly look: string;
  readonly report: Report;
  /** The switcher's second line: "1 changed · Medium 28". */
  readonly meta: string;
  /** The report as the page embeds it: compact JSON, safe inside a script element. */
  readonly embedded: string;
}

/** JSON inside <script type="application/json">: no "<" can close the element or open a
 *  comment, and JSON.parse reads "<" back as "<" (as reporting/html.py embeds it). */
export function embedJson(text: string): string {
  return JSON.stringify(JSON.parse(text)).replace(/</g, '\\u003c');
}

const levelWord = (level: string) => level.charAt(0).toUpperCase() + level.slice(1);

function load(entry: (typeof list)[number]): DemoSample {
  const text = RAW[entry.sample];
  if (text === undefined) throw new Error(`demo: no sample ${entry.sample}`);
  const result = checkReport(JSON.parse(text));
  if (!result.ok) throw new Error(`demo: ${entry.sample} is not a valid report`);
  const { report } = result;
  // Every demo sample changes Python, so each has a score; a sample without one is a mistake.
  if (report.risk === null) throw new Error(`demo: ${entry.sample} has no score`);
  const { risk } = report;
  return {
    ...entry,
    report,
    meta: `${report.stats.changed_python} changed · ${levelWord(risk.level)} ${risk.score}`,
    embedded: embedJson(text),
  };
}

export const DEMO: readonly DemoSample[] = list.map(load);

/** The numbers a sample's "look" line may state: each must be read from its report. */
export function reportNumbers(report: Report): Set<number> {
  const out = new Set<number>([report.changed.length, report.tests.length]);
  for (const value of Object.values(report.stats)) if (typeof value === 'number') out.add(value);
  if (report.risk) out.add(report.risk.score);
  for (const factor of report.risk?.factors ?? []) {
    out.add(factor.points).add(factor.weight).add(factor.raw);
    for (const value of Object.values(factor.detail))
      if (value !== undefined && /^\d+$/.test(value)) out.add(Number(value));
  }
  for (const affected of report.affected) out.add(affected.hops);
  out.add(report.affected.length);
  return out;
}
