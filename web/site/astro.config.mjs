// The PRScope site: static output only, Svelte islands from web/src (ADR-0013).
// Telemetry: scripts/astro.mjs and the CI web job set ASTRO_TELEMETRY_DISABLED=1.
// GitHub Pages serves a project site at https://<owner>.github.io/<repository>/, so `base` is
// the repository's path and every link and asset goes through src/lib/paths.ts (astro-docs,
// "Deploy your Astro Site to GitHub Pages": site is the owner's URL, base the repository).
import { fileURLToPath } from 'node:url';
import svelte from '@astrojs/svelte';
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://asparagusd.github.io',
  base: '/PRScope',
  trailingSlash: 'always',
  output: 'static',
  outDir: fileURLToPath(new URL('../dist/site', import.meta.url)),
  integrations: [svelte()],
  // Docs code blocks get Prism's classes at build time, styled from tokens (styles/prose.css);
  // no inline styles and no script.
  markdown: { syntaxHighlight: 'prism' },
  devToolbar: { enabled: false },
  server: { host: '127.0.0.1' },
  vite: {
    // The same alias as web/vite.config.ts; Astro does not read that file.
    resolve: { alias: { $web: fileURLToPath(new URL('../src', import.meta.url)) } },
  },
});
