// The course line's words always read (CRITIQUE-2 #1): its leg labels never overprint each other
// or a hop badge, and a module label they would overprint gives way while the course is drawn.
import { describe, expect, it } from 'vitest';
import { courseOf, yielding } from './course';
import type { Leg } from './layout';

const leg = (to: string, start: [number, number], end: [number, number], line = 16): Leg => ({
  from: 'a.py',
  to,
  basis: 'confirmed',
  line,
  hop: 1,
  elided: false,
  start: { x: start[0], y: start[1] },
  end: { x: end[0], y: end[1] },
});

const box = (left: number, top: number, width: number) => ({
  left,
  top,
  right: left + width,
  bottom: top + 16,
});

describe('courseOf', () => {
  it('keeps a label inside the sheet: one that would leave it takes the other side (G7)', () => {
    // A badge near the right edge of a 358 sheet: the right side would end past x 347.
    const near = [leg('pkg/changes.py', [250, 100], [320, 100])];
    expect(courseOf(near)[0]?.label?.anchor).toBe('start');
    expect(courseOf(near, [], 358)[0]?.label).toEqual({
      x: 316,
      y: 88,
      text: 'changes.py:16',
      anchor: 'end',
    });
  });

  // Vertical legs, so a label beside the badge is clear of its own leg. The badge sits at the
  // importer's end, up and to the right by 12 (E02): (162, 138) for a leg ending at (150, 150).
  it('puts a leg label beside its badge, on the right when nothing is there', () => {
    const [only] = courseOf([leg('pkg/changes.py', [150, 50], [150, 150])]);
    expect(only?.badge).toEqual({ x: 162, y: 138 });
    expect(only?.label).toEqual({ x: 178, y: 138, text: 'changes.py:16', anchor: 'start' });
  });

  it('moves a label that would overprint another to the left of its badge', () => {
    // Two badges 6 px apart vertically: the second label would land on the first.
    const legs = courseOf([
      leg('pkg/changes.py', [250, 50], [250, 150]),
      leg('pkg/report_schema.py', [250, 56], [250, 156], 23),
    ]);
    expect(legs[0]?.label?.anchor).toBe('start');
    expect(legs[1]?.label?.anchor).toBe('end');
    expect(legs[1]?.label?.x).toBe(262 - 16);
  });

  it('then tries above and below on the right, and drops a label with no room, never overprints', () => {
    const legs = courseOf(
      ['one', 'two', 'three', 'four', 'five'].map((n) => leg(`pkg/${n}.py`, [150, 50], [150, 150])),
    );
    expect(legs.map((l) => (l.label ? [l.label.anchor, l.label.y] : null))).toEqual([
      ['start', 138],
      ['end', 138],
      ['start', 120],
      ['start', 156],
      null,
    ]);
  });

  it('never lays a label on its own leg (G7)', () => {
    // A leg rising to the right runs under the right-hand label's place: the label goes left.
    const [only] = courseOf([leg('pkg/changes.py', [400, 80], [200, 100])]);
    expect(only?.label).toEqual({ x: 196, y: 88, text: 'changes.py:16', anchor: 'end' });
  });

  it("keeps a label off the change's caption (G7)", () => {
    const caption = { left: 170, top: 130, right: 270, bottom: 146 };
    const [only] = courseOf([leg('pkg/changes.py', [150, 50], [150, 150])], [caption]);
    expect(only?.label?.anchor).toBe('end');
  });
});

describe('yielding', () => {
  const legs = courseOf([leg('pkg/changes.py', [100, 100], [300, 100])]);

  it('hides a module label under a leg label, a badge or a leg, and keeps the rest', () => {
    const marks = [
      { path: 'under-label.py', label: { box: box(340, 82, 60) } },
      { path: 'under-badge.py', label: { box: box(290, 72, 20) } },
      { path: 'across-leg.py', label: { box: box(110, 92, 40) } },
      { path: 'clear.py', label: { box: box(110, 140, 60) } },
      { path: 'unlabelled.py', label: null },
    ];
    expect([...yielding(marks, legs)].sort()).toEqual([
      'across-leg.py',
      'under-badge.py',
      'under-label.py',
    ]);
  });

  it("never hides a changed file's name, the change's own words (G7)", () => {
    const marks = [{ path: 'auth.py', changed: true, label: { box: box(220, 96, 60) } }];
    expect([...yielding(marks, legs)]).toEqual([]);
  });

  it('hides nothing when no course is drawn', () => {
    expect(yielding([{ path: 'x.py', label: { box: box(0, 0, 10) } }], []).size).toBe(0);
  });
});
