// @vitest-environment node
// design-review 5: every interactive component styles default, hover, active, focus-visible,
// disabled and loading. jsdom cannot hover or press, so the styles are read from the source;
// playwright exercises them in the lab (C9.3 commits record what it showed).
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8');
const style = (source: string) => /<style>([\s\S]*)<\/style>/.exec(source)?.[1] ?? '';

const INTERACTIVE = [
  'Button.svelte',
  'SegmentedControl.svelte',
  'Tabs.svelte',
  'SearchField.svelte',
  'Checkbox.svelte',
  'Switch.svelte',
  'FilterChip.svelte',
];

/** Rows: hover, press and selection are fills; focus is the inset ring; no disabled state
 *  exists for them (C03: "a filtered-out package is hidden, never greyed"). */
const ROWS = ['TableRow.svelte', 'TreeRow.svelte'];

describe.each(ROWS)('%s styles its row states', (file) => {
  const css = style(read(`./${file}`));
  test('hover (fine pointers), press, selected and an inset focus ring', () => {
    expect(css).toMatch(/@media \(hover: hover\) and \(pointer: fine\)\s*\{[\s\S]*:hover/);
    expect(css).toMatch(/:active[^{]*\{[^}]*var\(--row-press-fill\)/);
    expect(css).toMatch(/\.selected\s*\{[^}]*var\(--row-selected-fill\)/);
    // Selection is never told by fill alone (ADR-0042): an ink rule on the leading edge.
    expect(css).toMatch(/\.selected[^{]*\{[^}]*box-shadow: inset var\(--row-selected-rule-width\)/);
    expect(css).toMatch(
      /:focus-visible\s*\{[^}]*outline-offset: calc\(-1 \* var\(--focus-width\)\)/,
    );
  });
});

describe.each(INTERACTIVE)('%s styles every state', (file) => {
  const css = style(read(`./${file}`));

  test('hover, gated to fine pointers', () => {
    expect(css).toMatch(/@media \(hover: hover\) and \(pointer: fine\)\s*\{[\s\S]*:hover/);
  });

  test('active: pressed at scale(--press-scale); a text field is active while typed in', () => {
    const active =
      file === 'SearchField.svelte'
        ? /:focus-within\s*\{[^}]*border-color: var\(--control-hover-border\)/
        : /:active[^{]*\{[^}]*transform: scale\(var\(--press-scale\)\)/;
    expect(css).toMatch(active);
  });

  test('disabled and loading', () => {
    expect(css).toMatch(/:disabled|\.disabled/);
    expect(css).toMatch(/aria-busy='true'/);
  });

  test('a 44 px touch size', () => {
    expect(css).toMatch(/@media \(pointer: coarse\)[\s\S]*--control-height-touch/);
  });

  test('no transition on "all"', () => {
    expect(css).not.toMatch(/transition:\s*all/);
  });
});

test('focus-visible: one solid ink ring for every control (base.css)', () => {
  const base = read('../styles/base.css');
  expect(base).toMatch(
    /:focus-visible \{\s*outline: var\(--focus-width\) var\(--focus-style\) var\(--focus\);\s*outline-offset: var\(--focus-offset\);/,
  );
  expect(base).toMatch(
    /prefers-reduced-motion: reduce[\s\S]*transition-duration: var\(--duration-none\)/,
  );
});
