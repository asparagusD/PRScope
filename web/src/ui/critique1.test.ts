// @vitest-environment node
// Regression checks for the fixes from docs/design/CRITIQUE-1.md (C9.6), read from component
// source where jsdom cannot render the state; the shots harness shows each one in Chrome.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import { contrast, resolve, theme } from '../../tests/support/tokens';

const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8');
const style = (file: string) => /<style>([\s\S]*)<\/style>/.exec(read(`./${file}`))?.[1] ?? '';
/** The declarations of the first rule whose selector is exactly `selector`. */
const rule = (css: string, selector: string) => {
  const at = css.indexOf(`${selector} {`);
  return at < 0 ? '' : css.slice(at, css.indexOf('}', at));
};

describe('finding 4: a hidden basis is not a disabled one', () => {
  const css = style('FilterChip.svelte');
  test('an off chip keeps the 3:1 chip border and strikes its word through', () => {
    expect(rule(css, ".chip[aria-pressed='false']")).toContain('var(--chip-border)');
    // The word, not the count: a struck 0 reads as the empty-set sign.
    expect(rule(css, ".chip[aria-pressed='false'] .word")).toContain('line-through');
  });
  test('a disabled chip keeps the disabled border and no strike', () => {
    expect(rule(css, '.chip:disabled')).toContain('var(--control-disabled-border)');
    expect(rule(css, '.chip:disabled .word')).toContain('text-decoration: none');
  });
});

describe('finding 5: slant never travels alone', () => {
  const rows = ['TableRow.svelte', 'TreeRow.svelte'];
  test.each(rows)('%s names a test row "test" in words', (file) => {
    expect(read(`./${file}`)).toMatch(/\{#if test\}[\s\S]*?class="kind"[^>]*>test</);
  });
  test("TableRow also draws the test square, in the row's own basis", () => {
    expect(read('./TableRow.svelte')).toMatch(/<NodeMark[^>]*kind="test"[^>]*basis=\{checked\}/);
  });
});

describe('finding 6: a package count is not read into its changed count', () => {
  const source = read('./TreeRow.svelte');
  test('the count names its unit for assistive tech', () => {
    // The space sits before the hidden word, so it is heard as "4 modules", never "4modules".
    expect(source).toMatch(
      /class="count">\s*\{count\}\s+<VisuallyHidden>modules<\/VisuallyHidden>/,
    );
  });
  test('a separator stands between the count and "n changed"', () => {
    expect(source).toMatch(/class="sep" aria-hidden="true">·<\/span>/);
  });
});

describe('finding 7: magenta never alone on a changed row', () => {
  test('a changed TableRow says "changed" beside its path', () => {
    expect(read('./TableRow.svelte')).toMatch(/\{#if changed\}<span class="changed-word">changed</);
  });
  test.each(['day', 'night'] as const)(
    'magenta text on the changed-row wash is 4.5:1 or more (%s)',
    (name) => {
      const props = theme(name);
      const ratio = contrast(
        resolve(props, '--pull-request'),
        resolve(props, '--pull-request-wash'),
      );
      expect(ratio).toBeGreaterThanOrEqual(4.5);
    },
  );
});

describe('finding 8: checked and on controls have a hover state', () => {
  const fine = (css: string) =>
    /@media \(hover: hover\) and \(pointer: fine\)\s*\{([\s\S]*?)\n {2}\}/.exec(css)?.[1] ?? '';
  test('a checked checkbox takes the on-hover fill under the pointer', () => {
    expect(fine(style('Checkbox.svelte'))).toMatch(
      /:hover input:checked\s*\{[^}]*var\(--control-on-hover-fill\)/,
    );
  });
  test('an on switch takes the on-hover fill under the pointer', () => {
    expect(fine(style('Switch.svelte'))).toMatch(
      /\[aria-checked='true'\]:hover[^{]*\{[^}]*var\(--control-on-hover-fill\)/,
    );
  });
});

describe('finding 9: loading never hides a value', () => {
  const source = read('./Checkbox.svelte');
  test('the check stays in the box while loading', () => {
    expect(source).toMatch(/class="mark"[^>]*>\s*\{#if checked\}<Icon name="check"/);
  });
  test('the spinner follows the label instead', () => {
    expect(source).toMatch(/class="text">[\s\S]*?<\/span>\s*\{#if loading\}<Spinner \/>\{\/if\}/);
  });
});

describe('finding 10: a disabled segmented control does not look enabled', () => {
  test('its selected segment takes the disabled fill and text', () => {
    const selected = rule(
      style('SegmentedControl.svelte'),
      ".segment[aria-pressed='true']:disabled",
    );
    expect(selected).toContain('var(--control-disabled-fill)');
    expect(selected).toContain('var(--control-disabled-text)');
  });
  test('and its frame takes the disabled border', () => {
    expect(rule(style('SegmentedControl.svelte'), '.segmented.disabled')).toContain(
      'var(--control-disabled-border)',
    );
  });
});

describe('finding 11: a long search label ends in an ellipsis', () => {
  test('the field truncates its text and placeholder with an ellipsis', () => {
    expect(rule(style('SearchField.svelte'), 'input')).toContain('text-overflow: ellipsis');
  });
  test('the lab shows the "/" hint in every state', () => {
    expect(read('../../lab/StateSheet.svelte')).toMatch(/<SearchField[\s\S]*?shortcut[\s\S]*?\/>/);
  });
});

describe('finding 12: checkbox and switch targets are 24 px or more on every pointer', () => {
  test('the hit-target token is 24 px (WCAG 2.5.8) beside the 44 px touch one', () => {
    const props = theme('day');
    expect(resolve(props, '--hit-target')).toBe('24px');
    expect(resolve(props, '--hit-target-touch')).toBe('44px');
  });
  test('a checkbox label is at least one hit target tall', () => {
    expect(rule(style('Checkbox.svelte'), '.checkbox')).toContain(
      'min-block-size: var(--hit-target)',
    );
  });
  test('the switch button reaches the hit target through its ::before', () => {
    const css = style('Switch.svelte');
    expect(rule(css, '.track::before')).toMatch(/inset-block: calc\([^;]*var\(--hit-target\)/);
    expect(css).toMatch(/@media \(pointer: coarse\)[\s\S]*\.track::before[^}]*--hit-target-touch/);
  });
});

describe('finding 14: the type specimen shows each role in its shipping weight', () => {
  test('headings, the score and display sizes are set at 600 in the token sheet', () => {
    const sheet = read('../../lab/TokenSheet.svelte');
    expect(sheet).toMatch(
      /SEMIBOLD = new Set<string>\(\['h3', 'h2', 'h1', 'score', 'display-s', 'display'\]\)/,
    );
    expect(sheet).toMatch(/style:font-weight=\{SEMIBOLD\.has\(role\)/);
  });
});

describe('finding 25: a tab focus ring has room inside the scrolling tablist', () => {
  const css = style('Tabs.svelte');
  test('each tab is padded by the ring plus its gap, so the inset ring clears the label', () => {
    expect(rule(css, '.tab')).toContain(
      'padding-inline: calc(var(--focus-width) + var(--focus-offset))',
    );
  });
  test('the list gives that padding back, so labels keep the column edge', () => {
    expect(rule(css, '.list')).toContain(
      'margin-inline: calc(-1 * (var(--focus-width) + var(--focus-offset)))',
    );
  });
});
