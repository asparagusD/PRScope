<script lang="ts">
  // How to read a plot drawn in groups (handoff E09): one paragraph of what the bars mean,
  // and the modules by hop as linear bars, ink only. Counts are text; bars only repeat them.
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import type { LargeGuide } from './states';

  interface Props {
    guide: LargeGuide;
  }

  let { guide }: Props = $props();

  const most = $derived(guide.byHop.reduce((m, h) => Math.max(m, h.count), 1));
</script>

<section class="guide" aria-labelledby="guide-title">
  <h2 id="guide-title" class="title">How to read a large report</h2>
  <p>{guide.sentence}</p>
  <h3 class="sub">Modules by hop</h3>
  <ol class="bars">
    {#each guide.byHop as h (h.hops)}
      <li>
        <span class="hop" aria-hidden="true">{h.hops}</span>
        <span class="track" aria-hidden="true">
          <span class="bar" style:inline-size="{(h.count / most) * 100}%"></span>
        </span>
        <span class="n" aria-hidden="true">{h.count.toLocaleString('en-US')}</span>
        <VisuallyHidden>
          {h.count.toLocaleString('en-US')} at {h.hops}
          {h.hops === 1 ? 'hop' : 'hops'}
        </VisuallyHidden>
      </li>
    {/each}
  </ol>
</section>

<style>
  .guide {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .title,
  .sub {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .sub {
    font-size: var(--type-small-size);
    font-weight: var(--weight-medium);
  }

  p {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  .bars {
    display: grid;
    gap: var(--space-4);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    position: relative;
    display: grid;
    grid-template-columns: var(--space-16) minmax(0, 1fr) calc(var(--space-48) + var(--space-8));
    align-items: center;
    gap: var(--space-8);
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
  }

  .track {
    display: block;
    min-inline-size: 0;
  }

  .bar {
    display: block;
    min-inline-size: var(--border-strong);
    block-size: var(--space-8);
    background: var(--mark);
  }

  @media (forced-colors: active) {
    .bar {
      forced-color-adjust: none;
      background: CanvasText;
    }
  }
</style>
