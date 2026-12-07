// The Soundings plot layout (ADR-0014, handoff §1 "Node and ring geometry"): a pure function from
// the plotted modules and a size to plain data. The change sits at the centre, ring k holds the
// modules k hops away, sectors are packages (tests in their own group), and a segment
// that cannot hold its modules at the minimum spacing becomes one counted aggregate mark.
// Deterministic to the last digit: input is re-sorted, angles are whole turn units, radii and
// coordinates are integers, and trigonometry comes from ./trig (no Math.sin or Math.cos).
import { byCodePoint, shortPath } from '$web/ui/text';
import { BASES, type Basis } from '$web/ui/marks/basis';
import { apportion, ringBands, sectorSpans, sheetRadii } from './sheet';
import { TURN, sinCosTurn } from './trig';

export { NORTH_GAP } from './sheet';

export type Role = 'source' | 'test' | 'other';
export type Status = 'parsed' | 'not-analysed' | 'ghost';

/** What the layout reads; the explorer's view-model satisfies it structurally. */
export interface PlotModuleInput {
  readonly path: string;
  readonly hops: number;
  readonly changed: boolean;
  readonly basis: Basis | null;
  readonly status: Status | null;
  readonly role: Role;
  readonly sector: string;
}
export interface PlotTestInput {
  readonly path: string;
  readonly relation: 'imports-changed' | 'imports-affected' | 'name-match';
  readonly basis: Basis;
  readonly hops: number | null;
}
export interface PlotInput {
  readonly rings: readonly { readonly modules: readonly PlotModuleInput[] }[];
  readonly tests: {
    readonly importsChanged: readonly PlotTestInput[];
    readonly importsAffected: readonly PlotTestInput[];
    readonly nameMatch: readonly PlotTestInput[];
  };
}

export interface LayoutOptions {
  readonly size: number;
  /** Least centre-to-centre distance between two marks: the handoff's pitch (E11, the phone
   *  plot), 12 px. Hit circles shrink to fit it (anchors.ts hitRadii, ADR-0053). */
  readonly minSpacing?: number;
  /** Rings beyond this merge into one final "n+" ring. */
  readonly maxRings?: number;
  /** Individual marks above this become aggregates, largest segments first (ADR-0014: 300). */
  readonly maxMarks?: number;
  /** Least distance between two changed marks at the centre: 18 px, about S01's and E01's
   *  pitch, so the 34 px count sits clear between them (58343ac). */
  readonly centreSpacing?: number;
  /** Past this many marks the plot names nothing; names come from the list (handoff E11). */
  readonly labelLimit?: number;
  readonly includeTests?: boolean;
  /** An opened sector's key: it takes 64° and its modules are grouped last (E09). */
  readonly open?: string | undefined;
}

export interface Box {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}
export interface Label {
  readonly text: string;
  readonly x: number;
  readonly y: number;
  readonly anchor: Anchor;
  readonly box: Box;
}
export interface Mark {
  readonly path: string;
  readonly kind: 'source' | 'test';
  readonly changed: boolean;
  readonly hops: number;
  readonly ring: number;
  readonly basis: Basis | null;
  readonly status: Status | null;
  readonly sector: string;
  readonly x: number;
  readonly y: number;
  readonly label: Label | null;
  /** Direction from the centre in turn units (0 at north, clockwise): the keyboard's order. */
  readonly bearing: number;
}
export interface Aggregate {
  readonly ring: number;
  /** "" for the changed cluster at the centre. */
  readonly sector: string;
  readonly count: number;
  readonly members: readonly string[];
  readonly changed: number;
  readonly byBasis: Readonly<Record<Basis, number>>;
  /** The weakest member basis: an aggregate never upgrades a claim (ADR-0014). */
  readonly weakest: Basis | null;
  /** Direction of the aggregate's centre in turn units; 0 for the change at the centre. */
  readonly bearing: number;
  /** Holds members farther than the ring's number (the merged final ring). */
  readonly farther: boolean;
  readonly x: number;
  readonly y: number;
  readonly inner: number;
  readonly outer: number;
  readonly start: number;
  readonly end: number;
}
export interface RingBand {
  readonly ring: number;
  readonly label: string;
  readonly inner: number;
  readonly outer: number;
  readonly count: number;
}
export interface Sector {
  readonly key: string;
  /** The package path ("prscope/analysis") or a test sector's directories. */
  readonly name: string;
  /** The words on the plot: a source sector's last package ("analysis", as E01), or its whole
   *  name when another source sector would print the same. */
  readonly label: string;
  readonly group: 'source' | 'test';
  readonly start: number;
  readonly end: number;
  readonly modules: number;
  readonly changed: number;
}
export interface Layout {
  readonly size: number;
  readonly centre: number;
  readonly r0: number;
  readonly rings: readonly RingBand[];
  readonly sectors: readonly Sector[];
  readonly marks: readonly Mark[];
  readonly aggregates: readonly Aggregate[];
  /** Name matches have no hop distance, so the plot does not place them; the list does. */
  readonly unplotted: readonly { readonly path: string; readonly reason: 'name-match' }[];
}

export const DEFAULTS = {
  minSpacing: 12,
  centreSpacing: 18,
  maxRings: 8,
  maxMarks: 300,
  labelLimit: 50,
} as const;
const MARK_BOX = 6;
const AGGREGATE_BOX = 8;
/** How far an aggregated change sits above the centre: half its caption's two 16 px lines. */
export const CHANGE_LIFT = 16;
/** How far from the centre the first ring's marks stay when the change is one counted mark:
 *  its 12 px caption (56 x 32 px, under the lifted mark) plus a mark's half-box. */
const CAPTION_CLEAR = 47;
const LABEL_OFFSET = 10;
const LABEL_GAP = 8;
/** A focused name set under (or over) its mark: E02's reporting/graph.py, 16 px down. */
const FOCUS_DROP = 16;
const LABEL_HALF_HEIGHT = 8;
const LABEL_ADVANCE = 7.2; // Plex Mono at 12 px, per code point
const RING_LABEL_STRIP = 48;
/** A module label keeps clear of the inner neatline: inset 7 plus 4 (anchors.ts FRAME_INNER
 *  and FRAME_PAD), so no name touches the frame (CRITIQUE-2 #2). */
export const SHEET_CLEARANCE = 11;

interface Item {
  readonly path: string;
  readonly kind: 'source' | 'test';
  readonly changed: boolean;
  readonly hops: number;
  readonly basis: Basis | null;
  readonly status: Status | null;
  readonly sector: string;
  ring: number;
}

const rank = (basis: Basis): number => BASES.indexOf(basis);

/** A test's sector: its first two directories ("tests/unit"), as E04 groups them. */
function testSector(path: string): string {
  return `test:${path.split('/').slice(0, -1).slice(0, 2).join('/')}`;
}

function collect(input: PlotInput, includeTests: boolean): { items: Item[]; unplotted: string[] } {
  const modules = input.rings
    .flatMap((ring) => ring.modules)
    .sort((a, b) => byCodePoint(a.path, b.path) || a.hops - b.hops);
  const items = new Map<string, Item>();
  for (const m of modules) {
    if (items.has(m.path)) continue;
    const kind = m.role === 'test' ? 'test' : 'source';
    const sector = kind === 'test' ? testSector(m.path) : `source:${m.sector}`;
    const hops = m.changed ? 0 : m.hops;
    items.set(m.path, {
      path: m.path,
      kind,
      changed: m.changed,
      hops,
      basis: m.changed ? null : m.basis,
      status: m.status,
      sector,
      ring: 0,
    });
  }
  const records = [...input.tests.importsChanged, ...input.tests.importsAffected]
    .filter((t) => t.hops !== null && !items.has(t.path))
    .sort(
      (a, b) =>
        byCodePoint(a.path, b.path) ||
        (a.hops ?? 0) - (b.hops ?? 0) ||
        rank(a.basis) - rank(b.basis),
    );
  if (includeTests) {
    for (const t of records) {
      if (items.has(t.path)) continue; // the nearest, then strongest, record of this test
      items.set(t.path, {
        path: t.path,
        kind: 'test',
        changed: false,
        hops: t.hops ?? 1,
        basis: t.basis,
        status: null,
        sector: testSector(t.path),
        ring: 0,
      });
    }
  }
  const unplotted = input.tests.nameMatch
    .map((t) => t.path)
    .filter((p) => !items.has(p) && !records.some((r) => r.path === p));
  return {
    items: [...items.values()].sort((a, b) => byCodePoint(a.path, b.path)),
    unplotted: [...new Set(unplotted)].sort(byCodePoint),
  };
}

function chord(r: number, units: number): number {
  return units >= TURN / 2 ? 2 * r : 2 * r * sinCosTurn(units / 2)[0];
}

/** How many marks fit on an arc of `span` units at radius r, each step's chord at least d. */
function capacity(r: number, span: number, d: number): number {
  if (span >= TURN) {
    if (r === 0) return 1;
    let n = Math.floor((2 * Math.PI * r) / d) + 1;
    while (n > 1 && chord(r, TURN / n) < d) n -= 1;
    return n;
  }
  let n = Math.floor((span * 2 * Math.PI * r) / (TURN * d)) + 1;
  while (n > 0 && chord(r, span / n) < d) n -= 1;
  return n;
}

interface Point {
  readonly x: number;
  readonly y: number;
  /** The direction from the centre, in turn units (0 at north, clockwise). */
  readonly units: number;
}

function point(centre: number, r: number, units: number): Point {
  const [s, c] = sinCosTurn(units);
  return { x: centre + Math.round(r * s), y: centre - Math.round(r * c), units };
}

/** Half a ring label's width (anchors.ts: "8+ hops " and the count, 7 px a character) plus a
 *  mark's half-box and 2 px, as turn units at radius r: how far from north a mark must stay.
 *  Found on sinCosTurn, so it is the same on every engine. */
function ringLabelHalf(count: number): number {
  return Math.ceil(((8 + String(count).length) * 7) / 2) + 6 + 2;
}

function northClear(count: number, r: number): number {
  const half = ringLabelHalf(count);
  if (half >= r) return TURN / 4;
  let lo = 0;
  let hi = TURN / 4;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (r * sinCosTurn(mid)[0] >= half) hi = mid;
    else lo = mid + 1;
  }
  return lo;
}

/** Row radii inside a band, each at least d apart and d/2 from the band's edges. */
function rowsFor(inner: number, outer: number, d: number): number[] {
  const pad = Math.ceil(d / 2);
  const lo = inner + pad;
  const hi = outer - pad;
  const mid = Math.floor((inner + outer) / 2);
  if (hi <= lo) return [mid];
  const rows = 1 + Math.floor((hi - lo) / d);
  if (rows === 1) return [mid];
  return Array.from({ length: rows }, (_, j) => lo + Math.floor((j * (hi - lo)) / (rows - 1)));
}

/** Points for n marks in one segment, in order (inner row first, then clockwise), or null. */
function placeSegment(
  n: number,
  rows: readonly number[],
  start: number,
  end: number,
  d: number,
  centre: number,
  /** A row's own span, when it must stop short of something (the north labels). */
  limit: (r: number) => { start: number; end: number } = () => ({ start, end }),
) {
  const span = end - start;
  const full = span >= TURN;
  // Each row is measured at its own radius by the chord, not the arc. Marks on different rows
  // are at least d apart radially, so only same-row neighbours across a sector boundary meet,
  // and each keeps half a step from the boundary. A segment uses the band's own rows, never a
  // radius of its own, so this holds between sectors too: the fewest that hold it, a run of
  // neighbouring rows round the band's middle, so a sector reads as arcs, not as radial
  // columns of one mark per row (E04's three rows; CRITIQUE-2 #8's sweep arms, G7).
  for (const use of full
    ? [rows]
    : rows.map((_, k) => rows.slice((rows.length - k) >> 1).slice(0, k + 1))) {
    const spans = use.map((r) => (full ? { start, end } : limit(r)));
    const caps = use.map((r, j) => {
      const own = spans[j] as { start: number; end: number };
      return own.end > own.start ? capacity(r, own.end - own.start, d) : 0;
    });
    let take = use.length;
    if (full) {
      let sum = 0;
      take = caps.findIndex((cap) => (sum += cap) >= n) + 1;
      if (take === 0) return null;
    } else if (caps.reduce((a, b) => a + b, 0) < n) {
      continue;
    }
    const counts = apportion(n, caps.slice(0, take));
    const points: Point[] = [];
    counts.forEach((count, j) => {
      const own = spans[j] as { start: number; end: number };
      const width = own.end - own.start;
      for (let i = 0; i < count; i += 1)
        points.push(
          point(centre, use[j] as number, own.start + ((2 * i + 1) * width) / (2 * count)),
        );
    });
    return points;
  }
  return null;
}

function emptyBases(): Record<Basis, number> {
  return { confirmed: 0, conditional: 0, heuristic: 0, 'not-analysed': 0 };
}

function aggregateOf(
  items: readonly Item[],
  ring: number,
  sector: string,
  geometry: { inner: number; outer: number; start: number; end: number },
  centre: number,
): Aggregate {
  const byBasis = emptyBases();
  for (const item of items) if (item.basis) byBasis[item.basis] += 1;
  const present = BASES.filter((b) => byBasis[b] > 0);
  // An aggregated change sits a little above the centre, so its "n changed" caption fits under
  // it inside the disc, clear of the first ring's marks (G7; anchors.ts places the caption).
  const { x, y } =
    ring === 0
      ? { x: centre, y: centre - CHANGE_LIFT }
      : point(
          centre,
          Math.floor((geometry.inner + geometry.outer) / 2),
          (geometry.start + geometry.end) / 2,
        );
  return {
    ring,
    sector,
    count: items.length,
    members: items.map((i) => i.path),
    changed: items.filter((i) => i.changed).length,
    byBasis,
    weakest: present.at(-1) ?? null,
    bearing: ring === 0 ? 0 : (geometry.start + geometry.end) / 2,
    farther: items.some((i) => i.hops > ring && ring > 0),
    x,
    y,
    ...geometry,
  };
}

/** Box helpers shared by the plot's modules (course.ts, anchors.ts). */
export const overlaps = (a: Box, b: Box): boolean =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
export const around = (x: number, y: number, half: number): Box => ({
  left: x - half,
  top: y - half,
  right: x + half,
  bottom: y + half,
});
export type Anchor = 'start' | 'middle' | 'end';
/** The box a line of 12 px mono text takes, set from x by its anchor. */
export function textBox(x: number, y: number, text: string, anchor: Anchor): Box {
  const width = Math.ceil([...text].length * LABEL_ADVANCE);
  const left = anchor === 'start' ? x : anchor === 'end' ? x - width : x - width / 2;
  return { left, top: y - LABEL_HALF_HEIGHT, right: left + width, bottom: y + LABEL_HALF_HEIGHT };
}

/** Greedy labels: changed first, then nearer rings, then path. A label that would overlap a
 * mark, an aggregate, another label, the ring-label strip or the sheet edge is dropped.
 * With a focus (a selection's path, a pinned ring) only its own modules are named afresh,
 * around the focused and changed marks, the changed files' names kept and nowhere `blocked`
 * (the change's caption, the course's words): the calm view's other names are faded anyway (E02, E03). */
export function placeLabels(
  marks: readonly Mark[],
  aggregates: readonly Aggregate[],
  layout: { size: number; centre: number; r0: number },
  focus?: ReadonlySet<string>,
  blocked: (box: Box) => boolean = () => false,
): Mark[] {
  const obstacles: Box[] = [
    // A focus fades every other mark, and its names may cross them on their halo (E02); the
    // changed files' names it keeps stay clear.
    ...marks.flatMap((m) =>
      !focus || focus.has(m.path) || m.changed ? [around(m.x, m.y, MARK_BOX)] : [],
    ),
    ...(focus ? marks.flatMap((m) => (m.changed && m.label ? [m.label.box] : [])) : []),
    ...aggregates.map((a) => around(a.x, a.y, AGGREGATE_BOX)),
    {
      left: layout.centre - RING_LABEL_STRIP,
      top: 0,
      right: layout.centre + RING_LABEL_STRIP,
      bottom: layout.centre - layout.r0,
    },
  ];
  // A focus names its own modules only, deepest first, so a selection's far end and a pinned
  // ring's members are named before the chain's near links (E02, E03).
  const order = focus
    ? marks
        .filter((m) => focus.has(m.path) && !(m.changed && m.label))
        .sort((a, b) => b.ring - a.ring || byCodePoint(a.path, b.path))
    : // Several changed marks are named by their count, not one by one (E01, S01's step 1);
      // one changed file is named (E09, E10c).
      marks
        .filter((m) => m.ring > 0 || marks.filter((o) => o.ring === 0).length === 1)
        .sort(
          (a, b) =>
            Number(b.changed) - Number(a.changed) || a.ring - b.ring || byCodePoint(a.path, b.path),
        );
  const lo = SHEET_CLEARANCE;
  const hi = layout.size - SHEET_CLEARANCE;
  // Calm, every name outward first, then at its other spots: its inner side, centred under its
  // mark or over it (E01, E02 set names so). A focus tries every spot at once, deepest first
  // (E02's reporting/graph.py, under its mark).
  const place = (named: readonly Mark[]) => {
    const taken = [...obstacles];
    const labels = new Map<string, Label>();
    for (const pass of [0, 1])
      for (const m of named) {
        if (labels.has(m.path)) continue;
        const [s, c] = sinCosTurn(m.bearing);
        const right = m.x >= layout.centre;
        // A changed file that could not be parsed says so in words, not by its hatch alone (E10c).
        const text =
          m.changed && m.status === 'not-analysed'
            ? `${shortPath(m.path)} · not parsed`
            : shortPath(m.path);
        const ox = m.x + Math.round(LABEL_OFFSET * s) + (right ? LABEL_GAP : -LABEL_GAP);
        const oy = m.y - Math.round(LABEL_OFFSET * c);
        const side = right ? 'start' : 'end';
        const spots: [number, number, Anchor][] = [[ox, oy, side]];
        // A centred name keeps inside the sheet, still under its mark.
        const half = Math.ceil([...text].length * LABEL_ADVANCE) / 2;
        const cx = Math.min(Math.max(m.x, lo + half), hi - half);
        // Calm, the change keeps its one spot: under it goes its caption (CRITIQUE-2 #7).
        if (focus || pass * m.ring)
          spots.push(
            // The inner side, toward the centre: E01's reporting/graph.py.
            [m.x + (right ? -LABEL_GAP : LABEL_GAP), m.y, right ? 'end' : 'start'],
            [cx, m.y + FOCUS_DROP, 'middle'],
            [cx, m.y - FOCUS_DROP, 'middle'],
          );
        // A focused mark beside the ring labels' column: its name slides clear of the column,
        // still under or over its mark (E03 at 1024, tools/report_schema.py).
        const edge = layout.centre + (right ? 1 : -1) * (RING_LABEL_STRIP + half);
        const sx = right ? Math.max(cx, edge) : Math.min(cx, edge);
        if (focus && Math.abs(sx - m.x) < half)
          spots.push([sx, m.y + FOCUS_DROP, 'middle'], [sx, m.y - FOCUS_DROP, 'middle']);
        for (const [x, y, anchor] of spots) {
          const box = textBox(x, y, text, anchor);
          const inside = box.left >= lo && box.top >= lo && box.right <= hi && box.bottom <= hi;
          if (!inside || blocked(box) || taken.some((o) => overlaps(o, box))) continue;
          taken.push(box);
          labels.set(m.path, { text, x, y, anchor, box });
          break;
        }
      }
    return labels;
  };
  let named = order;
  let labels = place(named);
  // Calm, a ring is named whole or not at all, since a partly named ring reads as a selection:
  // E01 names its 2- and 3-hop rings and none of its 29 modules at 1 hop. The largest ring not
  // named whole gives its room to the others, one ring at a time.
  const size = (ring: number) => named.filter((m) => m.ring === ring).length;
  for (;;) {
    const part = named.flatMap((m) => (labels.has(m.path) ? [] : [m.ring]));
    if (focus || part.length === 0) break;
    const drop = part.reduce((a, b) =>
      size(b) > size(a) || (size(b) === size(a) && b < a) ? b : a,
    );
    named = named.filter((m) => m.ring !== drop);
    labels = place(named);
  }
  return marks.map((m) => ({
    ...m,
    label: labels.get(m.path) ?? (focus && m.changed ? m.label : null),
  }));
}

/** The sheet ADR-0057 decides ring bands at: the explorer's reference width (E09's artboard). */
const BAND_REFERENCE = 720;
const bandChoice = new WeakMap<PlotInput, Record<string, boolean>>();
/** Marks per ring, ring 1 first. */
const perRing = (l: Layout) => l.rings.map((b) => l.marks.filter((m) => m.ring === b.ring).length);

/** The layout (ADR-0014). Ring bands follow the pure √ rule unless the capacity floor draws
 *  more marks ring by ring from ring 1 (ADR-0055, ADR-0057 D), decided once per report and
 *  options at BAND_REFERENCE and kept at every width, so a resize moves the rule only where
 *  ring 1 would otherwise lose marks. */
export function layoutPlot(input: PlotInput, options: LayoutOptions): Layout {
  const o = { ...DEFAULTS, includeTests: false, ...options };
  const key = JSON.stringify({ ...o, size: 0, open: 0 });
  const known = bandChoice.get(input) ?? {};
  bandChoice.set(input, known);
  let floor = known[key];
  let atReference: Layout | null = null;
  if (floor === undefined) {
    // Nothing aggregates under the floor: it stands (ADR-0055, E01 to the pixel). Otherwise
    // pure √ unless the floor draws more marks, ring by ring; a full tie goes to pure √.
    const reference = { ...options, size: BAND_REFERENCE, open: undefined };
    atReference = layoutWith(input, reference, true);
    floor = !atReference.aggregates.some((a) => a.ring > 0);
    if (!floor) {
      // More marks wins at the first ring where the two differ, ring 1 first.
      const pure = layoutWith(input, reference, false);
      const [a, b] = [perRing(atReference), perRing(pure)];
      const k = a.findIndex((n, i) => n !== b[i]);
      floor = (a[k] as number) > (b[k] as number);
      if (!floor) atReference = pure;
    }
    known[key] = floor;
  }
  const chosen =
    atReference && !options.open && Math.round(options.size) === BAND_REFERENCE
      ? atReference
      : layoutWith(input, options, floor);
  // Direct dependents are never demoted (HC3): where the other rule draws more of ring 1 at
  // this width (only possible when the chosen one aggregates some of it), it stands here.
  const other = layoutWith(input, options, !floor);
  return (perRing(other)[0] as number) > (perRing(chosen)[0] as number) ? other : chosen;
}

export function layoutWith(input: PlotInput, options: LayoutOptions, floor: boolean): Layout {
  const o = { ...DEFAULTS, includeTests: false, ...options };
  const size = Math.round(o.size);
  const centre = Math.floor(size / 2);
  const d = o.minSpacing + 2; // 2 px for rounding both points to whole pixels
  const { items, unplotted } = collect(input, o.includeTests);
  const { r0, rH } = sheetRadii(size, items.filter((i) => i.changed).length);
  for (const item of items) item.ring = item.changed ? 0 : Math.min(item.hops, o.maxRings);

  // A change with no dependents still gets its first ring, drawn empty: "1 hop 0" (E10b).
  const hasChange = items.some((i) => i.ring === 0);
  const deepest = Math.max(
    hasChange ? 1 : 0,
    items.reduce((m, i) => Math.max(m, i.ring), 0),
  );
  const counts = Array.from(
    { length: deepest },
    (_, k) => items.filter((i) => i.ring === k + 1).length,
  );
  const bands = ringBands(counts, r0, rH, d, floor);
  const farther = items.some((i) => i.hops > o.maxRings && !i.changed);
  const rings: RingBand[] = bands.map((band, k) => ({
    ring: k + 1,
    label: k + 1 === o.maxRings && farther ? `${k + 1}+` : `${k + 1}`,
    ...band,
    count: counts[k] ?? 0,
  }));

  // With tests off, a test sector holding only changed files is not drawn: those files sit at
  // the centre with the rest of the change, and E01 names no test sector (G7).
  const keys = [
    ...new Set(
      items
        .filter(
          (i) =>
            o.includeTests ||
            i.kind !== 'test' ||
            items.some((j) => j.sector === i.sector && j.ring > 0),
        )
        .map((i) => i.sector),
    ),
  ].sort(byCodePoint);
  const spans = sectorSpans(
    keys.map((k) => items.filter((i) => i.sector === k && i.ring > 0).length),
    keys.indexOf(o.open as string),
  );
  const nameOf = (key: string) => key.slice(key.indexOf(':') + 1);
  const lastOf = (name: string) => name.slice(name.lastIndexOf('/') + 1);
  const lasts = keys.filter((k) => k.startsWith('source:')).map((k) => lastOf(nameOf(k)));
  const sectors: Sector[] = keys.map((key, k) => {
    const { start, end } = spans[k] as { start: number; end: number };
    const members = items.filter((i) => i.sector === key);
    const group = key.startsWith('test:') ? 'test' : 'source';
    const name = nameOf(key);
    const last = lastOf(name);
    const shared = lasts.filter((l) => l === last).length > 1;
    return {
      key,
      name,
      label: group === 'source' && !shared ? last : name,
      group,
      start,
      end,
      modules: members.length,
      changed: members.filter((i) => i.changed).length,
    };
  });

  // Segments: one per (ring, sector), plus the changed cluster at the centre.
  interface Segment {
    ring: number;
    sector: string;
    items: Item[];
    geometry: { inner: number; outer: number; start: number; end: number };
    points: Point[] | null;
  }
  const segments: Segment[] = [];
  const changed = items.filter((i) => i.ring === 0);
  if (changed.length) {
    const dc = o.centreSpacing + 2;
    const pad = Math.ceil(dc / 2);
    // Several changed files leave the centre to their "n changed" caption: rows start one
    // spacing further out (E01). Too many for the disc become one counted aggregate.
    const rows =
      changed.length === 1
        ? [0]
        : Array.from(
            { length: Math.max(0, Math.floor((r0 - pad) / dc) - 1) },
            (_, j) => (j + 2) * dc,
          );
    const geometry = { inner: 0, outer: r0, start: 0, end: TURN };
    segments.push({
      ring: 0,
      sector: '',
      items: changed,
      geometry,
      points: placeSegment(changed.length, rows, 0, TURN, dc, centre),
    });
  }
  // A change too large for the disc is one counted mark with its caption under it (anchors.ts):
  // the first ring's marks then keep clear of that caption, however small the sheet (G7).
  const countedChange = segments.some((s) => s.ring === 0 && s.points === null);
  for (const band of rings) {
    const inner =
      band.ring === 1 && countedChange
        ? Math.max(band.inner, CAPTION_CLEAR - Math.ceil(d / 2))
        : band.inner;
    const rows = rowsFor(inner, band.outer, d);
    // The band's ring label sits at north in the gap. A row at the label's radius stops short
    // of it on either side, so no mark lies under the label (handoff north gutter, E01-E05;
    // the 12 px pitch can otherwise reach it, G7). Other rows keep their whole span.
    const labelAt = Math.floor((band.inner + band.outer) / 2);
    for (const sector of sectors) {
      const members = items.filter((i) => i.ring === band.ring && i.sector === sector.key);
      if (!members.length) continue;
      const geometry = {
        inner: band.inner,
        outer: band.outer,
        start: sector.start,
        end: sector.end,
      };
      const limit = (r: number) => {
        // A row meets the label's box if it passes between its top and bottom edges: from the
        // box's near edge out to its far corners, each widened by a mark's half-box.
        const near = labelAt - LABEL_HALF_HEIGHT - MARK_BOX;
        const far = Math.hypot(labelAt + LABEL_HALF_HEIGHT + MARK_BOX, ringLabelHalf(band.count));
        if (r < near || r > far) return geometry;
        const clear = northClear(band.count, r);
        return {
          start: Math.max(geometry.start, clear),
          end: Math.min(geometry.end, TURN - clear),
        };
      };
      segments.push({
        ring: band.ring,
        sector: sector.key,
        items: members,
        geometry,
        points: placeSegment(members.length, rows, geometry.start, geometry.end, d, centre, limit),
      });
    }
  }
  // The mark cap: aggregate the largest segments first (then outer rings, then sector order),
  // and the changed cluster only last.
  let shown = segments.reduce((sum, s) => sum + (s.points ? s.items.length : 0), 0);
  const largestFirst = [...segments].sort(
    (a, b) =>
      Number(a.ring === 0) - Number(b.ring === 0) ||
      Number(a.sector === o.open) - Number(b.sector === o.open) ||
      b.items.length - a.items.length ||
      b.ring - a.ring ||
      byCodePoint(a.sector, b.sector),
  );
  for (const segment of largestFirst) {
    if (shown <= o.maxMarks) break;
    if (!segment.points) continue;
    shown -= segment.items.length;
    segment.points = null;
  }

  const marks: Mark[] = [];
  const aggregates: Aggregate[] = [];
  for (const segment of segments) {
    if (!segment.points) {
      aggregates.push(
        aggregateOf(segment.items, segment.ring, segment.sector, segment.geometry, centre),
      );
      continue;
    }
    segment.items.forEach((item, i) => {
      const p = segment.points?.[i] as Point;
      const bearing = segment.ring === 0 && segment.items.length === 1 ? 0 : p.units;
      const { path, kind, changed: isChanged, hops, ring, basis, status, sector } = item;
      marks.push({
        path,
        kind,
        changed: isChanged,
        hops,
        ring,
        basis,
        status,
        sector,
        x: p.x,
        y: p.y,
        label: null,
        bearing,
      });
    });
  }
  marks.sort((a, b) => byCodePoint(a.path, b.path));
  // An opened sector names no module (E09): its panel does, and the change keeps its count.
  const labelled =
    !o.open && marks.length <= o.labelLimit
      ? placeLabels(marks, aggregates, { size, centre, r0 })
      : marks;
  return {
    size,
    centre,
    r0,
    rings,
    sectors,
    marks: labelled,
    aggregates,
    unplotted: unplotted.map((path) => ({ path, reason: 'name-match' as const })),
  };
}

export interface Leg {
  /** The imported file (nearer the change) and its importer. */
  readonly from: string;
  readonly to: string;
  readonly basis: 'confirmed' | 'conditional' | null;
  readonly line: number | null;
  /** Hops from the change at the leg's far end; null across a cut in a long path. */
  readonly hop: number | null;
  readonly elided: boolean;
  readonly start: { readonly x: number; readonly y: number } | null;
  readonly end: { readonly x: number; readonly y: number } | null;
}

/** Where a why-path shorter than its hops was cut (ADR-0028 keeps its two ends), or -1, and
 *  each kept step's true index along the full path. Shared with the List's legs (inspect.ts). */
export function chainCut(why: readonly string[], hops: number): [number, (i: number) => number] {
  const cut = why.length < hops + 1 ? Math.floor(why.length / 2) : -1;
  return [cut, (i) => (cut >= 0 && i >= cut ? i + hops + 1 - why.length : i)];
}

/** The legs of a course line for `why` (the module first, a changed file last; ADR-0028 keeps
 * the first and last 16 of a longer path), drawn from the change outward. A leg's basis and
 * line come from `edgeOf(importer, imported)`, never guessed; an unplaced end is null. */
export function courseLine(
  layout: Layout,
  why: readonly string[],
  hops: number,
  edgeOf: (
    importer: string,
    imported: string,
  ) => { basis: 'confirmed' | 'conditional'; line: number } | null,
): Leg[] {
  const where = new Map<string, { x: number; y: number }>();
  for (const a of layout.aggregates) for (const m of a.members) where.set(m, { x: a.x, y: a.y });
  for (const m of layout.marks) where.set(m.path, { x: m.x, y: m.y });
  const [cut, trueIndex] = chainCut(why, hops);
  const legs: Leg[] = [];
  for (let i = why.length - 2; i >= 0; i -= 1) {
    const importer = why[i] as string;
    const imported = why[i + 1] as string;
    const elided = i + 1 === cut;
    const edge = elided ? null : edgeOf(importer, imported);
    legs.push({
      from: imported,
      to: importer,
      basis: edge?.basis ?? null,
      line: edge?.line ?? null,
      hop: elided ? null : hops - trueIndex(i),
      elided,
      start: where.get(imported) ?? null,
      end: where.get(importer) ?? null,
    });
  }
  return legs;
}
