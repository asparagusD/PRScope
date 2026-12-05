// The sequencer contract on the site's GSAP engine, with the real tokens loaded.
import { afterEach, beforeEach, expect, test } from 'vitest';
import { runContract } from '$web/motion/contract';
import { loadMotionTokens } from '../../../tests/support/motion-tokens';
import { gsapEngine } from './gsap-engine';

let unload: () => void;
beforeEach(() => (unload = loadMotionTokens()));
afterEach(() => unload());

test('the GSAP engine keeps the sequencer contract', async () => {
  const outcomes = await runContract(gsapEngine, document.body);
  expect(outcomes.filter((o) => !o.ok)).toEqual([]);
  expect(outcomes.map((o) => o.name)).toHaveLength(10);
}, 10_000);
