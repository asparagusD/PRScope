<script lang="ts">
  import HatchPattern, { type HatchKind } from './HatchPattern.svelte';

  interface Props {
    width: number;
    height: number;
    kind?: HatchKind;
    /** Draw the hairline frame a swatch has; a place on the plot has none. */
    framed?: boolean;
  }

  let { width, height, kind = 'place', framed = true }: Props = $props();
  const id = $props.id();
</script>

<!-- A hatched area: the one mark for "not analysed". Its word always travels beside it. -->
<svg
  class="hatch"
  data-basis="not-analysed"
  {width}
  {height}
  viewBox="0 0 {width} {height}"
  aria-hidden="true"
  focusable="false"
>
  <defs><HatchPattern {id} {kind} /></defs>
  <rect
    class={{ framed }}
    x="0.5"
    y="0.5"
    width={Math.max(0, width - 1)}
    height={Math.max(0, height - 1)}
    fill="url(#{id})"
  />
</svg>

<style>
  svg {
    flex: none;
    display: inline-block;
    vertical-align: middle;
  }

  rect {
    stroke: none;
  }

  rect.framed {
    stroke: var(--basis-not-analysed-stroke);
    stroke-width: var(--border-hairline);
  }
</style>
