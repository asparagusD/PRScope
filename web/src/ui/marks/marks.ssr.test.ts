// @vitest-environment node
// The Astro site prints the marks statically: each must render on the server, with no
// JavaScript, to the same marks the browser draws.
import { render } from 'svelte/server';
import { describe, expect, test } from 'vitest';
import { BASES } from './basis';
import BasisChip from './BasisChip.svelte';
import Hatch from './Hatch.svelte';
import HopNumeral from './HopNumeral.svelte';
import Key from './Key.svelte';
import LevelMark from './LevelMark.svelte';
import LineStyle from './LineStyle.svelte';
import NodeMark from './NodeMark.svelte';
import PathLabel from './PathLabel.svelte';

describe('marks render on the server', () => {
  test.each(BASES)('%s: line style, chip and node', (basis) => {
    expect(render(LineStyle, { props: { basis } }).body).toContain(`data-basis="${basis}"`);
    expect(render(BasisChip, { props: { basis } }).body).toContain('basis-chip');
    const node = render(NodeMark, { props: { kind: 'test', basis, selected: true } }).body;
    expect(node).toContain('select-ring');
    expect(node.includes('<pattern')).toBe(basis === 'not-analysed');
  });

  test('a changed node needs no basis and claims none', () => {
    const changed = render(NodeMark, {
      props: { kind: 'source', basis: null, changed: true },
    }).body;
    expect(changed).toContain('data-changed="true"');
    expect(changed).not.toContain('data-basis');
  });

  test('numerals, levels, hatch and the Key', () => {
    expect(render(HopNumeral, { props: { hops: 3, variant: 'badge' } }).body).toContain(' hops');
    expect(render(LevelMark, { props: { level: 'medium' } }).body).toContain('Level Medium');
    expect(render(Hatch, { props: { width: 22, height: 10 } }).body).toContain('rotate(45)');
    const key = render(Key).body;
    expect(key.match(/<li data-basis=/g)).toHaveLength(4);
    expect(key.match(/data-pull-request/g)).toHaveLength(1);
  });

  test('a path label is escaped text on the server too, and cut by max', () => {
    const body = render(PathLabel, {
      props: { path: '<b>x</b>/very/long/directory/name/report_schema.py', max: 24 },
    }).body;
    expect(body).not.toContain('<b>');
    expect(body).toContain('&lt;b>');
    expect(body).toContain('report_schema.py');
  });
});
