<script lang="ts">
  import { visible } from './text';

  interface Props {
    /** The limitations, in report order. At least one: every report prints its limits. */
    items: string[];
    title?: string;
    level?: 2 | 3 | 4;
  }

  let { items, title = 'Limits of this analysis', level = 2 }: Props = $props();

  const id = $props.id();
  const shown = $derived.by(() => {
    if (items.length === 0) {
      throw new Error('CautionsBox: the limitations are always printed; got none');
    }
    return items.map(visible);
  });
</script>

<!-- Printed in full at every width, never collapsed behind a toggle (HC3, ADR-0036). -->
<section class="cautions" aria-labelledby={id}>
  <svelte:element this={`h${level}`} {id} class="title">{title}</svelte:element>
  <ul>
    {#each shown as item, i (i)}<li>{item}</li>{/each}
  </ul>
</section>

<style>
  .cautions {
    padding: var(--banner-pad-block) var(--space-12);
    border: var(--border-hairline) solid var(--cautions-border);
    background: var(--surface);
  }

  .title {
    margin: 0 0 var(--space-4);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  ul {
    margin: 0;
    padding-inline-start: var(--space-16);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text);
  }

  li {
    padding-block: var(--space-2);
    overflow-wrap: anywhere;
  }
</style>
