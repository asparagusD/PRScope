// The explorer: one self-contained explorer.html with every script and style inlined (ADR-0013).
// C10.8 adds the CSP and the report placeholder; scripts/check-explorer.mjs checks the output.
import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

const src = fileURLToPath(new URL('./src', import.meta.url));

export default defineConfig({
  plugins: [svelte(), viteSingleFile({ removeViteModuleLoader: true })],
  resolve: { alias: { $web: src } },
  build: {
    outDir: 'dist/explorer',
    emptyOutDir: true,
    rollupOptions: { input: fileURLToPath(new URL('./explorer.html', import.meta.url)) },
  },
});
