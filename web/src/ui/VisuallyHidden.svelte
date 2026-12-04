<script lang="ts">
  import type { Snippet } from 'svelte';

  let { children }: { children: Snippet } = $props();
</script>

<!-- Text for assistive technology only (a level word beside its cells, an icon button's name). -->
<span class="visually-hidden">{@render children()}</span>

<style>
  /* The standard clip technique; these values are mechanics, not design tokens. */
  .visually-hidden {
    position: absolute;
    /* Pinned to its containing block's corner: at its static place inside a wide scroller it
       would widen the whole page (found by `dev.py shots` at 390 px). */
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
</style>
