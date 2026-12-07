// Where Plot.svelte draws everything that is not a mark: the double neatline, ring labels in
// the north gap, sector ticks and labels in the margin, aggregate bars, the not-analysed place
// and the centre caption. Pure and deterministic like the layout; the component only draws
// these numbers (handoff §1 "Node and ring geometry", E01, E09).
import { around, overlaps, type Aggregate, type Box, type Layout, type Sector } from './layout';
import { sinCosTurn } from './trig';

export interface Line {
  readonly x1: number;
  readonly y1: number;
  readonly x2: number;
  readonly y2: number;
}
export interface Point {
  readonly x: number;
  readonly y: number;
}
export interface Rect {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}
export interface SectorLabel {
  readonly key: string;
  /** The whole label, "github 1", for its width; drawn as `name` and `count` (E01). */
  readonly text: string;
  readonly name: string;
  /** The sector's dependents: its modules less its changed files, as E01 counts them. */
  readonly count: number;
  readonly changed: number;
  /** The sector opened from the plot or the list (E09 "pkg7 (open)"). */
  readonly open: boolean;
  /** Where it is drawn, both lines: a focus's names keep off it (G7). */
  readonly box: Box;
  readonly x: number;
  readonly y: number;
  readonly anchor: 'start' | 'middle' | 'end';
}
export interface PlotAnchors {
  /** Inside an empty first ring, under the change: where E10b says nobody imports it. */
  readonly emptyNote: Point | null;
  /** Each ring's band as an annulus: a circle stroked across the band, at its middle radius.
   *  Bands do not overlap, so one can come forward while the others recede (C12.4c). */
  readonly bands: readonly { readonly ring: number; readonly r: number; readonly width: number }[];
  /** Double neatline: 1.5 px outer at inset 0.75, 0.75 px inner at inset 7 (handoff §1). */
  readonly frame: { readonly outer: Rect; readonly inner: Rect };
  /** Ring labels, each with the box its focus ring is drawn around. A label past ring 1 with a
   *  mark or a bar's stroke under it is `buried`: it shows its hop numeral alone in `short`,
   *  and the whole label when revealed (ADR-0057 F). */
  readonly ringLabels: readonly {
    readonly ring: number;
    readonly x: number;
    readonly y: number;
    readonly box: Rect;
    readonly buried: boolean;
    readonly short: Rect;
  }[];
  /** Short ticks outside the outer ring at the boundaries of labelled sectors; an opened
   *  sector's run in from the disc (E09). */
  readonly ticks: readonly (Line & { readonly open: boolean })[];
  /** Sector labels that fit; a label that would collide is left to the list. */
  readonly sectorLabels: readonly SectorLabel[];
  /** Module labels that give way to a sector label (a count outranks a name): hidden. */
  readonly shed: ReadonlySet<string>;
  /** One radial bar per aggregate, its length linear in the count (E09). */
  readonly bars: readonly (Line & { readonly key: string; readonly mid: Point })[];
  /** Where an aggregate's focus and selection rings are drawn, by aggregate key. */
  readonly aggregateFocus: readonly (Point & { readonly key: string })[];
  /** Hit-circle radius by mark path and aggregate key: never overlapping (ADR-0053). */
  readonly hits: ReadonlyMap<string, number>;
  /** The not-analysed place in the bottom-right corner: a hatched swatch and its words. */
  readonly notAnalysed: {
    readonly swatch: Rect;
    readonly text: { readonly x: number; readonly y: number };
  };
  /** The "n changed" caption at the centre, when the change is more than one mark; `box` is
   *  where a leg passing under it is knocked out (CRITIQUE-2 #3). */
  readonly caption: {
    readonly x: number;
    readonly y: number;
    /** The 34 px count among several changed marks; 12 px under one mark or an aggregate. */
    readonly large: boolean;
    readonly box: Rect;
  } | null;
  /** Fixed words a course label and a focus's name keep off: the caption and the ring labels
   *  (G7 round 13: "bench_snapshot.py:29" lay over "1 hop 29"). */
  readonly fixed: readonly Box[];
}

const FRAME_OUTER = 0.75;
const FRAME_INNER = 7;
const TICK_FROM = 4;
const TICK_TO = 10;
const SECTOR_LABEL_GAP = 18;
const LETTER_ADVANCE = 6.5; // Plex Sans Condensed at 12 px, per code point, generously
const LINE_HEIGHT = 16;
/** Half the 24 px desktop hit target (--hit-target). */
const HIT_RADIUS = 12;
const FRAME_PAD = 4;
const BAR_PAD = 2;
/** Half the aggregate bar's 2 px stroke (tokens.css --aggregate-bar-width; E09). */
const BAR_HALF = 1;
const CAPTION_BELOW = 18;
const CAPTION_HALF_WIDTH = 28; // "changed" or a four-digit count at 12 px
/** The 34 px centre count (text is middle-aligned): its middle above the centre, the box above
 *  and below that middle ("changed" sits 24 px under it), half a digit's width (Plex Sans
 *  Condensed 600 tabular figures) and the least half-width ("changed" at 12 px). */
const LARGE_MIDDLE = -6;
const LARGE_ABOVE = 14;
const LARGE_BELOW = 32;
const LARGE_DIGIT_HALF = 10;
const LARGE_HALF_MIN = 21;
const MARK_HALF = 6;
/** A node keeps this far inside its band: its 4 px radius and a pixel. */
const NODE_EDGE = 5;
const PLACE_TEXT_WIDTH = 96; // "Not analysed 2000"
const RING_TEXT_CHARS = 8; // "8+ hops " before the count
const RING_ADVANCE = 7;

const apart = (a: Box, b: Box): boolean => !overlaps(a, b);
/** Labels keep this much air between them, so two never read as one string. */
const LABEL_CLEARANCE = 4;
const grown = (b: Box): Box => ({
  left: b.left - LABEL_CLEARANCE,
  top: b.top - LABEL_CLEARANCE,
  right: b.right + LABEL_CLEARANCE,
  bottom: b.bottom + LABEL_CLEARANCE,
});
const PLACE_INSET = 20;
const SWATCH_W = 22;
const SWATCH_H = 10;
const SWATCH_GAP = 6;
const SIDE = 0.25; // |sin| below this reads as top or bottom: centre the label
/** Above this many sectors only a sample is named, about SECTOR_LABEL_SAMPLE of them (E09). */
const SECTOR_LABEL_LIMIT = 24;
const SECTOR_LABEL_SAMPLE = 10;
/** How far a changed sector's label may slide from its middle, in turn units (5760 a turn),
 *  nearest first, from half a degree out to 15 degrees, so it stays beside its sector. */
const CHANGED_SLIDE = [8, 16, 32, 48, 64, 96, 128, 160, 192, 240];

const point = (centre: number, r: number, units: number) => {
  const [s, c] = sinCosTurn(units);
  return { x: centre + Math.round(r * s), y: centre - Math.round(r * c), s };
};

/** The words a sector label shows: the name (or "top level") and its module count. */
const sectorName = (sector: Pick<Sector, 'label'>) =>
  sector.label === '' ? 'top level' : sector.label;
/** "github 1": the sector's name and its dependents, its changed files left to their own line
 *  ("4 changed"), so E01's counts sum to the dependents (37 on 3541022). */
export function sectorText(sector: Pick<Sector, 'label' | 'modules' | 'changed'>): string {
  return `${sectorName(sector)} ${sector.modules - sector.changed}`;
}

function barKey(a: Pick<Aggregate, 'ring' | 'sector'>): string {
  return `${a.ring}:${a.sector}`;
}

/** `open`: the opened sector's key; it is always named, first, and its bounds ticked (E09). */
export function anchorsFor(layout: Layout, open: string | null = null): PlotAnchors {
  const { size, centre } = layout;
  const rH = layout.rings.at(-1)?.outer ?? layout.r0;
  const frame = {
    outer: {
      x: FRAME_OUTER,
      y: FRAME_OUTER,
      width: size - 2 * FRAME_OUTER,
      height: size - 2 * FRAME_OUTER,
    },
    inner: {
      x: FRAME_INNER,
      y: FRAME_INNER,
      width: size - 2 * FRAME_INNER,
      height: size - 2 * FRAME_INNER,
    },
  };
  const ringLabels = layout.rings.map((band) => {
    const y = centre - Math.floor((band.inner + band.outer) / 2);
    const half = Math.ceil(((RING_TEXT_CHARS + String(band.count).length) * RING_ADVANCE) / 2);
    const box = { x: centre - half, y: y - LINE_HEIGHT / 2, width: 2 * half, height: LINE_HEIGHT };
    const numeral = Math.ceil((band.label.length * RING_ADVANCE) / 2) + 2;
    const short = { ...box, x: centre - numeral, width: 2 * numeral };
    return { ring: band.ring, x: centre, y, box, short };
  });

  const swatch = {
    x: size - PLACE_INSET - SWATCH_W,
    y: size - PLACE_INSET - SWATCH_H,
    width: SWATCH_W,
    height: SWATCH_H,
  };
  const placeText = { x: swatch.x - SWATCH_GAP, y: swatch.y + SWATCH_H / 2 };
  // The not-analysed place and the ring labels are fixed: sector labels give way to them.
  const placeBox = {
    left: placeText.x - PLACE_TEXT_WIDTH,
    top: placeText.y - LINE_HEIGHT / 2,
    right: swatch.x + SWATCH_W,
    bottom: placeText.y + LINE_HEIGHT / 2,
  };
  const ringBoxes: Box[] = ringLabels.map(({ box }) => ({
    left: box.x,
    top: box.y,
    right: box.x + box.width,
    bottom: box.y + box.height,
  }));
  const markBoxes: Box[] = layout.marks.map((m) => ({
    left: m.x - MARK_HALF,
    top: m.y - MARK_HALF,
    right: m.x + MARK_HALF,
    bottom: m.y + MARK_HALF,
  }));
  // A group of one is drawn as its node at its group's place, unless a ring label or another
  // node is there (a sector at north sits under the ring labels' column; two narrow sectors'
  // nodes would print on each other, G7 round 14): then it takes the first place in its own
  // sector and band clear of both, nearest its middle bearing (CRITIQUE-2 #8). Placed once, in
  // the layout's order, so each node keeps clear of those before it.
  const nodes: Point[] = layout.marks.map((m) => ({ x: m.x, y: m.y }));
  const singles = new Map<string, Point>();
  const singleAt = (a: (typeof layout.aggregates)[number]): Point => {
    const done = singles.get(barKey(a));
    if (done) return done;
    const mid = (a.start + a.end) / 2;
    // Clear of the ring labels and a node's width from every node (then a pixel less, where a
    // band is too narrow to stagger two neighbours); failing that, clear of the
    // labels and just off the other nodes (a phone's 3 px sectors); and where a sector beside
    // north lies wholly in the labels' column, clear of the nodes alone (the label then shows
    // its numeral, ADR-0057 F).
    const clear = (p: Point, labels: boolean, pitch: number) =>
      (!labels || ringBoxes.every((b) => apart(grown(around(p.x, p.y, MARK_HALF)), b))) &&
      nodes.every((n) => Math.hypot(n.x - p.x, n.y - p.y) >= Math.abs(pitch));
    let at: Point = { x: a.x, y: a.y };
    // Nearest bearing to the middle first, inside its own sector only, at every radius.
    const span = Math.floor((a.end - a.start) / 2);
    // Pitches in px: 10 keeps two outlined nodes apart, each next one is the most a tighter band
    // allows, 3 still leaves each a hit circle. A negative pitch leaves the labels out.
    search: for (const pitch of [10, 9, 8, 7, 6, 5, 4, 3, -10, -8, -6, -3]) {
      const labels = pitch > 0;
      if (clear(at, labels, pitch)) break;
      for (let k = 0; k <= span; k += 1) {
        for (const units of k === 0 ? [mid] : [mid + k, mid - k]) {
          for (let r = a.inner + NODE_EDGE; r <= a.outer - NODE_EDGE; r += 1) {
            const p = point(centre, r, units);
            if (clear(p, labels, pitch)) {
              at = { x: p.x, y: p.y };
              break search;
            }
          }
        }
      }
    }
    nodes.push(at);
    singles.set(barKey(a), at);
    return at;
  };
  // A one-module group's node is an obstacle to a sector label, as a mark is (G7 round 11).
  const singleBoxes: Box[] = layout.aggregates.flatMap((a) => {
    if (a.ring === 0 || a.count > 1) return [];
    const p = singleAt(a);
    return [around(p.x, p.y, MARK_HALF)];
  });
  // Module labels are not obstacles here: a sector label (a count) is placed first and a
  // module label (a name) that would touch it gives way, below (CRITIQUE-2 #2).
  const placed: Box[] = [placeBox, ...ringBoxes, ...markBoxes, ...singleBoxes];
  const sectorBoxes: Box[] = [];
  // A sector holding part of the change is placed first: its magenta "n changed" is the
  // change's own label and is never the one shed (CRITIQUE-2 #7).
  const bySize = [...layout.sectors].sort(
    (a, b) =>
      Number(b.key === open) - Number(a.key === open) ||
      Number(b.changed > 0) - Number(a.changed > 0) ||
      b.modules - a.modules ||
      (a.key < b.key ? -1 : 1),
  );
  const labels = new Map<string, SectorLabel>();
  // A very divided sheet (E09: 100 packages) names about ten sectors, evenly spread, and every
  // sector holding the change: a full ring of names and ticks reads as a bezel (CRITIQUE-2 #8).
  const step =
    layout.sectors.length > SECTOR_LABEL_LIMIT
      ? Math.ceil(layout.sectors.length / SECTOR_LABEL_SAMPLE)
      : 1;
  const eligible = new Set(
    layout.sectors.flatMap((s, i) =>
      i % step === 0 || s.changed > 0 || s.key === open ? [s.key] : [],
    ),
  );
  for (const sector of bySize) {
    if (!eligible.has(sector.key)) continue;
    const isOpen = sector.key === open;
    const text = isOpen ? `${sectorText(sector)} (open)` : sectorText(sector);
    // Both lines count: "a< 1" may sit over a wider "1 changed" (break-ui at 390, C10.7).
    const longest = Math.max(
      [...text].length,
      sector.changed > 0 ? [...`${sector.changed} changed`].length : 0,
    );
    const width = Math.ceil(longest * LETTER_ADVANCE);
    const height = sector.changed > 0 ? 2 * LINE_HEIGHT : LINE_HEIGHT;
    const mid = (sector.start + sector.end) / 2;
    // A sector holding part of the change may slide its label along the margin to find room:
    // its "n changed" is the change's label (CRITIQUE-2 #7). Any other sector tries its middle.
    const bearings =
      sector.changed > 0 || isOpen
        ? [0, ...CHANGED_SLIDE.flatMap((k) => [k, -k])].map((k) => mid + k)
        : [mid];
    for (const units of bearings) {
      const p = point(centre, rH + SECTOR_LABEL_GAP, units);
      const anchor = p.s > SIDE ? 'start' : p.s < -SIDE ? 'end' : 'middle';
      const left0 =
        anchor === 'start' ? p.x : anchor === 'end' ? p.x - width : p.x - Math.ceil(width / 2);
      // Over the north of the sheet a second line would run down into the outer ring, beside its
      // ring label ("8 hops 6" then "1 changed"): there the label stands on its last line (E09).
      const lift = anchor === 'middle' && p.y < centre ? height - LINE_HEIGHT : 0;
      const top0 = p.y - LINE_HEIGHT / 2 - lift;
      // A label too wide for the margin is pulled back inside the inner neatline, not dropped.
      const lo = FRAME_INNER + FRAME_PAD;
      const hi = size - FRAME_INNER - FRAME_PAD;
      const dx = left0 < lo ? lo - left0 : left0 + width > hi ? hi - (left0 + width) : 0;
      const dy = top0 < lo ? lo - top0 : top0 + height > hi ? hi - (top0 + height) : 0;
      const box = {
        left: left0 + dx,
        top: top0 + dy,
        right: left0 + dx + width,
        bottom: top0 + dy + height,
      };
      const inside = box.left >= lo && box.top >= lo && box.right <= hi && box.bottom <= hi;
      const clear = placed.every((o) => apart(box, o));
      if (!inside || !clear) continue;
      placed.push(box);
      sectorBoxes.push(box);
      labels.set(sector.key, {
        key: sector.key,
        text,
        name: sectorName(sector),
        count: sector.modules - sector.changed,
        changed: sector.changed,
        open: isOpen,
        x: p.x + dx,
        y: p.y - lift + dy,
        anchor,
        box,
      });
      break;
    }
  }
  const sectorLabels = layout.sectors.flatMap((s) => labels.get(s.key) ?? []);
  // A boundary tick only beside a labelled sector: a ring of unlabelled ticks reads as a bezel
  // (no radar costume, design-language), and a tick names nothing on its own (CRITIQUE-2 #8).
  const tickUnits = [
    ...new Set(
      // The opened sector's two rules are always drawn, whether or not its label found room.
      layout.sectors.flatMap((s) => (labels.has(s.key) || s.key === open ? [s.start, s.end] : [])),
    ),
  ].sort((a, b) => a - b);
  // An opened sector's bounds run in from the disc: E09's two rules round pkg7.
  const opened = layout.sectors.find((s) => s.key === open);
  const ticks = tickUnits.map((units) => {
    const open = units === opened?.start || units === opened?.end;
    const a = point(centre, open ? layout.r0 : rH + TICK_FROM, units);
    const b = point(centre, rH + TICK_TO, units);
    return { x1: a.x, y1: a.y, x2: b.x, y2: b.y, open };
  });
  const shed = new Set(
    layout.marks.flatMap((m) => {
      const box = m.label?.box;
      // A name gives way to a sector label and to the "Not analysed" place (fixed words).
      return box && [...sectorBoxes, placeBox].some((b) => !apart(grown(box), b)) ? [m.path] : [];
    }),
  );

  const most = layout.aggregates.reduce((m, a) => (a.ring > 0 ? Math.max(m, a.count) : m), 0);
  // A group of one is drawn as its node, never as a bar: a long stroke for the smallest count
  // reads as a sweep arm (CRITIQUE-2 #8).
  const bars = layout.aggregates
    .filter((a) => a.ring > 0 && a.count > 1)
    .map((a) => {
      const room = Math.max(1, a.outer - a.inner - 2 * BAR_PAD);
      const length = Math.max(2, Math.round((room * a.count) / most));
      const mid = (a.start + a.end) / 2;
      const from = point(centre, a.inner + BAR_PAD, mid);
      const to = point(centre, a.inner + BAR_PAD + length, mid);
      const centreOfBar = point(centre, a.inner + BAR_PAD + Math.floor(length / 2), mid);
      return {
        key: barKey(a),
        x1: from.x,
        y1: from.y,
        x2: to.x,
        y2: to.y,
        mid: { x: centreOfBar.x, y: centreOfBar.y },
      };
    });

  // A bar buries a label where its stroke, not its bounding box, meets the label's box.
  // 128 samples: a bar is no longer than its band (under 256 px on a 1024 sheet), so they lie
  // under 2 px apart, within the stroke's 2 px.
  const crosses = (b: Box, l: Line) => {
    for (let i = 0; i <= 128; i += 1)
      if (
        overlaps(
          around(l.x1 + ((l.x2 - l.x1) * i) / 128, l.y1 + ((l.y2 - l.y1) * i) / 128, BAR_HALF),
          b,
        )
      )
        return true;
    return false;
  };
  const changedMarks = layout.marks.filter((m) => m.ring === 0).length;
  // One changed file whose name is not drawn (a large report labels no marks) still says
  // "1 changed" under its mark: magenta is never alone (CRITIQUE-2 #7).
  const unnamedChange =
    changedMarks === 1 &&
    layout.marks.some((m) => m.ring === 0 && (m.label === null || shed.has(m.path)));
  const changedAggregate = layout.aggregates.some((a) => a.ring === 0);
  // Several changed marks leave the centre to the caption; an aggregated change keeps its
  // filled mark at the centre and the caption sits below it. A caption that would touch a
  // mark or a label is dropped: the count is also in the plot's summary and the title block.
  // The caption of an aggregated or unnamed change is its only words, so it is never dropped
  // (magenta is never alone, CRITIQUE-2 #7): it goes below the mark, else above it, clear of
  // every other mark and ring label, and a module name in its way gives way to it (G7).
  const required = changedAggregate || unnamedChange;
  // Among several changed marks the count is the largest figure on the plot (34 px, CRITIQUE-0
  // 1; E01, S01), just above the centre with "changed" under it. Under one mark or an
  // aggregate it stays at 12 px, two lines from its top.
  const large = !required && changedMarks > 1;
  const halfLarge = Math.max(LARGE_HALF_MIN, String(changedMarks).length * LARGE_DIGIT_HALF);
  const boxAt = (p: { x: number; y: number }): Box =>
    large
      ? {
          left: p.x - halfLarge,
          top: p.y - LARGE_ABOVE,
          right: p.x + halfLarge,
          bottom: p.y + LARGE_BELOW,
        }
      : {
          left: p.x - CAPTION_HALF_WIDTH,
          top: p.y - LINE_HEIGHT / 2,
          right: p.x + CAPTION_HALF_WIDTH,
          bottom: p.y + LINE_HEIGHT * 1.5,
        };
  const others = markBoxes.filter((_, i) => layout.marks[i]?.ring !== 0);
  const changeY = layout.aggregates.find((a) => a.ring === 0)?.y ?? centre;
  // Under the mark, and inside the disc: on a phone's 38 px disc the two lines sit closer to
  // the mark, so their ground patch never covers a ring-1 mark (G7 round 11).
  const below = Math.min(CAPTION_BELOW, Math.floor(layout.r0 - LINE_HEIGHT * 1.5));
  const candidates = required
    ? [
        { x: centre, y: changeY + below },
        { x: centre, y: centre + below },
        { x: centre, y: centre - CAPTION_BELOW - LINE_HEIGHT * 2 },
      ]
    : changedMarks > 1
      ? [{ x: centre, y: centre + LARGE_MIDDLE }]
      : [];
  const at = required
    ? (candidates.find((p) => [...ringBoxes, ...others].every((o) => apart(boxAt(p), o))) ??
      candidates[0])
    : candidates[0];
  const captionBox = at && boxAt(at);
  // The count of several changed marks is kept too, so a name in its way gives way as well.
  if ((required || large) && captionBox) {
    for (const m of layout.marks)
      if (m.ring !== 0 && m.label && !apart(captionBox, m.label.box)) shed.add(m.path);
  }
  const kept = layout.marks.flatMap((m) => (m.label && !shed.has(m.path) ? [m.label.box] : []));
  // Several changed marks carry no names (E01), so their count is their only words: kept.
  const taken: Box[] = required || large ? [] : [...ringBoxes, ...markBoxes, ...kept];
  const caption =
    at && captionBox && taken.every((o) => apart(captionBox, o))
      ? {
          ...at,
          large,
          box: {
            x: captionBox.left,
            y: captionBox.top,
            width: captionBox.right - captionBox.left,
            height: captionBox.bottom - captionBox.top,
          },
        }
      : null;
  const aggregateFocus = layout.aggregates.map((a) => {
    const bar = bars.find((b) => b.key === barKey(a));
    if (bar) return { key: barKey(a), ...bar.mid };
    return { key: barKey(a), ...(a.ring > 0 ? singleAt(a) : { x: a.x, y: a.y }) };
  });
  // A label is buried by a bar's stroke or a drawn node: a mark, or a one-module group drawn
  // as its node (G7 round 9).
  const ringStops = ringLabels.map((label, k) => {
    const b = ringBoxes[k] as Box;
    const buried =
      label.ring > 1 &&
      ([...layout.marks, ...aggregateFocus].some((p) => overlaps(around(p.x, p.y, MARK_HALF), b)) ||
        bars.some((bar) => crosses(b, bar)));
    return { ...label, buried };
  });
  return {
    bands: layout.rings.map((band) => ({
      ring: band.ring,
      r: (band.inner + band.outer) / 2,
      width: band.outer - band.inner,
    })),
    frame,
    ringLabels: ringStops,
    ticks,
    sectorLabels,
    shed,
    bars,
    aggregateFocus,
    hits: hitRadii(layout, aggregateFocus),
    notAnalysed: { swatch, text: placeText },
    caption,
    fixed: [...(caption && captionBox ? [captionBox] : []), ...ringBoxes],
    // E10b: one ring, drawn empty, around a change (its marks, or one counted dot, G7): the
    // middle of the ring, under the centre. E10a, with nothing changed, has neither.
    emptyNote:
      layout.rings.length === 1 &&
      layout.rings[0]?.count === 0 &&
      layout.marks.length + layout.aggregates.length
        ? { x: centre, y: centre + Math.round((layout.r0 + layout.rings[0].outer) / 2) }
        : null,
  };
}

/** Each stop's hit circle: the 24 px target, or half the distance to its nearest neighbour
 *  (marks and aggregates alike) when that is less, so no two circles overlap and a pointer
 *  never picks a neighbour (ADR-0053). Keyed by mark path and by aggregate key. */
function hitRadii(
  layout: Layout,
  focus: readonly (Point & { readonly key: string })[],
): ReadonlyMap<string, number> {
  const stops = [
    ...layout.marks.map((m) => ({ key: m.path, x: m.x, y: m.y })),
    ...focus.map((f) => ({ key: f.key, x: f.x, y: f.y })),
  ];
  const radii = new Map<string, number>();
  for (const a of stops) {
    let nearest = Number.POSITIVE_INFINITY;
    for (const b of stops) {
      if (a === b) continue;
      nearest = Math.min(nearest, Math.hypot(a.x - b.x, a.y - b.y));
    }
    radii.set(a.key, Math.min(HIT_RADIUS, Math.floor(nearest / 2)));
  }
  return radii;
}

export { barKey };
