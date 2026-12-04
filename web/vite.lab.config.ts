// The lab as static files for `python tools/dev.py shots` (scripts/shots.mjs). Built in
// development mode, so Svelte's dev warnings still reach the console the harness watches, and
// served as files, so no dev-server socket counts as a network request.
import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';

const src = fileURLToPath(new URL('./src', import.meta.url));

export default defineConfig({
  mode: 'development',
  root: fileURLToPath(new URL('./lab', import.meta.url)),
  base: './',
  plugins: [svelte()],
  resolve: { alias: { $web: src } },
  build: {
    outDir: fileURLToPath(new URL('./dist/lab', import.meta.url)),
    emptyOutDir: true,
    minify: false,
    // Handoff images stay files: the harness allows only requests to its own server.
    assetsInlineLimit: 0,
  },
});
