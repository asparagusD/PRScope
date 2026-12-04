<script lang="ts" module>
  /** edge: a 1.5 px import edge. underline: the 1 px underline under a path or line number.
   *  chip: a chip border drawn as an SVG rect, never CSS `dashed` (browsers pick the dash). */
  export type LineRole = 'edge' | 'underline' | 'chip';
</script>

<script lang="ts">
  import { requireBasis, type Basis } from './basis';
  import { lineStroke } from './geometry';
  import HatchPattern from './HatchPattern.svelte';

  interface Props {
    basis: Basis;
    role?: LineRole;
    /** Swatch size in CSS px; the pattern values never scale with it. */
    width?: number;
    height?: number;
  }

  let { basis, role = 'edge', width = 16, height = 10 }: Props = $props();

  const id = $props.id();
  const checked = $derived(requireBasis(basis, 'LineStyle'));
  const hatch = `${id}-hatch`;
  // Lines sit on the half-pixel grid so a 1 px stroke stays crisp (D01).
  const mid = $derived(role === 'underline' ? height - 0.5 : height / 2);
  const stroke = $derived(
    checked === 'not-analysed'
      ? undefined
      : lineStroke(checked, role === 'edge' ? 'edge' : 'underline'),
  );
</script>

<!-- Decorative: the basis word always travels beside this swatch. -->
<svg
  class="line-style {checked} {role}"
  data-basis={checked}
  {width}
  {height}
  viewBox="0 0 {width} {height}"
  aria-hidden="true"
  focusable="false"
>
  {#if checked === 'not-analysed'}
    <defs><HatchPattern id={hatch} kind={role === 'underline' ? 'strip' : 'place'} /></defs>
    {#if role === 'underline'}
      <rect class="strip" x="0" y={height - 3} {width} height="3" fill="url(#{hatch})" />
    {:else}
      <rect
        class="hatch"
        x="0.5"
        y="0.5"
        width={width - 1}
        height={height - 1}
        fill="url(#{hatch})"
      />
    {/if}
  {:else if stroke && role === 'chip'}
    <rect
      x="0.5"
      y="0.5"
      width={width - 1}
      height={height - 1}
      rx="2"
      fill="none"
      stroke-width="1"
      stroke-dasharray={stroke.dasharray}
      stroke-dashoffset={stroke.dashoffset}
      stroke-linecap={stroke.linecap}
    />
  {:else if stroke}
    <line
      x1={role === 'edge' ? 1 : 0.5}
      y1={mid}
      x2={role === 'edge' ? width - 1 : width - 0.5}
      y2={mid}
      stroke-width={stroke.width}
      stroke-dasharray={stroke.dasharray}
      stroke-dashoffset={stroke.dashoffset}
      stroke-linecap={stroke.linecap}
    />
  {/if}
</svg>

<style>
  svg {
    flex: none;
    display: inline-block;
    vertical-align: middle;
    overflow: visible;
  }

  line,
  rect {
    stroke: var(--mark);
  }

  .confirmed :is(line, rect) {
    stroke: var(--basis-confirmed-stroke);
  }

  .conditional :is(line, rect) {
    stroke: var(--basis-conditional-stroke);
  }

  .heuristic :is(line, rect) {
    stroke: var(--basis-heuristic-stroke);
  }

  .hatch {
    stroke: var(--basis-not-analysed-stroke);
    stroke-width: var(--border-hairline);
  }

  .strip {
    stroke: none;
  }
</style>
