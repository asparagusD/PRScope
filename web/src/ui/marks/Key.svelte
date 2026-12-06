<script lang="ts">
  import { BASES, BASIS_KEY_PHRASE } from './basis';
  import HopNumeral from './HopNumeral.svelte';
  import LineStyle from './LineStyle.svelte';
  import NodeMark from './NodeMark.svelte';

  interface Props {
    /** The heading level the surrounding page needs (C01 draws an h2). */
    level?: 2 | 3 | 4;
    /** False inside a surface that already says "Key" (the popover): the heading is hidden
     *  but still names the list. */
    titled?: boolean;
  }

  let { level = 2, titled = true }: Props = $props();
  const id = $props.id();
</script>

<!-- Built from the same mark components it explains, so it cannot drift from them (C9.3). -->
<section class="key" aria-labelledby={id}>
  <svelte:element this={`h${level}`} {id} class={['title', { hidden: !titled }]}>
    Key
  </svelte:element>
  <ul>
    {#each BASES as basis (basis)}
      <li data-basis={basis}>
        <span class="swatch"><LineStyle {basis} width={22} /></span>
        <span>{BASIS_KEY_PHRASE[basis]}</span>
      </li>
    {/each}
    <li data-pull-request>
      <span class="swatch"><NodeMark kind="source" basis="confirmed" changed box={16} /></span>
      <span>Changed in this pull request</span>
    </li>
    <li data-node="source">
      <span class="swatch"><NodeMark kind="source" basis="confirmed" box={16} /></span>
      <span>Source module</span>
    </li>
    <li data-node="test">
      <span class="swatch"><NodeMark kind="test" basis="confirmed" box={16} /></span>
      <span class="test">Test module, set slanted</span>
    </li>
    <li data-ring>
      <span class="swatch"><HopNumeral hops={2} /></span>
      <span>Ring: hops from the change</span>
    </li>
  </ul>
</section>

<style>
  .key {
    position: relative;
    min-inline-size: 0;
  }

  .title {
    display: flex;
    margin: 0 0 var(--control-gap);
    padding-block-start: var(--control-gap);
    border-block-start: var(--border-ink) solid var(--border-strong-color);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  /* Named, not shown: the popover's own title already says "Key" (VisuallyHidden's clip). */
  .title.hidden {
    position: absolute;
    inset-block-start: 0;
    inset-inline-start: 0;
    width: 1px;
    height: 1px;
    margin: -1px;
    padding: 0;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }

  ul {
    display: grid;
    /* Two columns from about 300 px, as the side column (E01) and the popover (E08a) draw. */
    grid-template-columns: repeat(
      auto-fit,
      minmax(min(100%, calc(var(--space-96) + var(--space-48))), 1fr)
    );
    gap: var(--space-8) var(--space-12);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: flex;
    align-items: center;
    gap: var(--space-8);
    min-inline-size: 0;
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  .swatch {
    display: inline-flex;
    justify-content: center;
    flex: none;
    inline-size: var(--key-swatch-width);
  }

  .swatch :global(.hop) {
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  /* The slant is Plex Mono italic, as every test path; the sans has no italic (CRITIQUE-2 #21). */
  .test {
    font-family: var(--font-data);
    font-style: italic;
  }
</style>
