// The plot's keyboard model, pure: every focusable thing is a stop on a ring at a bearing.
// The plot is one tab stop with a roving focus (ADR-0014): Left and Right move along a ring by
// bearing, wrapping; Up and Down move to the nearest bearing on the next ring out or in that
// has a stop; Home goes to the change. A ring's label sits in the north gap, so it is the
// first stop on its ring. Roving focus never animates (handoff §5).
import { TURN } from './trig';

export interface Stop {
  /** m:<path> for a mark, a:<ring>:<sector> for an aggregate, r:<ring> for a ring label. */
  readonly id: string;
  readonly ring: number;
  readonly bearing: number;
  readonly kind: 'mark' | 'aggregate' | 'ring';
}

export interface StopSource {
  readonly rings: readonly { readonly ring: number; readonly label?: string }[];
  readonly marks: readonly {
    readonly path: string;
    readonly ring: number;
    readonly bearing: number;
  }[];
  readonly aggregates: readonly {
    readonly ring: number;
    readonly sector: string;
    readonly bearing: number;
  }[];
}

export const markId = (path: string): string => `m:${path}`;
export const aggregateId = (a: { ring: number; sector: string }): string =>
  `a:${a.ring}:${a.sector}`;
export const ringId = (ring: number): string => `r:${ring}`;

const KIND_ORDER = { ring: 0, aggregate: 1, mark: 1 } as const;

/** Every stop, ring by ring; on each ring its label first, then by bearing, then by id. */
export function stopsOf(source: StopSource): Stop[] {
  const stops: Stop[] = [
    ...source.rings.map((r) => ({
      id: ringId(r.ring),
      ring: r.ring,
      bearing: 0,
      kind: 'ring' as const,
    })),
    ...source.marks.map((m) => ({
      id: markId(m.path),
      ring: m.ring,
      bearing: m.bearing,
      kind: 'mark' as const,
    })),
    ...source.aggregates.map((a) => ({
      id: aggregateId(a),
      ring: a.ring,
      bearing: a.bearing,
      kind: 'aggregate' as const,
    })),
  ];
  return stops.sort(
    (a, b) =>
      a.ring - b.ring ||
      KIND_ORDER[a.kind] - KIND_ORDER[b.kind] ||
      a.bearing - b.bearing ||
      (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
  );
}

const apart = (a: number, b: number): number => {
  const d = Math.abs(a - b) % TURN;
  return Math.min(d, TURN - d);
};

function home(stops: readonly Stop[]): string | null {
  return (stops.find((s) => s.ring === 0) ?? stops[0])?.id ?? null;
}

/** The stop on the nearest ring past `from` in `step` direction, nearest in bearing. */
function across(stops: readonly Stop[], from: Stop, step: 1 | -1): Stop {
  const rings = [...new Set(stops.map((s) => s.ring))].sort((a, b) => a - b);
  const next =
    step > 0 ? rings.find((r) => r > from.ring) : rings.filter((r) => r < from.ring).at(-1);
  if (next === undefined) return from;
  let best: Stop | undefined;
  for (const s of stops) {
    if (s.ring !== next) continue;
    if (!best || apart(s.bearing, from.bearing) < apart(best.bearing, from.bearing)) best = s;
  }
  return best ?? from;
}

/** The id to focus after `key`, or null when the key is not the plot's to handle. */
export function move(stops: readonly Stop[], current: string | null, key: string): string | null {
  const keys = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home'];
  if (!keys.includes(key)) return null;
  const at = stops.findIndex((s) => s.id === current);
  const from = stops[at];
  if (key === 'Home' || !from) return home(stops);
  if (key === 'ArrowUp' || key === 'ArrowDown')
    return across(stops, from, key === 'ArrowUp' ? 1 : -1).id;
  const ring = stops.filter((s) => s.ring === from.ring);
  const i = ring.indexOf(from);
  const step = key === 'ArrowRight' ? 1 : -1;
  return (ring[(i + step + ring.length) % ring.length] as Stop).id;
}
