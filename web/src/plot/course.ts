// Where the course line's pieces are drawn (handoff E02): each leg is a straight line from the
// imported file to its importer, with a hop badge at its middle and "file:line" beside it.
// Pure, like the layout; Plot.svelte only draws these numbers. A leg without both ends placed,
// without an edge in the report, or across a cut in a long path draws no line.
import type { Leg } from './layout';

export interface CourseLeg {
  readonly key: string;
  /** The leg's importer: the file at its far end from the change. */
  readonly to: string;
  readonly basis: 'confirmed' | 'conditional';
  readonly hop: number | null;
  readonly x1: number;
  readonly y1: number;
  readonly x2: number;
  readonly y2: number;
  readonly badge: { readonly x: number; readonly y: number };
  readonly label: {
    readonly x: number;
    readonly y: number;
    readonly text: string;
    readonly anchor: 'start' | 'end';
  } | null;
}

interface Box {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

const LABEL_GAP = 16; // past the 20 px badge's edge, at 12 px text
const ADVANCE = 7.2; // Plex Mono at 12 px, per code point (layout.ts LABEL_ADVANCE)
const HALF_HEIGHT = 8; // half a 16 px line
const BADGE_HALF = 10; // the 20 px hop badge
const STEP = 4; // how finely a leg is walked when testing it against a label

const overlaps = (a: Box, b: Box) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const around = (x: number, y: number, half: number): Box => ({
  left: x - half,
  top: y - half,
  right: x + half,
  bottom: y + half,
});
/** The box a leg label's text takes, for its placement and for tests. */
export function textBox(x: number, y: number, text: string, anchor: 'start' | 'end'): Box {
  const width = Math.ceil([...text].length * ADVANCE);
  return {
    left: anchor === 'start' ? x : x - width,
    top: y - HALF_HEIGHT,
    right: anchor === 'start' ? x + width : x,
    bottom: y + HALF_HEIGHT,
  };
}

const baseName = (path: string) => path.slice(path.lastIndexOf('/') + 1);

export function courseOf(legs: readonly Leg[], avoid: readonly Box[] = []): CourseLeg[] {
  // The legs' own labels and badges must not overprint each other either: a label that
  // would overprint one goes to the other side of its badge, and is dropped if both sides are
  // taken (its file:line is in the inspector and the list). CRITIQUE-2 #1. Nor may a label lie
  // on the change's caption (`avoid`) or under a leg, its own included (G7).
  const taken: Box[] = [...avoid];
  const drawn = legs.flatMap((leg, i) => {
    if (!leg.start || !leg.end || !leg.basis || leg.elided) return [];
    const badge = {
      x: Math.round((leg.start.x + leg.end.x) / 2),
      y: Math.round((leg.start.y + leg.end.y) / 2),
    };
    const label =
      leg.line === null
        ? null
        : {
            x: badge.x + LABEL_GAP,
            y: badge.y,
            text: `${baseName(leg.to)}:${leg.line}`,
            anchor: 'start' as 'start' | 'end',
          };
    return [
      {
        key: `${i}:${leg.to}`,
        to: leg.to,
        basis: leg.basis,
        hop: leg.hop,
        x1: leg.start.x,
        y1: leg.start.y,
        x2: leg.end.x,
        y2: leg.end.y,
        badge,
        label,
      },
    ];
  });
  for (const leg of drawn)
    if (leg.hop !== null) taken.push(around(leg.badge.x, leg.badge.y, BADGE_HALF));
  return drawn.map((leg) => {
    if (!leg.label) return leg;
    const { text, y: level } = leg.label;
    // Beside the badge, right then left; a leg that runs level with its badge would cross
    // either, so then just above or below it, on the right.
    const lift = BADGE_HALF + HALF_HEIGHT;
    const sides = [
      { x: leg.badge.x + LABEL_GAP, y: level, anchor: 'start' as const },
      { x: leg.badge.x - LABEL_GAP, y: level, anchor: 'end' as const },
      { x: leg.badge.x + LABEL_GAP, y: level - lift, anchor: 'start' as const },
      { x: leg.badge.x + LABEL_GAP, y: level + lift, anchor: 'start' as const },
    ];
    for (const side of sides) {
      const box = textBox(side.x, side.y, text, side.anchor);
      if (taken.some((t) => overlaps(t, box))) continue;
      if (drawn.some((other) => crosses(other, box))) continue;
      taken.push(box);
      return { ...leg, label: { x: side.x, y: side.y, text, anchor: side.anchor } };
    }
    return { ...leg, label: null };
  });
}

/** Whether a leg (a straight line) passes through a box: walked in short steps. */
export function crosses(leg: CourseLeg, box: Box): boolean {
  const length = Math.hypot(leg.x2 - leg.x1, leg.y2 - leg.y1);
  const steps = Math.max(1, Math.ceil(length / STEP));
  for (let k = 0; k <= steps; k += 1) {
    const x = leg.x1 + ((leg.x2 - leg.x1) * k) / steps;
    const y = leg.y1 + ((leg.y2 - leg.y1) * k) / steps;
    if (x > box.left && x < box.right && y > box.top && y < box.bottom) return true;
  }
  return false;
}

/** The module labels that give way to a drawn course line: every one that a leg, a hop badge
 *  or a leg's file:line label would overprint. The course's own words always read; a module
 *  that gives way is still a mark, named on focus and in the list (CRITIQUE-2 #1). */
export function yielding(
  marks: readonly {
    readonly path: string;
    readonly changed?: boolean;
    readonly label: { readonly box: Box } | null;
  }[],
  legs: readonly CourseLeg[],
): ReadonlySet<string> {
  if (legs.length === 0) return new Set();
  const course: Box[] = legs.flatMap((leg) => [
    ...(leg.hop !== null ? [around(leg.badge.x, leg.badge.y, BADGE_HALF)] : []),
    ...(leg.label ? [textBox(leg.label.x, leg.label.y, leg.label.text, leg.label.anchor)] : []),
  ]);
  const out = new Set<string>();
  for (const m of marks) {
    // A changed file's name never gives way: it is the change's own words, and magenta is
    // never alone (CRITIQUE-2 #7, G7). The course's labels keep off it instead (Plot).
    if (!m.label || m.changed) continue;
    const box = m.label.box;
    if (course.some((c) => overlaps(c, box)) || legs.some((leg) => crosses(leg, box)))
      out.add(m.path);
  }
  return out;
}

/** Every file on the course line, so the plot can dim the rest. */
export function onCourse(legs: readonly Leg[]): ReadonlySet<string> {
  return new Set(legs.flatMap((l) => [l.from, l.to]));
}
