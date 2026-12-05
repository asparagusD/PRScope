// The plot's keyboard model as a table: from a focused stop, a key press, the stop focused next.
// Left and Right move along a ring by bearing; Up and Down move a ring out or in to the nearest
// bearing; Home goes to the change. A ring's label is the first stop on its ring.
import { describe, expect, it } from 'vitest';
import { move, stopsOf, type Stop } from './keyboard';

/** A hand-built plot: ring 0 has two changed files, ring 1 three modules, ring 2 one
 *  aggregate and one module, ring 3 nothing, ring 4 one module. Bearings in turn units. */
const STOPS: readonly Stop[] = stopsOf({
  rings: [
    { ring: 1, label: '1' },
    { ring: 2, label: '2' },
    { ring: 3, label: '3' },
    { ring: 4, label: '4' },
  ],
  marks: [
    { path: 'c/a.py', ring: 0, bearing: 960 },
    { path: 'c/b.py', ring: 0, bearing: 4800 },
    { path: 'p/one.py', ring: 1, bearing: 500 },
    { path: 'p/two.py', ring: 1, bearing: 2880 },
    { path: 'p/six.py', ring: 1, bearing: 5000 },
    { path: 'q/far.py', ring: 2, bearing: 3000 },
    { path: 'q/out.py', ring: 4, bearing: 1500 },
  ],
  aggregates: [{ ring: 2, sector: 'source:q', bearing: 900 }],
});

describe('stopsOf', () => {
  it('lists stops ring by ring, each ring label first, then by bearing', () => {
    expect(STOPS.map((s) => s.id)).toEqual([
      'm:c/a.py',
      'm:c/b.py',
      'r:1',
      'm:p/one.py',
      'm:p/two.py',
      'm:p/six.py',
      'r:2',
      'a:2:source:q',
      'm:q/far.py',
      'r:3',
      'r:4',
      'm:q/out.py',
    ]);
  });
});

describe('move', () => {
  it.each([
    // from, key, to
    [null, 'ArrowRight', 'm:c/a.py'],
    [null, 'Home', 'm:c/a.py'],
    ['m:c/a.py', 'ArrowRight', 'm:c/b.py'],
    ['m:c/b.py', 'ArrowRight', 'm:c/a.py'], // wraps round the ring
    ['m:c/a.py', 'ArrowLeft', 'm:c/b.py'],
    ['r:1', 'ArrowRight', 'm:p/one.py'], // the label sits at north, before the first mark
    ['m:p/one.py', 'ArrowLeft', 'r:1'],
    ['m:p/six.py', 'ArrowRight', 'r:1'],
    ['m:c/a.py', 'ArrowUp', 'm:p/one.py'], // 960 is nearest 500 on ring 1
    ['m:c/b.py', 'ArrowUp', 'm:p/six.py'], // 4800 is nearest 5000
    ['m:p/two.py', 'ArrowUp', 'm:q/far.py'], // 2880 is nearest 3000
    ['m:p/one.py', 'ArrowUp', 'a:2:source:q'], // an aggregate is a stop like a mark
    ['m:q/far.py', 'ArrowUp', 'r:3'], // ring 3 holds only its label: it can still be read
    ['r:3', 'ArrowUp', 'r:4'], // labels sit at north, nearer than 1500 to 0
    ['m:q/out.py', 'ArrowUp', 'm:q/out.py'], // nothing further out: stays
    ['m:q/far.py', 'ArrowDown', 'm:p/two.py'],
    ['m:p/one.py', 'ArrowDown', 'm:c/a.py'],
    ['m:c/a.py', 'ArrowDown', 'm:c/a.py'], // the centre is innermost: stays
    ['r:2', 'ArrowDown', 'r:1'], // from a label, bearing 0
    ['m:q/out.py', 'Home', 'm:c/a.py'],
    ['m:p/two.py', 'Tab', null], // not ours: the plot is one tab stop
    ['m:p/two.py', 'Enter', null], // selection, not movement
  ])('from %s, %s focuses %s', (from, key, to) => {
    expect(move(STOPS, from, key)).toBe(to);
  });

  it('starts at the first stop when there is no change to go home to', () => {
    const stops = stopsOf({
      rings: [{ ring: 1, label: '1' }],
      marks: [{ path: 'a.py', ring: 1, bearing: 10 }],
      aggregates: [],
    });
    expect(move(stops, null, 'Home')).toBe('r:1');
  });

  it('has nowhere to go on an empty plot', () => {
    expect(move([], null, 'ArrowRight')).toBeNull();
  });
});
