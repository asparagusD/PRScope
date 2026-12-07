// The PRScope site: static output only, Svelte islands from web/src (ADR-0013).
// Telemetry: scripts/astro.mjs and the CI web job set ASTRO_TELEMETRY_DISABLED=1.
// GitHub Pages serves a project site at https://<owner>.github.io/<repository>/, so `base` is
// the repository's path and every link and asset goes through src/lib/paths.ts (astro-docs,
// "Deploy your Astro Site to GitHub Pages": site is the owner's URL, base the repository).
import { fileURLToPath } from 'node:url';
import svelte from '@astrojs/svelte';
import { defineConfig } from 'astro/config';
import { shortCssHash } from '../src/buildtime/css-hash';

export default defineConfig({
  site: 'https://asparagusd.github.io',
  base: '/PRScope',
  trailingSlash: 'always',
  output: 'static',
  outDir: fileURLToPath(new URL('../dist/site', import.meta.url)),
  // ADR-0045's scoped-class hashes, here "s" + 3 (the build fails on a collision), and no
  // version marker: the demo pages' JS budget (ADR-0049). runes repeats svelte.config.js.
  integrations: [
    svelte({
      compilerOptions: {
        runes: true,
        discloseVersion: false,
        cssHash: shortCssHash(3),
      },
    }),
  ],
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
