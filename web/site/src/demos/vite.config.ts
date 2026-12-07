// Builds the demos' film pages (dev only, ADR-0050). React is compiled by Vite's own JSX
// transform (Oxc, automatic runtime); nothing here is part of the site or the explorer.
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const here = fileURLToPath(new URL('.', import.meta.url));

export default defineConfig({
  root: `${here}review`,
  base: './',
  logLevel: 'warn',
  oxc: { jsx: { runtime: 'automatic', importSource: 'react' } },
  build: {
    outDir: fileURLToPath(new URL('../../../dist/demos/review', import.meta.url)),
    emptyOutDir: true,
    target: 'es2022',
  },
});
