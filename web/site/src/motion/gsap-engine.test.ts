// The sequencer contract on the site's GSAP engine, with the real tokens loaded.
import { afterEach, beforeEach, expect, test } from 'vitest';
import { runContract } from '$web/motion/contract';
import { measureOrder } from '../../../tests/support/measure-order';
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

test('the GSAP engine measures every stroke before it writes any dash (C12.7)', () => {
  const log = measureOrder(gsapEngine, document.body);
  expect(log.slice(0, 3)).toEqual(['read 0', 'read 1', 'read 2']);
  expect(log.filter((l) => l.startsWith('write')).slice(0, 3)).toEqual([
    'write 0',
    'write 1',
    'write 2',
  ]);
});
