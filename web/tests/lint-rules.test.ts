// The web workspace makes no network request (CLAUDE.md HC6) and keeps GSAP and React where
// ADR-0013 allows them. These rules live in eslint.config.js; this test proves they fire.
import { ESLint } from 'eslint';
import { beforeAll, describe, expect, test } from 'vitest';
import probes from './fixtures/import-probes.json';

const eslint = new ESLint();

// The first lint loads the config and its parsers, which took over 5 s under the full parallel
// run (DEBUG_LOG, C11.1a and C12.7): it is paid here, once, with its own timeout, so no probe
// carries it.
beforeAll(async () => {
  await eslint.lintText('export {};', { filePath: 'src/ui/warm.ts' });
}, 60_000);

async function rulesHit(code: string, filePath: string): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? []).map((m) => m.ruleId ?? m.message);
}

describe('network calls are refused everywhere in web/', () => {
  const calls: [string, string][] = [
    ['fetch', "void fetch('https://example.invalid');"],
    ['window.fetch', "void window.fetch('/x');"],
    ['globalThis.fetch', "void globalThis.fetch('/x');"],
    ['XMLHttpRequest', 'new XMLHttpRequest();'],
    ['WebSocket', "new WebSocket('wss://example.invalid');"],
    ['EventSource', "new EventSource('/events');"],
    ['navigator.sendBeacon', "navigator.sendBeacon('/b', '');"],
  ];
  for (const file of ['src/ui/probe.ts', 'site/src/probe.ts', 'scripts/probe.mjs']) {
    test.each(calls)(`%s in ${file}`, async (_name, code) => {
      const hits = await rulesHit(code, file);
      expect(hits.some((r) => /no-restricted-(globals|properties)/.test(r))).toBe(true);
    });
  }

  test('a .svelte component is checked too', async () => {
    const code = '<script lang="ts">\n  void fetch(\'/x\');\n</script>\n';
    expect(await rulesHit(code, 'src/ui/Probe.svelte')).toContain('no-restricted-globals');
  });
});

describe('GSAP and React stay where ADR-0013 puts them', () => {
  test('GSAP is refused in shared code', async () => {
    const code = probes.gsap;
    expect(await rulesHit(code, 'src/motion/probe.ts')).toContain('no-restricted-imports');
  });

  test('GSAP is allowed on the site', async () => {
    const code = probes.gsap;
    expect(await rulesHit(code, 'site/src/probe.ts')).not.toContain('no-restricted-imports');
  });

  test('React is refused outside the site demos island', async () => {
    const code = probes.react;
    expect(await rulesHit(code, 'site/src/probe.ts')).toContain('no-restricted-imports');
    expect(await rulesHit(code, 'site/src/demos/probe.ts')).not.toContain('no-restricted-imports');
  });

  test('a clean file passes', async () => {
    expect(await rulesHit('export const answer = 42;\n', 'src/ui/probe.ts')).toEqual([]);
  });
});
