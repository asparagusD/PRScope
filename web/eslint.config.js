// ESLint for the web workspace: TypeScript (strict), Svelte 5 and Astro, plus project rules.
// tests/lint-rules.test.ts proves the project rules fire.
import js from '@eslint/js';
import astro from 'eslint-plugin-astro';
import svelte from 'eslint-plugin-svelte';
import { defineConfig } from 'eslint/config';
import globals from 'globals';
import ts from 'typescript-eslint';
import svelteConfig from './svelte.config.js';

// HC6: the explorer and the site make no network request. The explorer's CSP (C10.8) is the
// runtime guard; this is the source guard, for every file in web/.
const NO_NETWORK = 'web/ makes no network request (CLAUDE.md HC6, ADR-0013).';
const NETWORK_GLOBALS = ['fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource'];
/** @typedef {import('eslint').Linter.RulesRecord} Rules */
/** @type {Rules} */
const networkRules = {
  'no-restricted-globals': [
    'error',
    ...NETWORK_GLOBALS.map((name) => ({ name, message: NO_NETWORK })),
  ],
  'no-restricted-properties': [
    'error',
    { object: 'navigator', property: 'sendBeacon', message: NO_NETWORK },
    ...['window', 'globalThis', 'self'].flatMap((object) =>
      NETWORK_GLOBALS.map((property) => ({ object, property, message: NO_NETWORK })),
    ),
  ],
};

const NO_GSAP = { group: ['gsap', 'gsap/*'], message: 'GSAP is for web/site only (ADR-0013).' };
const NO_REACT = {
  group: ['react', 'react/*', 'react-dom', 'react-dom/*'],
  message: 'React only inside web/site/src/demos (ADR-0013).',
};
/** @param {...{ group: string[]; message: string }} patterns @returns {Rules} */
const restrictImports = (...patterns) => ({ 'no-restricted-imports': ['error', { patterns }] });

export default defineConfig(
  // The vendored Stageshow kit and filming scripts are checked upstream (ADR-0050).
  {
    ignores: [
      'dist/',
      'node_modules/',
      'site/.astro/',
      'site/src/demos/kit/',
      'site/src/demos/scripts/',
    ],
  },
  js.configs.recommended,
  ts.configs.strict,
  svelte.configs.recommended,
  astro.configs.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    rules: { ...networkRules, ...restrictImports(NO_GSAP, NO_REACT) },
  },
  {
    files: ['**/*.svelte', '**/*.svelte.ts', '**/*.svelte.js'],
    languageOptions: {
      parserOptions: { parser: ts.parser, extraFileExtensions: ['.svelte'], svelteConfig },
    },
  },
  { files: ['site/**'], rules: restrictImports(NO_REACT) },
  { files: ['site/src/demos/**'], rules: { 'no-restricted-imports': 'off' } },
);
