<script lang="ts">
  // The Soundings lab (dev only, never shipped). Each page shows one sheet in Day and Night, at
  // 1x and 2x, next to the handoff artboard it must match. `bare` renders the sheet alone in
  // one theme: those are the frames on the page and what `python tools/dev.py shots` captures.
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import ControlSheet from './ControlSheet.svelte';
  import MarkSheet from './MarkSheet.svelte';
  import MotionSheet from './MotionSheet.svelte';
  import OverlaySheet from './OverlaySheet.svelte';
  import InspectSheet from './InspectSheet.svelte';
  import ListSheet from './ListSheet.svelte';
  import PageStateSheet from './PageStateSheet.svelte';
  import ScoreSheet from './ScoreSheet.svelte';
  import PlotSheet from './PlotSheet.svelte';
  import { PAGES, type LabPage } from './pages';
  import StateSheet from './StateSheet.svelte';
  import SurfaceSheet from './SurfaceSheet.svelte';
  import TokenSheet from './TokenSheet.svelte';

  interface Props {
    page: LabPage;
    bare: boolean;
    worst: boolean;
  }

  let { page, bare, worst }: Props = $props();

  const link = (params: Record<string, string>) => {
    const all = { page: page.id, ...(worst ? { data: 'worst' } : {}), ...params };
    const pairs = Object.entries(all).map(([k, v]) => `${k}=${encodeURIComponent(v)}`);
    return `?${pairs.join('&')}`;
  };
  const frames = [
    { theme: 'day', zoom: '1', title: 'Day, 1x' },
    { theme: 'night', zoom: '1', title: 'Night, 1x' },
    { theme: 'day', zoom: '2', title: 'Day, 2x' },
    { theme: 'night', zoom: '2', title: 'Night, 2x' },
  ];
</script>

{#snippet sheet()}
  {#if page.id === 'tokens'}<TokenSheet />
  {:else if page.id === 'marks'}<MarkSheet {worst} />
  {:else if page.id === 'controls'}<ControlSheet />
  {:else if page.id === 'states'}<StateSheet />
  {:else if page.id === 'surfaces'}<SurfaceSheet {worst} />
  {:else if page.id === 'overlays'}<OverlaySheet />
  {:else if page.id === 'dialog'}<OverlaySheet dialog />
  {:else if page.id === 'plot'}<PlotSheet sample="prscope-c8" />
  {:else if page.id === 'plot-large'}<PlotSheet sample="large-synthetic-2000" />
  {:else if page.id === 'inspector'}<InspectSheet />
  {:else if page.id === 'list' || page.id === 'explorer'}<ListSheet />
  {:else if page.id === 'score'}<ScoreSheet />
  {:else if page.id === 'page-states'}<PageStateSheet />
  {:else}<MotionSheet />
  {/if}
{/snippet}

{#if bare}
  <main class="bare" data-lab-page={page.id}>{@render sheet()}</main>
{:else}
  <main>
    <header>
      <h1>Soundings lab</h1>
      <nav aria-label="Lab pages">
        {#each PAGES as p (p.id)}
          <a href={link({ page: p.id })} aria-current={p.id === page.id ? 'page' : undefined}>
            {p.title}
          </a>
        {/each}
      </nav>
    </header>
    <p class="about">{page.about}</p>
    <div class="frames">
      {#each frames as f (f.title)}
        <figure>
          <figcaption>{f.title}</figcaption>
          <iframe
            title="{page.title}, {f.title}"
            src={link({ bare: '1', theme: f.theme, zoom: f.zoom })}
          ></iframe>
        </figure>
      {/each}
    </div>
    <h2>Handoff</h2>
    {#each page.references as ref (ref.caption)}
      <figure class="reference">
        <figcaption>{ref.caption}</figcaption>
        <img src={ref.src} alt="Handoff artboard: {ref.caption}" />
      </figure>
    {/each}
    <nav class="data" aria-label="Lab data">
      <a href={link({ data: 'demo' })} aria-current={worst ? undefined : 'page'}>Demo data</a>
      <a href={link({ data: 'worst' })} aria-current={worst ? 'page' : undefined}>Worst case</a>
    </nav>
    <VisuallyHidden>The lab is a development page and never ships.</VisuallyHidden>
  </main>
{/if}

<style>
  main {
    padding: var(--space-32);
  }

  .bare {
    padding: var(--space-24);
  }

  header {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-16);
  }

  h1 {
    margin: 0;
    font-size: var(--type-h1-size);
    line-height: var(--type-h1-line);
    font-weight: var(--weight-semibold);
  }

  h2 {
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
  }

  nav {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-12);
  }

  nav a {
    color: var(--text);
  }

  nav a[aria-current='page'] {
    font-weight: var(--weight-semibold);
    text-decoration: none;
  }

  .about {
    color: var(--text-secondary);
  }

  .frames {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, calc(var(--space-96) * 6)), 1fr));
    gap: var(--space-16);
  }

  figure {
    margin: 0;
  }

  figcaption {
    margin-block-end: var(--space-4);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  iframe {
    display: block;
    inline-size: 100%;
    block-size: 70vh;
    border: var(--border-hairline) solid var(--border-control);
  }

  .reference img {
    display: block;
    max-inline-size: 100%;
    block-size: auto;
    border: var(--border-hairline) solid var(--rule);
  }

  .reference {
    margin-block-end: var(--space-24);
  }

  /* break-ui's data toggle: plain lab chrome, fixed at the bottom centre. */
  .data {
    position: fixed;
    inset-block-end: var(--space-16);
    inset-inline-start: 50%;
    translate: -50% 0;
    gap: var(--space-2);
    padding: var(--space-2);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
    background: var(--surface-raised);
    box-shadow: var(--shadow);
    z-index: 10;
  }

  .data a {
    padding: var(--space-4) var(--space-12);
    text-decoration: none;
    font-size: var(--type-small-size);
  }

  .data a[aria-current='page'] {
    background: var(--control-on-fill);
    color: var(--control-on-text);
  }
</style>
