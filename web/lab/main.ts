// Dev-only design lab (`npm run dev`). C9.5 adds a page per token group, mark and primitive.
import { mount } from 'svelte';
import '$web/styles/base.css';
import Lab from './Lab.svelte';

const target = document.getElementById('lab');
if (!target) throw new Error('lab: #lab is missing from lab/index.html');
mount(Lab, { target });
