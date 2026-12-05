// The explorer's data contract (ADR-0011): every real sample passes the runtime check, and a
// missing, damaged or newer payload gives its typed problem instead of data.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { DATA_ID, MAX_DETAIL, checkReport, parseReport, readEmbeddedReport } from './read';
import { SCHEMA_VERSION } from './report.gen';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../../samples');
const NAMES = readdirSync(SAMPLES)
  .filter((name) => name.endsWith('.json'))
  .sort();
const sample = (name: string): string => readFileSync(join(SAMPLES, name), 'utf8');
const worked = (): Record<string, unknown> => JSON.parse(sample('worked-example.json'));

function damage(edit: (report: Record<string, unknown>) => void): string {
  const report = worked();
  edit(report);
  return JSON.stringify(report);
}

function problemOf(text: string) {
  const result = parseReport(text);
  if (result.ok) throw new Error('expected a problem');
  return result.problem;
}

describe('the runtime check', () => {
  it('has samples to check, made by tools/samples.py', () => {
    expect(NAMES.length).toBeGreaterThanOrEqual(11);
    expect(NAMES).toContain('large-synthetic-2000.json');
  });

  it.each(NAMES)('accepts the real sample %s', (name) => {
    const result = parseReport(sample(name));
    expect(result.ok ? 'ok' : result.problem).toBe('ok');
  });

  it.each([
    ['not JSON', '{"schema_version": '],
    ['an array', '[]'],
    ['a required field missing', damage((r) => delete r['stats'])],
    ['an unknown field', damage((r) => (r['extra'] = 1))],
    ['a wrong type', damage((r) => (r['status'] = 1))],
    ['a value outside its enum', damage((r) => (r['status'] = 'done'))],
    [
      'a float for an integer',
      damage((r) => ((r['stats'] as Record<string, unknown>)['direct'] = 1.5)),
    ],
    ['a negative count', damage((r) => ((r['stats'] as Record<string, unknown>)['direct'] = -1))],
    [
      'a boolean for an integer',
      damage((r) => ((r['stats'] as Record<string, unknown>)['direct'] = true)),
    ],
    ['a path over 1,024 code points', damage((r) => (r['no_related_test'] = ['😀'.repeat(1025)]))],
    ['a path with a parent segment', damage((r) => (r['no_related_test'] = ['src/../x.py']))],
    ['a path with a control character', damage((r) => (r['no_related_test'] = ['a\nb.py']))],
    ['a duplicate in a unique list', damage((r) => (r['no_related_test'] = ['a.py', 'a.py']))],
    ['an edge to a missing node', damage((r) => edgeTo(r, 99))],
    ['an edge of the wrong length', damage((r) => edgeTo(r, 0, true))],
  ])('calls a report with %s damaged', (_, text) => {
    expect(problemOf(text).kind).toBe('damaged');
  });

  it('counts caps in code points, so 1,024 astral characters fit', () => {
    const text = damage((r) => (r['no_related_test'] = ['😀'.repeat(1024)]));
    expect(parseReport(text).ok).toBe(true);
  });

  it('says where the damage is, as plain text capped at MAX_DETAIL code points', () => {
    const problem = problemOf(damage((r) => (r[`<b>${'x'.repeat(200)}`] = 1)));
    if (problem.kind !== 'damaged') throw new Error(problem.kind);
    expect(problem.detail.startsWith('/<b>x')).toBe(true);
    expect([...problem.detail].length).toBeLessThanOrEqual(MAX_DETAIL);
  });

  it.each(['1.2', '2.0', '10.0'])('calls schema %s newer and reads none of it', (version) => {
    const text = damage((r) => {
      r['schema_version'] = version;
      r['new_field'] = true;
    });
    expect(problemOf(text)).toEqual({
      kind: 'newer-version',
      found: version,
      supported: SCHEMA_VERSION,
    });
  });

  it.each(['1.0', '0.9', 'one', '1.1.1'])('calls schema %s damaged, not newer', (version) => {
    expect(problemOf(damage((r) => (r['schema_version'] = version))).kind).toBe('damaged');
  });

  it('accepts only an object it has checked', () => {
    expect(checkReport(worked()).ok).toBe(true);
    expect(checkReport(null).ok).toBe(false);
  });
});

describe('readEmbeddedReport', () => {
  function page(content: string | null, type = 'application/json'): Document {
    const doc = document.implementation.createHTMLDocument('explorer');
    if (content !== null) {
      const block = doc.createElement('script');
      block.id = DATA_ID;
      block.type = type;
      block.textContent = content;
      doc.body.append(block);
    }
    return doc;
  }

  it('reads the data block as text and checks it', () => {
    const result = readEmbeddedReport(page(sample('chain.json')));
    expect(result.ok && result.report.stats.direct).toBe(3);
  });

  it.each([
    ['no data block', page(null)],
    ['an empty data block (the unfilled template)', page('  \n')],
    ['a block that is not JSON-typed', page(sample('chain.json'), 'text/javascript')],
  ])('calls %s missing', (_, doc) => {
    const result = readEmbeddedReport(doc);
    expect(result.ok ? 'ok' : result.problem.kind).toBe('missing');
  });

  it('reads \\u-escaped markup as data, never as markup', () => {
    const text = sample('hostile-paths.json').replaceAll('<', '\\u003c').replaceAll('>', '\\u003e');
    const result = readEmbeddedReport(page(text));
    expect(result.ok).toBe(true);
  });
});

function edgeTo(report: Record<string, unknown>, index: number, short = false): void {
  const graph = report['graph'] as { edges: unknown[][] };
  const edge = [...(graph.edges[0] ?? [])];
  edge[1] = index;
  graph.edges[0] = short ? edge.slice(0, 6) : edge;
}
