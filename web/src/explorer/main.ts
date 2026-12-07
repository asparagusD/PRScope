// Explorer entry: one file (ADR-0013). explorer.html holds the loading state until App is mounted.
import { mount } from 'svelte';
import '$web/styles/base.css';
import App from './App.svelte';

const target = document.getElementById('app');
if (!target) throw new Error('explorer: #app is missing from explorer.html');
// The loading state (E10g) is painted while the page and its report are parsed; it goes in the
// same task that reads the report and mounts the explorer, so the two never share a frame.
target.replaceChildren();
mount(App, { target });
