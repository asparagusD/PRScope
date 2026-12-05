// Shared by Vite (explorer, lab, tests), Astro (web/site) and eslint-plugin-svelte.
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/vite-plugin-svelte').SvelteConfig} */
export default {
  preprocess: vitePreprocess(),
  // Svelte 5 runes everywhere: a component written in Svelte 4 syntax fails to compile.
  compilerOptions: { runes: true },
};
