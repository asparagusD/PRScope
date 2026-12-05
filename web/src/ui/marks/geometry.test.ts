// @vitest-environment node
// The SVG pattern values against the handoff (D01 "Line styles", C01) and tokens.css.
import { describe, expect, test } from 'vitest';
import { block, ROOT, tokensCss } from '../../../tests/support/tokens';
import type { NodeKind } from './basis';
import { lineStroke, NODE, outlineStroke, PATTERN } from './geometry';

describe('line-style geometry is exact to the handoff (D01 "Line styles")', () => {
  // [kind, size, conditional dasharray, dashoffset, heuristic dasharray], read from D01 and C01.
  const D01: [NodeKind, number, string, string, string][] = [
    ['source', 8, '3.77 2.51', '1.88', '0 4.19'],
    ['source', 10, '4.71 3.14', '2.36', '0 4.49'],
    ['source', 12, '5.65 3.77', '2.83', '0 4.19'],
    ['test', 8, '4.80 3.20', '2.40', '0 4.00'],
  ];

  test.each(D01)('%s node at %i px', (kind, size, dash, offset, dots) => {
    expect(outlineStroke(kind, 'conditional', size)).toMatchObject({
      dasharray: dash,
      dashoffset: offset,
    });
    expect(outlineStroke(kind, 'heuristic', size)).toMatchObject({
      dasharray: dots,
      linecap: 'round',
    });
  });

  test('outline strokes scale with the node: 1.5, 1.875 and 2.25 px', () => {
    expect([8, 10, 12].map((s) => outlineStroke('source', 'confirmed', s).width)).toEqual([
      1.5, 1.875, 2.25,
    ]);
    expect(outlineStroke('source', 'heuristic', 10).width).toBe(2.1875);
    expect(outlineStroke('source', 'not-analysed').width).toBe(1);
  });

  test('edges and underlines', () => {
    expect(lineStroke('confirmed', 'edge')).toEqual({ width: 1.5, linecap: 'butt' });
    expect(lineStroke('conditional', 'edge').dasharray).toBe('6 3');
    expect(lineStroke('heuristic', 'edge')).toMatchObject({ width: 1.75, dasharray: '0 3.5' });
    expect(lineStroke('conditional', 'underline')).toMatchObject({ width: 1, dasharray: '4 2' });
    // 1 px square dots every 3 px on whole pixels: round dots every 2.5 px rendered at 3.2:1
    // because every other one straddled a pixel (CRITIQUE-1 finding 2).
    expect(lineStroke('heuristic', 'underline')).toEqual({
      width: 1,
      dasharray: '1 2',
      dashoffset: '0.5',
      linecap: 'butt',
    });
  });

  test('the SVG values match tokens.css', () => {
    const root = block(tokensCss, ROOT);
    expect(root.get('--p-stroke-mark')).toBe(`${PATTERN.stroke}px`);
    expect(root.get('--p-stroke-heuristic')).toBe(`${PATTERN.heuristicStroke}px`);
    expect(root.get('--p-dash-conditional')).toBe(PATTERN.edgeConditional);
    expect(root.get('--p-dash-heuristic')).toBe(PATTERN.edgeHeuristic);
    expect(root.get('--p-underline-conditional')).toBe(PATTERN.underlineConditional);
    expect(root.get('--p-underline-heuristic')).toBe(PATTERN.underlineHeuristic);
    expect(root.get('--p-underline-hatch-strip')).toBe(`${PATTERN.hatchStrip}px`);
    expect(root.get('--p-hatch-node-pitch')).toBe(`${PATTERN.nodeHatchPitch}px`);
    expect(root.get('--p-hatch-node-line')).toBe(`${PATTERN.nodeHatchLine}px`);
    expect(root.get('--p-hatch-place-period')).toBe(`${PATTERN.placeHatchPeriod}px`);
    expect(root.get('--node-select-r')).toBe(`${NODE.selectRing}px`);
    expect(root.get('--node-focus-r')).toBe(`${NODE.focusRing}px`);
    expect(root.get('--node-changed-r')).toBe(`${4 + NODE.changedGrowth}px`);
  });

  test('place hatching thins to 0.75 px at 2x', () => {
    expect(tokensCss).toMatch(
      /@media \(min-resolution: 2dppx\) \{\s*:root \{\s*--place-hatch-line: var\(--p-hatch-place-line-2x\);/,
    );
  });
});
