// The user's reduced-motion preference as a reactive value: reading `reducedMotion.current` in a
// template or effect re-runs it when the setting changes. CSS reads the same preference through
// @media (base.css). The query is made on first read rather than on import, so nothing touches
// matchMedia while the module loads (server rendering, tests that stand in for the browser).
import { MediaQuery } from 'svelte/reactivity';

let query: MediaQuery | undefined;

export const reducedMotion = {
  get current(): boolean {
    query ??= new MediaQuery('(prefers-reduced-motion: reduce)', false);
    return query.current;
  },
};

/** Read once, outside a template or effect (the sequencer reads it at each play). */
export const isReduced = (): boolean => reducedMotion.current;
