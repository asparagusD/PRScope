// Explorer entry. C10 builds the explorer; this stub proves the one-file build (ADR-0013).
import { mount } from 'svelte';
import '$web/styles/base.css';
import App from './App.svelte';

const target = document.getElementById('app');
if (!target) throw new Error('explorer: #app is missing from explorer.html');
mount(App, { target });
