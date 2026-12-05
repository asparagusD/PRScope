// Dev-only design lab (`npm run dev`, built for shots by vite.lab.config.ts).
// ?page=<id> picks a page (lab/pages.ts). ?bare=1 renders that page's sheet alone, with
// ?theme=day|night and ?zoom=2 or 4 (the 400 % craft pass); ?data=worst swaps in break-ui's
// worst-case fixtures.
import { mount } from 'svelte';
import '$web/styles/base.css';
import Lab from './Lab.svelte';
import { PAGES, pageById } from './pages';

const target = document.getElementById('lab');
if (!target) throw new Error('lab: #lab is missing from lab/index.html');
const params = new URLSearchParams(location.search);
const theme = params.get('theme');
if (theme === 'day' || theme === 'night') document.documentElement.dataset['theme'] = theme;
// Layout zoom renders the sheet at 2x or 4x, crisply: the 2x frames and the 400 % craft pass.
const zoom = params.get('zoom');
if (zoom === '2' || zoom === '4') document.documentElement.style.setProperty('zoom', zoom);
// For the shots harness: the page ids, so its list never drifts from this one.
// The sample names too, for the harness's per-sample smoke test (C10.7).
const SAMPLE_NAMES = Object.keys(import.meta.glob('../samples/*.json'))
  .map((path) => path.replace(/^.*\/(.+)\.json$/, '$1'))
  .sort();
Object.assign(window, { __labPages: PAGES.map((p) => p.id), __labSamples: SAMPLE_NAMES });
mount(Lab, {
  target,
  props: {
    page: pageById(params.get('page')),
    bare: params.get('bare') === '1',
    worst: params.get('data') === 'worst',
  },
});
