// Runs before tests/setup.ts and before anything imports Svelte: svelte/motion builds its
// prefers-reduced-motion query on import, so the stand-in matchMedia must already be in place.
import { installAnimate, installMatchMedia } from './support/browser';

installMatchMedia();
installAnimate();
