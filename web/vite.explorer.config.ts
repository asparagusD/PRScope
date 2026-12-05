// The explorer: one self-contained explorer.html with every script and style inlined (ADR-0013).
// C10.8 adds the CSP and the report placeholder; scripts/check-explorer.mjs checks the output.
import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

const src = fileURLToPath(new URL('./src', import.meta.url));

export default defineConfig({
  plugins: [
    svelte({
      // ADR-0045: scoped-class hashes of 6 characters ("s" + 5 base-36), not "svelte-" + 7,
      // save about 3 KB of JS and 5 KB of CSS. runes repeats svelte.config.js, as the merge of
      // inline and file compilerOptions is not documented.
      compilerOptions: { runes: true, cssHash: ({ hash, css }) => `s${hash(css).slice(0, 5)}` },
    }),
    viteSingleFile({ removeViteModuleLoader: true }),
  ],
  resolve: { alias: { $web: src } },
  build: {
    outDir: 'dist/explorer',
    emptyOutDir: true,
    rollupOptions: { input: fileURLToPath(new URL('./explorer.html', import.meta.url)) },
  },
});
