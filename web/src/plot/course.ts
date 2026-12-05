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
  readonly label: { readonly x: number; readonly y: number; readonly text: string } | null;
}

const LABEL_GAP = 16; // past the 20 px badge's edge, at 12 px text

const baseName = (path: string) => path.slice(path.lastIndexOf('/') + 1);

export function courseOf(legs: readonly Leg[]): CourseLeg[] {
  return legs.flatMap((leg, i) => {
    if (!leg.start || !leg.end || !leg.basis || leg.elided) return [];
    const badge = {
      x: Math.round((leg.start.x + leg.end.x) / 2),
      y: Math.round((leg.start.y + leg.end.y) / 2),
    };
    const label =
      leg.line === null
        ? null
        : { x: badge.x + LABEL_GAP, y: badge.y, text: `${baseName(leg.to)}:${leg.line}` };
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
}

/** Every file on the course line, so the plot can dim the rest. */
export function onCourse(legs: readonly Leg[]): ReadonlySet<string> {
  return new Set(legs.flatMap((l) => [l.from, l.to]));
}
