// SVG stroke geometry for the four line styles (design/HANDOFF_SUMMARY.md §1, D01 "Line
// styles"). SVG attributes need numbers, so the pattern values live here as well as in
// tokens.css; geometry.test.ts holds the two in step.
import type { Basis, NodeKind } from './basis';

/** Handoff values at 1x. At 2x the same CSS px are drawn on a denser grid (D01 "Edge 2x"). */
export const PATTERN = {
  stroke: 1.5,
  heuristicStroke: 1.75,
  edgeConditional: '6 3',
  edgeHeuristic: '0 3.5',
  underlineConditional: '4 2',
  /** 1 px square dots every 3 px, offset half a pixel so each lands on a whole pixel
   *  (CRITIQUE-1 finding 2; the handoff's round dots every 2.5 px rendered at 3.2:1). */
  underlineHeuristic: '1 2',
  underlineHeuristicOffset: '0.5',
  hatchStrip: 3,
  nodeHatchPitch: 2.5,
  nodeHatchLine: 0.75,
  placeHatchPeriod: 5,
  /** Node outline: exactly four dashes, 60 % on, each centred on its quarter. */
  outlineDashes: 4,
  outlineOn: 0.6,
  /** Node outline: a whole number of dots, one per 4 px of perimeter, never fewer than six. */
  outlineDotPitch: 4,
  outlineMinDots: 6,
  /** Not analysed has no edge; its node outline is a thin solid line over the hatch. */
  notAnalysedOutline: 1,
} as const;

/** Node geometry at the 8 px base size (handoff §1 "Node and ring geometry"). */
export const NODE = {
  /** A changed source node is r 4.5 against r 4. */
  changedGrowth: 0.5,
  selectRing: 8.5,
  focusRing: 11,
} as const;

/** D01 scales the stroke with the node: 1.5 px at 8 px, 1.875 at 10, 2.25 at 12. */
export const NODE_BASE_SIZE = 8;

export interface Stroke {
  width: number;
  dasharray?: string;
  dashoffset?: string;
  linecap: 'butt' | 'round';
}

const fixed = (n: number) => n.toFixed(2);

export function perimeter(kind: NodeKind, size: number): number {
  return kind === 'source' ? Math.PI * size : 4 * size;
}

/**
 * The outline stroke of a node mark of `size` px (diameter or side). A node outline always ends
 * on a whole dash or dot, so the pattern never breaks where the path closes.
 */
export function outlineStroke(kind: NodeKind, basis: Basis, size = NODE_BASE_SIZE): Stroke {
  const scale = size / NODE_BASE_SIZE;
  const p = perimeter(kind, size);
  switch (basis) {
    case 'confirmed':
      return { width: PATTERN.stroke * scale, linecap: 'butt' };
    case 'conditional': {
      const period = p / PATTERN.outlineDashes;
      const on = period * PATTERN.outlineOn;
      return {
        width: PATTERN.stroke * scale,
        dasharray: `${fixed(on)} ${fixed(period - on)}`,
        dashoffset: fixed(on / 2),
        linecap: 'butt',
      };
    }
    case 'heuristic': {
      const dots = Math.max(PATTERN.outlineMinDots, Math.floor(p / PATTERN.outlineDotPitch));
      return {
        width: PATTERN.heuristicStroke * scale,
        dasharray: `0 ${fixed(p / dots)}`,
        linecap: 'round',
      };
    }
    case 'not-analysed':
      return { width: PATTERN.notAnalysedOutline * scale, linecap: 'butt' };
  }
}

export type LineRole = 'edge' | 'underline';

/** An edge (1.5 px) or a 1 px underline. Not analysed has no line: it is a hatched strip. */
export function lineStroke(basis: Exclude<Basis, 'not-analysed'>, role: LineRole): Stroke {
  const edge = role === 'edge';
  switch (basis) {
    case 'confirmed':
      return { width: edge ? PATTERN.stroke : 1, linecap: 'butt' };
    case 'conditional':
      return {
        width: edge ? PATTERN.stroke : 1,
        dasharray: edge ? PATTERN.edgeConditional : PATTERN.underlineConditional,
        linecap: 'butt',
      };
    case 'heuristic':
      return edge
        ? { width: PATTERN.heuristicStroke, dasharray: PATTERN.edgeHeuristic, linecap: 'round' }
        : {
            width: 1,
            dasharray: PATTERN.underlineHeuristic,
            dashoffset: PATTERN.underlineHeuristicOffset,
            linecap: 'butt',
          };
  }
}
