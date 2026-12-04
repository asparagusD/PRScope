// Dev-only design lab (`npm run dev`). ?theme=day|night|system picks the theme, so shots can
// render both. C9.5 adds a page per token group, mark and primitive.
import { mount } from 'svelte';
import '$web/styles/base.css';
import Lab from './Lab.svelte';

const target = document.getElementById('lab');
if (!target) throw new Error('lab: #lab is missing from lab/index.html');
const asked = new URLSearchParams(location.search).get('theme');
const initialTheme = asked === 'day' || asked === 'night' ? asked : 'system';
// ?data=worst swaps in break-ui's worst-case fixtures (lab/fixtures.ts); dev-only.
const worst = new URLSearchParams(location.search).get('data') === 'worst';
mount(Lab, { target, props: { initialTheme, worst } });
