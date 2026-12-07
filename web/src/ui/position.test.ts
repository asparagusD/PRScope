// @vitest-environment node
import { describe, expect, test } from 'vitest';
import { place } from './position';

const rect = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height }) as DOMRect;
const viewport = { width: 1440, height: 900 };

describe('place', () => {
  test('a tooltip sits centred above its trigger', () => {
    expect(
      place(rect(700, 400, 40, 32), { width: 100, height: 26 }, viewport, 'top', 'center', 8),
    ).toEqual({
      top: 366,
      left: 670,
      side: 'top',
    });
  });

  test('it flips below when there is no room above, and clamps to the viewport', () => {
    const spot = place(
      rect(2, 4, 40, 32),
      { width: 200, height: 26 },
      viewport,
      'top',
      'center',
      8,
    );
    expect(spot).toEqual({ top: 44, left: 8, side: 'bottom' });
  });

  test('a popover lines up with its trigger and opens upward near the bottom edge', () => {
    const spot = place(
      rect(1300, 850, 60, 32),
      { width: 300, height: 160 },
      viewport,
      'bottom',
      'start',
      8,
    );
    expect(spot.side).toBe('top');
    expect(spot.left).toBe(1440 - 8 - 300);
    expect(spot.top).toBe(850 - 8 - 160);
  });

  test("an end-aligned popover shares its trigger's right edge (E08a's Key)", () => {
    const spot = place(
      rect(1352, 64, 68, 32),
      { width: 380, height: 200 },
      viewport,
      'bottom',
      'end',
      8,
    );
    expect(spot).toEqual({ top: 104, left: 1420 - 380, side: 'bottom' });
  });
});
