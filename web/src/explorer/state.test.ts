// The shareable fragment: it round-trips every state, writes nothing for the defaults and
// turns any hostile or stale value into a default instead of trusting it.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { BASES, type Basis } from '$web/ui/marks/basis';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import { allRows, LIST_TABS } from './list';
import { DEFAULT_STATE, parseFragment, toFragment, type ExplorerState } from './state';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const result = parseReport(readFileSync(join(SAMPLES, 'prscope-c8.json'), 'utf8'));
if (!result.ok) throw new Error(result.problem.kind);
const view = buildView(result.report);
const ids = [
  ...new Set(LIST_TABS.flatMap((tab) => allRows(view)[tab].flatMap((row) => row.target ?? []))),
].sort();

const state = fc.record({
  view: fc.constantFrom('plot' as const, 'list' as const, 'key' as const),
  tab: fc.constantFrom(...LIST_TABS),
  sort: fc.option(
    fc.record({
      key: fc.constantFrom(
        ...(['path', 'hops', 'basis', 'via', 'origin', 'change', 'severity'] as const),
      ),
      dir: fc.constantFrom('asc' as const, 'desc' as const),
    }),
  ),
  hidden: fc.subarray([...BASES]).map((list) => new Set<Basis>(list)),
  tests: fc.boolean(),
  query: fc.string({ maxLength: 40 }),
  selected: fc.option(fc.constantFrom(...ids)),
});

/** A sort equal to the tab's default is not written, so it reads back as null. */
const same = (a: ExplorerState, b: ExplorerState) =>
  toFragment(a) === toFragment(b) &&
  toFragment(parseFragment(toFragment(a), view)) === toFragment(a);

describe('the fragment', () => {
  it('round-trips every state', () => {
    fc.assert(
      fc.property(state, (s) => {
        const back = parseFragment(toFragment(s), view);
        expect(same(back, s)).toBe(true);
        expect(back.view).toBe(s.view);
        expect(back.tab).toBe(s.tab);
        expect([...back.hidden].sort()).toEqual([...s.hidden].sort());
        expect(back.tests).toBe(s.tests);
        expect(back.query).toBe(s.query);
        expect(back.selected).toBe(s.selected);
      }),
    );
  });

  it('is empty for the default state and reads "" as the default', () => {
    expect(toFragment(DEFAULT_STATE)).toBe('');
    expect(parseFragment('', view)).toEqual(DEFAULT_STATE);
  });

  it('writes fields in one order, so equal states give equal links', () => {
    expect(
      toFragment({
        ...DEFAULT_STATE,
        view: 'list',
        tab: 'tests',
        hidden: new Set<Basis>(['heuristic', 'confirmed']),
        tests: true,
        query: 'a b/&#',
      }),
    ).toBe('#view=list&tab=tests&hide=confirmed%2Cheuristic&tests=1&q=a+b%2F%26%23');
  });

  it('starts with tests off, the calm view E01 draws; "tests=1" turns them on', () => {
    expect(DEFAULT_STATE.tests).toBe(false);
    expect(parseFragment('#tests=1', view).tests).toBe(true);
    expect(parseFragment('#tests=0', view).tests).toBe(false);
    expect(parseFragment('#tests=yes', view).tests).toBe(false);
  });

  it('turns unknown, hostile or stale values into defaults', () => {
    const parsed = parseFragment(
      '#view=<svg>&tab=__proto__&sort=hops-sideways&hide=confirmed,evil&sel=m:not/in/report.py&q=' +
        'x'.repeat(5000),
      view,
    );
    expect(parsed.view).toBe('plot');
    expect(parsed.tab).toBe(DEFAULT_STATE.tab);
    expect(parsed.sort).toBeNull();
    expect([...parsed.hidden]).toEqual(['confirmed']);
    expect(parsed.selected).toBeNull();
    expect(parsed.query).toHaveLength(1024);
  });
});

describe('a link to an opened sector (E09)', () => {
  const big = (() => {
    const r = parseReport(readFileSync(join(SAMPLES, 'large-synthetic-2000.json'), 'utf8'));
    if (!r.ok) throw new Error('large-synthetic-2000');
    return buildView(r.report);
  })();
  const sel = (id: string) => parseFragment(`#sel=${encodeURIComponent(id)}`, big).selected;

  it("keeps a group the report holds: a source sector's modules at that hop", () => {
    expect(sel('a:4:source:pkg7')).toBe('a:4:source:pkg7');
    expect(sel('a:1:source:pkg7')).toBe('a:1:source:pkg7');
  });

  it('drops a sector, hop or form the report does not hold', () => {
    for (const id of [
      'a:4:source:nope',
      'a:9:source:pkg7',
      'a:0:source:pkg7',
      'a:4:test:pkg7',
      'a:x:source:pkg7',
      'a:4:source:',
      'a:04:source:pkg7',
    ])
      expect(sel(id), id).toBeNull();
  });

  it('round-trips through the fragment', () => {
    const state = parseFragment('#sel=a%3A4%3Asource%3Apkg7', big);
    expect(state.selected).toBe('a:4:source:pkg7');
    expect(parseFragment(toFragment(state), big)).toEqual(state);
  });
});
