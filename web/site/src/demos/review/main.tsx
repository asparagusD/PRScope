// The film page for the review demo (dev only, ADR-0050): ?theme=day|night picks the site theme,
// and ?film installs Stageshow's virtual clock before anything else runs, so film.mjs can step
// time frame by frame. Never part of the site or the explorer.
import { installVirtualClock } from '../kit/clock';

const params = new URLSearchParams(location.search);
if (params.has('film')) installVirtualClock({ fps: 60 });
const theme = params.get('theme') === 'night' ? 'night' : 'day';
document.documentElement.dataset['theme'] = theme;
const root = document.getElementById('root');
if (root) {
  const { mount } = await import('./mount');
  mount(root, theme === 'night' ? 'dark' : 'light');
}
