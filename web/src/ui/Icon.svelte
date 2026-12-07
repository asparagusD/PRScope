<script lang="ts" module>
  // The 1 px icon family (handoff §8, D01): 16 px grid, strokes on the half-pixel grid, square
  // caps, mitred joins, ink only. Paths are the handoff's own (C01).
  const PATHS = {
    copy: ['M5.5 5.5h8v8h-8zM10.5 5.5v-3h-8v8h3'],
    close: ['M4.5 4.5l7 7M11.5 4.5l-7 7'],
    plot: ['M2.5 2.5h11v11h-11z', 'M6 10l3-3 2.5-1.5'],
    list: ['M5.5 4.5h8M5.5 8.5h8M5.5 12.5h8M2.5 4.5h1M2.5 8.5h1M2.5 12.5h1'],
    search: ['M10.5 10.5l3 3'],
    check: ['M3.5 8.5l3 3 6-7'],
    'chevron-down': ['M3.5 6.5l4.5 4.5 4.5-4.5'],
    'chevron-right': ['M6.5 3.5l4.5 4.5-4.5 4.5'],
    info: ['M8.5 7.5v4M8.5 5.5v.5'],
    warning: ['M8 2.5l6 11H2z', 'M8.5 6.5v3.5M8.5 11.5v.5'],
    // From E01's toolbar (handoff prototype): up and down arrows for Filters, a ruled sheet
    // for the Key. 16 px grid, 1 px strokes on the half pixel (D01).
    filter: ['M5.5 2.5v11M3 11l2.5 2.5L8 11M10.5 13.5v-11M8 5l2.5-2.5L13 5'],
    key: ['M2.5 13.5h11v-11h-11zM5.5 5.5h1M5.5 8.5h5M5.5 10.5h3'],
  } as const;

  export type IconName = keyof typeof PATHS;
</script>

<script lang="ts">
  let { name, size = 16 }: { name: IconName; size?: number } = $props();
</script>

<svg
  class="icon"
  width={size}
  height={size}
  viewBox="0 0 16 16"
  aria-hidden="true"
  focusable="false"
  data-icon={name}
>
  {#if name === 'search'}<circle cx="7" cy="7" r="4.5" />{/if}
  {#if name === 'info'}<circle cx="8" cy="8" r="5.5" />{/if}
  {#each PATHS[name] as d (d)}<path {d} />{/each}
  {#if name === 'plot'}<path class="fill" d="M5 9.5h2v2h-2z" />{/if}
</svg>

<style>
  .icon {
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: var(--icon-stroke);
    stroke-linecap: square;
    stroke-linejoin: miter;
  }

  .fill {
    fill: currentColor;
  }
</style>
