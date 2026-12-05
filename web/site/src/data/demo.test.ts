// The demo's samples (C11.3): each is a real report the explorer accepts, its line says only
// what its report says, and its embedded form reads back as the same report.
import { describe, expect, it } from 'vitest';
import { parseReport } from '$web/explorer/data/read';
import { DEMO, embedJson, reportNumbers } from './demo';

describe('the demo samples', () => {
  it('are the five the C11.3 brief names, each with its own address', () => {
    expect(DEMO.map((s) => s.sample)).toEqual([
      'pair',
      'fan-in',
      'deleted-module',
      'large-synthetic-2000',
      'prscope-pr11',
    ]);
    expect(new Set(DEMO.map((s) => s.id)).size).toBe(DEMO.length);
    for (const s of DEMO) expect(s.id).toMatch(/^[a-z0-9-]+$/);
  });

  it('show the shape of each case', () => {
    const [small, hub, deleted, large, own] = DEMO;
    expect(small?.report.stats.changed_python).toBe(1);
    expect(small?.report.affected).toHaveLength(1);
    const hubFactor = hub?.report.risk?.factors.find((f) => f.id === 'hub_position');
    expect(hubFactor?.points).toBe(hubFactor?.weight);
    expect(deleted?.report.changed.map((c) => c.kind)).toEqual(['deleted']);
    expect(deleted?.report.findings.map((f) => f.code)).toContain('import-no-longer-resolves');
    expect(large?.report.stats.modules).toBeGreaterThanOrEqual(2000);
    expect(own?.report.pull_request.repository).toBe('asparagusD/PRScope');
    expect(own?.report.pull_request.number).toBe(11);
  });

  it('say in their line only numbers their report holds', () => {
    for (const s of DEMO) {
      const allowed = reportNumbers(s.report);
      for (const m of s.look.matchAll(/(?<![\w.#])\d+(?![\w])/g))
        expect(allowed, `${s.id}: ${m[0]}`).toContain(Number(m[0]));
      expect(s.look.length).toBeLessThanOrEqual(140);
    }
  });

  it('say what each report says, claim by claim', () => {
    const [small, hub, deleted, large, own] = DEMO;
    // "One changed file and the one module that imports it."
    expect([small?.report.stats.changed_python, small?.report.stats.direct]).toEqual([1, 1]);
    // "imported by 3 modules, more than any of the other 5 source modules ... full 15 points"
    const h = hub?.report.risk?.factors.find((f) => f.id === 'hub_position');
    expect(h?.detail).toMatchObject({ fan_in: '3', others: '5', below: '5' });
    expect([h?.points, h?.weight]).toEqual([15, 15]);
    // "deleted while 2 modules still import it: each is a finding"
    const gone = deleted?.report.findings.filter((f) => f.code === 'import-no-longer-resolves');
    expect([deleted?.report.stats.direct, gone?.length]).toEqual([2, 2]);
    // "reaches 1999 of 2100 modules, up to 8 hops away"
    const l = large?.report;
    expect([(l?.stats.direct ?? 0) + (l?.stats.transitive ?? 0), l?.stats.modules]).toEqual([
      1999, 2100,
    ]);
    expect(Math.max(...(l?.affected ?? []).map((a) => a.hops))).toBe(8);
    // "15 Python files changed, 4 modules import them and 2 tests import a changed file"
    const o = own?.report;
    expect([o?.stats.changed_python, o?.stats.direct, o?.tests.length]).toEqual([15, 4, 2]);
    expect(o?.tests.every((t) => t.relation === 'imports-changed')).toBe(true);
  });

  it('give the switcher the report’s own count, level and score', () => {
    const own = DEMO.find((s) => s.id === 'prscope-pr11');
    expect(own?.meta).toBe('15 changed · Medium 31');
  });

  it('embed as JSON that cannot close its script element and reads back the same', () => {
    const esc = `${String.fromCharCode(92)}u003c`;
    expect(embedJson('{"a":"</script><!--"}')).toBe(`{"a":"${esc}/script>${esc}!--"}`);
    for (const s of DEMO) {
      expect(s.embedded).not.toMatch(/<\/?script|<!--/i);
      const read = parseReport(s.embedded);
      expect(read.ok && read.report).toEqual(s.report);
    }
  });
});
