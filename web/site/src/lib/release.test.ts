// @vitest-environment node
// The release switch (C11.4; off since v0.1.0, C13.7): one flag, the notice's words, and install
// snippets that show the placeholder before a release and the real pins after it.
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import { installSnippet, PIN_PLACEHOLDER, PRE_RELEASE, PRE_RELEASE_NOTICE } from './release';

const EXAMPLES = fileURLToPath(new URL('../../../../examples', import.meta.url));
const workflows = readdirSync(EXAMPLES, { recursive: true, encoding: 'utf8' })
  .filter((f) => f.endsWith('.yml'))
  .map((f) => readFileSync(join(EXAMPLES, f), 'utf8'));

describe('the release switch', () => {
  test('is off since v0.1.0; the notice keeps its words for a next pre-release', () => {
    expect(PRE_RELEASE).toBe(false);
    expect(PRE_RELEASE_NOTICE).toBe(
      'PRScope is not released yet; the install steps work from v0.1.0.',
    );
  });

  test('replaces every PRScope action pin in the examples with the placeholder', () => {
    expect(workflows.length).toBeGreaterThan(0);
    for (const text of workflows) {
      const shown = installSnippet(text, true);
      expect(shown).not.toMatch(/asparagusD\/PRScope\/actions\/[a-z-]+@[0-9a-f]{40}/);
      const pins = text.match(/asparagusD\/PRScope\/actions\/[a-z-]+@/g) ?? [];
      expect(shown.split(`@${PIN_PLACEHOLDER} # v0.1.0`).length - 1).toBe(pins.length);
    }
  });

  test('leaves other pins, and everything once released, as they are', () => {
    const text = [
      'uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1',
      'uses: asparagusD/PRScope/actions/analyze@e72edc2e1b9c755f359ba46c25d188d4767f1e7a # C8',
    ].join('\n');
    expect(installSnippet(text, true).split('\n')[0]).toBe(text.split('\n')[0]);
    expect(installSnippet(text, false)).toBe(text);
  });
});
