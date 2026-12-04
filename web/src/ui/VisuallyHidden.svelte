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
