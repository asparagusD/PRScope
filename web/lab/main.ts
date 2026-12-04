// Dev-only design lab (`npm run dev`, built for shots by vite.lab.config.ts).
// ?page=<id> picks a page (lab/pages.ts). ?bare=1 renders that page's sheet alone, with
// ?theme=day|night and ?zoom=2; ?data=worst swaps in break-ui's worst-case fixtures.
import { mount } from 'svelte';
import '$web/styles/base.css';
import Lab from './Lab.svelte';
import { PAGES, pageById } from './pages';

const target = document.getElementById('lab');
if (!target) throw new Error('lab: #lab is missing from lab/index.html');
const params = new URLSearchParams(location.search);
const theme = params.get('theme');
if (theme === 'day' || theme === 'night') document.documentElement.dataset['theme'] = theme;
// Layout zoom renders the sheet at twice the size, crisply, for the 2x frames.
if (params.get('zoom') === '2') document.documentElement.style.setProperty('zoom', '2');
// For the shots harness: the page ids, so its list never drifts from this one.
Object.assign(window, { __labPages: PAGES.map((p) => p.id) });
mount(Lab, {
  target,
  props: {
    page: pageById(params.get('page')),
    bare: params.get('bare') === '1',
    worst: params.get('data') === 'worst',
  },
});
