// Accessible names for the plot's stops, and its text summary (honest-impact: potential impact,
// the basis said in words, zero kept visible, no verdict). Report strings pass through
// visible(), so a hidden or direction-changing character is named, never acted on.
import type { Basis } from '$web/ui/marks/basis';
import { visible } from '$web/ui/text';

const BASIS: Readonly<Record<Basis, string>> = {
  confirmed: 'confirmed',
  conditional: 'conditional',
  heuristic: 'heuristic',
  'not-analysed': 'not analysed',
};
const ORDER: readonly Basis[] = ['confirmed', 'conditional', 'heuristic', 'not-analysed'];

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** "1 hop", "3 hops", "8 or more hops" from a ring label ("1", "3", "8+"). */
function hopsOf(label: string): string {
  if (label.endsWith('+')) return `${label.slice(0, -1)} or more hops`;
  return label === '1' ? '1 hop' : `${label} hops`;
}

export function markName(mark: {
  path: string;
  kind: 'source' | 'test';
  changed: boolean;
  hops: number;
  basis: Basis | null;
  status: 'parsed' | 'not-analysed' | 'ghost' | null;
}): string {
  const what = `${visible(mark.path)}, ${mark.kind} module`;
  if (mark.changed) {
    const unparsed = mark.status === 'not-analysed' ? ', not analysed' : '';
    return `${what}, changed in this pull request${unparsed}`;
  }
  const basis = mark.basis ? `, ${BASIS[mark.basis]}` : '';
  return `${what}, ${plural(mark.hops, 'hop', 'hops')}${basis}`;
}

function sectorWords(key: string): string {
  const at = key.indexOf(':');
  const name = at < 0 ? key : key.slice(at + 1);
  const shown = name === '' ? 'top level' : visible(name);
  return key.startsWith('test:') ? `${shown} (test files)` : shown;
}

export function aggregateName(
  a: {
    ring: number;
    sector: string;
    count: number;
    changed: number;
    byBasis: Readonly<Record<Basis, number>>;
    weakest: Basis | null;
  },
  ringLabel: string,
): string {
  if (a.ring === 0) return `${plural(a.count, 'changed file', 'changed files')}, at the centre`;
  const parts = ORDER.filter((b) => a.byBasis[b] > 0).map((b) => `${a.byBasis[b]} ${BASIS[b]}`);
  const weakest = a.weakest ? `; weakest ${BASIS[a.weakest]}` : '';
  return `${sectorWords(a.sector)}, ${hopsOf(ringLabel)}: ${plural(a.count, 'module', 'modules')}, ${parts.join(', ')}${weakest}`;
}

export function ringName(band: { label: string; count: number }): string {
  return `Ring ${hopsOf(band.label)}: ${plural(band.count, 'module', 'modules')}`;
}

/** What the plot shows, as one paragraph: the change, the rings, what is grouped or left out.
 *  Related tests drawn on the rings are counted apart from the modules: a test is related to
 *  the change, never "affected" by it. */
export function summaryOf(plot: {
  changed: number;
  rings: readonly { label: string; count: number }[];
  /** How many of the ring counts are related tests (shown only when tests are drawn). */
  tests: number;
  aggregated: number;
  unplotted: number;
}): string {
  const change = `The change, ${plural(plot.changed, 'changed file', 'changed files')}, is at the centre.`;
  const total = plot.rings.reduce((sum, r) => sum + r.count, 0);
  if (total === 0) return `${change} No module imports it.`;
  const rings = plot.rings.map((r) => `${r.count} at ${hopsOf(r.label)}`).join(', ');
  const where = `${plural(plot.rings.length, 'ring', 'rings')} by hops: ${rings}`;
  const modules = total - plot.tests;
  const sentences = [
    change,
    plot.tests === 0
      ? `${plural(total, 'potentially affected module', 'potentially affected modules')} sit on ${where}.`
      : `${plural(total, 'file', 'files')} sit on ${where}: ${plural(modules, 'potentially affected module', 'potentially affected modules')} and ${plural(plot.tests, 'related test', 'related tests')}.`,
  ];
  if (plot.aggregated > 0) {
    sentences.push(`${plot.aggregated} of them are drawn in groups; the list names each one.`);
  }
  if (plot.unplotted > 0) {
    sentences.push(
      `${plural(plot.unplotted, 'test matched by file name only is', 'tests matched by file name only are')} listed, not plotted.`,
    );
  }
  return sentences.join(' ');
}
