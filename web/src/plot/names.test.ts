// Accessible names and the plot's text summary: every mark says what it is, how far from the
// change and how sure we are, in the words of the honest-impact skill.
import { describe, expect, it } from 'vitest';
import { aggregateName, markName, ringName, summaryOf } from './names';

describe('markName', () => {
  it.each([
    [
      {
        path: 'src/users.py',
        kind: 'source',
        changed: false,
        hops: 1,
        basis: 'confirmed',
        status: 'parsed',
      },
      'src/users.py, source module, 1 hop, confirmed',
    ],
    [
      {
        path: 'tests/test_a.py',
        kind: 'test',
        changed: false,
        hops: 3,
        basis: 'conditional',
        status: null,
      },
      'tests/test_a.py, test module, 3 hops, conditional',
    ],
    [
      {
        path: 'src/auth.py',
        kind: 'source',
        changed: true,
        hops: 0,
        basis: null,
        status: 'parsed',
      },
      'src/auth.py, source module, changed in this pull request',
    ],
    [
      {
        path: 'src/hub.py',
        kind: 'source',
        changed: true,
        hops: 0,
        basis: null,
        status: 'not-analysed',
      },
      'src/hub.py, source module, changed in this pull request, not analysed',
    ],
    [
      {
        path: 'a\u0000b.py',
        kind: 'source',
        changed: false,
        hops: 2,
        basis: 'not-analysed',
        status: 'not-analysed',
      },
      'a\\u{0000}b.py, source module, 2 hops, not analysed',
    ],
  ] as const)('names %j', (mark, name) => {
    expect(markName(mark)).toBe(name);
  });
});

describe('aggregateName', () => {
  const base = { ring: 3, count: 24, changed: 0 };
  it('gives the place, the count, each basis present and the weakest', () => {
    const name = aggregateName(
      {
        ...base,
        sector: 'source:pkg7',
        byBasis: { confirmed: 20, conditional: 4, heuristic: 0, 'not-analysed': 0 },
        weakest: 'conditional',
      },
      '3',
    );
    expect(name).toBe('pkg7, 3 hops: 24 modules, 20 confirmed, 4 conditional; weakest conditional');
  });

  it('names the merged ring and its farther members', () => {
    const name = aggregateName(
      {
        ...base,
        ring: 8,
        count: 2,
        sector: 'source:',
        byBasis: { confirmed: 2, conditional: 0, heuristic: 0, 'not-analysed': 0 },
        weakest: 'confirmed',
      },
      '8+',
    );
    expect(name).toBe('top level, 8 or more hops: 2 modules, 2 confirmed; weakest confirmed');
  });

  it('names an aggregated change at the centre', () => {
    const name = aggregateName(
      {
        ...base,
        ring: 0,
        count: 57,
        changed: 57,
        sector: '',
        byBasis: { confirmed: 0, conditional: 0, heuristic: 0, 'not-analysed': 0 },
        weakest: null,
      },
      '',
    );
    expect(name).toBe('57 changed files, at the centre');
  });

  it('says a test group is tests', () => {
    const name = aggregateName(
      {
        ...base,
        ring: 1,
        count: 9,
        sector: 'test:tests',
        byBasis: { confirmed: 9, conditional: 0, heuristic: 0, 'not-analysed': 0 },
        weakest: 'confirmed',
      },
      '1',
    );
    expect(name).toBe('tests (test files), 1 hop: 9 modules, 9 confirmed; weakest confirmed');
  });
});

describe('ringName and summaryOf', () => {
  it('names a ring with its count, zero included', () => {
    expect(ringName({ label: '3', count: 0 })).toBe('Ring 3 hops: 0 modules');
    expect(ringName({ label: '1', count: 1 })).toBe('Ring 1 hop: 1 module');
    expect(ringName({ label: '8+', count: 6 })).toBe('Ring 8 or more hops: 6 modules');
  });

  it('summarises what the plot shows, in plain words, never a verdict', () => {
    const text = summaryOf({
      changed: 12,
      rings: [
        { label: '1', count: 29 },
        { label: '2', count: 5 },
      ],
      tests: 0,
      aggregated: 0,
      unplotted: 1,
    });
    expect(text).toBe(
      'The change, 12 changed files, is at the centre. 34 potentially affected modules sit on 2 rings by hops: 29 at 1 hop, 5 at 2 hops. 1 test matched by file name only is listed, not plotted.',
    );
    expect(text).not.toMatch(/break|bug|probab|safe|risk of|likel/i);
  });

  it('counts related tests apart from modules: a test is related, never affected', () => {
    expect(
      summaryOf({
        changed: 1,
        rings: [
          { label: '1', count: 4 },
          { label: '2', count: 3 },
        ],
        tests: 3,
        aggregated: 0,
        unplotted: 0,
      }),
    ).toBe(
      'The change, 1 changed file, is at the centre. 7 files sit on 2 rings by hops: 4 at 1 hop, 3 at 2 hops: 4 potentially affected modules and 3 related tests.',
    );
  });

  it('says when modules are grouped and when nothing is affected', () => {
    expect(
      summaryOf({
        changed: 1,
        rings: [{ label: '1', count: 900 }],
        tests: 0,
        aggregated: 900,
        unplotted: 0,
      }),
    ).toBe(
      'The change, 1 changed file, is at the centre. 900 potentially affected modules sit on 1 ring by hops: 900 at 1 hop. 900 of them are drawn in groups; the list names each one.',
    );
    expect(summaryOf({ changed: 2, rings: [], tests: 0, aggregated: 0, unplotted: 0 })).toBe(
      'The change, 2 changed files, is at the centre. No module imports it.',
    );
  });
});
