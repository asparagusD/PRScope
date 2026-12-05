// The lab (dev server, C9.5) and the unit tests. The explorer build is vite.explorer.config.ts.
import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

const src = fileURLToPath(new URL('./src', import.meta.url));
// The lab shows the handoff artboards next to each sheet; the dev server may read only those.
const screens = fileURLToPath(new URL('../design/screens', import.meta.url));
const web = fileURLToPath(new URL('.', import.meta.url));

export default defineConfig({
  plugins: [svelte()],
  resolve: {
    alias: { $web: src },
    // Svelte's browser entry points under Vitest, as the Svelte testing docs require.
    ...(process.env['VITEST'] ? { conditions: ['browser'] } : {}),
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    open: '/lab/',
    fs: { allow: [web, screens] },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts', 'site/src/**/*.test.ts', 'tests/**/*.test.ts'],
    setupFiles: ['tests/setup-browser.ts', 'tests/setup.ts'],
  },
});
