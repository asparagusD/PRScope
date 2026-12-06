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
  // Vertical legs, so a label beside the badge is clear of its own leg.
  it('puts a leg label beside its badge, on the right when nothing is there', () => {
    const [only] = courseOf([leg('pkg/changes.py', [150, 50], [150, 150])]);
    expect(only?.label).toEqual({ x: 166, y: 100, text: 'changes.py:16', anchor: 'start' });
  });

  it('moves a label that would overprint another to the left of its badge', () => {
    // Two badges 6 px apart vertically: the second label would land on the first.
    const legs = courseOf([
      leg('pkg/changes.py', [150, 50], [150, 150]),
      leg('pkg/report_schema.py', [150, 56], [150, 156], 23),
    ]);
    expect(legs[0]?.label?.anchor).toBe('start');
    expect(legs[1]?.label?.anchor).toBe('end');
    expect(legs[1]?.label?.x).toBe(150 - 16);
  });

  it('then tries above and below on the right, and drops a label with no room, never overprints', () => {
    const legs = courseOf(
      ['one', 'two', 'three', 'four', 'five'].map((n) => leg(`pkg/${n}.py`, [150, 50], [150, 150])),
    );
    expect(legs.map((l) => (l.label ? [l.label.anchor, l.label.y] : null))).toEqual([
      ['start', 100],
      ['end', 100],
      ['start', 82],
      ['start', 118],
      null,
    ]);
  });

  it('never lays a label on its own leg (G7)', () => {
    // A level leg runs through both sides of its badge: the label goes above it.
    const [only] = courseOf([leg('pkg/changes.py', [100, 100], [300, 100])]);
    expect(only?.label).toEqual({ x: 216, y: 82, text: 'changes.py:16', anchor: 'start' });
  });

  it("keeps a label off the change's caption (G7)", () => {
    const caption = { left: 160, top: 90, right: 260, bottom: 110 };
    const [only] = courseOf([leg('pkg/changes.py', [150, 50], [150, 150])], [caption]);
    expect(only?.label?.anchor).toBe('end');
  });
});

describe('yielding', () => {
  const legs = courseOf([leg('pkg/changes.py', [100, 100], [300, 100])]);

  it('hides a module label under a leg label, a badge or a leg, and keeps the rest', () => {
    const marks = [
      { path: 'under-label.py', label: { box: box(220, 96, 60) } },
      { path: 'under-badge.py', label: { box: box(195, 104, 40) } },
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
