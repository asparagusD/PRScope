// @vitest-environment node
// Regression checks for the fixes from docs/design/CRITIQUE-2.md (C12.8), read from component
// source where jsdom cannot render the state; the shots harness shows each one in Chrome.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8');
const style = (file: string) => /<style>([\s\S]*)<\/style>/.exec(read(`./${file}`))?.[1] ?? '';
/** The declarations of the first rule whose selector is exactly `selector`. */
const rule = (css: string, selector: string) => {
  const at = css.indexOf(`${selector} {`);
  return at < 0 ? '' : css.slice(at, css.indexOf('}', at));
};

describe('finding 12: a ghost button has no edge', () => {
  test("Night's raised highlight never floats over a ghost button's label", () => {
    expect(rule(style('Button.svelte'), '.ghost')).toContain('box-shadow: none');
  });
});
