// The PRScope site: static output only, Svelte islands from web/src (ADR-0013). C11 builds the pages.
// Telemetry: scripts/astro.mjs and the CI web job set ASTRO_TELEMETRY_DISABLED=1.
import { fileURLToPath } from 'node:url';
import svelte from '@astrojs/svelte';
import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'static',
  outDir: fileURLToPath(new URL('../dist/site', import.meta.url)),
  integrations: [svelte()],
  devToolbar: { enabled: false },
  server: { host: '127.0.0.1' },
  vite: {
    // The same alias as web/vite.config.ts; Astro does not read that file.
    resolve: { alias: { $web: fileURLToPath(new URL('../src', import.meta.url)) } },
  },
});
