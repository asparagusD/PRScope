// @vitest-environment node
// The explorer's loading state (handoff E10g) is static markup in explorer.html, so it paints
// while the page and its embedded report are still being parsed; main.ts clears it in the task
// that reads the report and mounts App, so it never shares a frame with the explorer.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';

const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), 'utf8');

describe('the loading state', () => {
  const page = read('../explorer.html');
  const app = page.slice(page.indexOf('<div id="app">'), page.indexOf('id="prscope-report"'));

  test('sits in #app, before the report data, with its title and no progress', () => {
    expect(app).toContain('role="status"');
    expect(app).toContain('Reading the report');
    expect(app).toContain('report.json · format 1.x');
    expect(app).not.toMatch(/<progress|%/);
  });

  test('main.ts clears it before mounting the explorer', () => {
    const main = read('../src/explorer/main.ts');
    expect(main.indexOf('target.replaceChildren()')).toBeGreaterThan(-1);
    expect(main.indexOf('target.replaceChildren()')).toBeLessThan(main.indexOf('mount(App'));
  });

  test('its format matches the report format the page reads', () => {
    const generated = read('../src/explorer/data/report.gen.ts');
    const major = /SCHEMA_VERSION = "(\d+)\./.exec(generated)?.[1];
    expect(app).toContain(`format ${major}.x`);
  });
});
