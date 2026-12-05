<svelte:options namespace="svg" />

<script lang="ts" module>
  import type { Basis, NodeKind } from './basis';

  export interface NodeGlyphProps {
    kind: NodeKind;
    /** Required, except for a changed node: the change is the origin and has no basis. */
    basis: Basis | null;
    /** Changed in this pull request: filled magenta, the one use of magenta on the plot. */
    changed?: boolean;
    /** A changed file the analysis could not parse: a magenta outline around the hatch, so
     *  it is both this pull request's and not analysed (E10c). Only with `changed`. */
    unparsed?: boolean;
    selected?: boolean;
    focused?: boolean;
    /** Outside the current focus: drawn at 3:1, still selectable (C03). */
    dimmed?: boolean;
    /** Diameter of a source circle or side of a test square, in px (8, 10 or 12, D01). */
    size?: number;
    cx?: number;
    cy?: number;
  }
</script>

<script lang="ts">
  import { requireBasis } from './basis';
  import { NODE, NODE_BASE_SIZE, outlineStroke } from './geometry';
  import HatchPattern from './HatchPattern.svelte';

  let {
    kind,
    basis,
    changed = false,
    unparsed = false,
    selected = false,
    focused = false,
    dimmed = false,
    size = NODE_BASE_SIZE,
    cx = 0,
    cy = 0,
  }: NodeGlyphProps = $props();

  const id = $props.id();
  const checked = $derived(changed && basis === null ? null : requireBasis(basis, 'NodeGlyph'));
  const scale = $derived(size / NODE_BASE_SIZE);
  // A changed node is solid magenta: its own basis is not drawn (it is the change itself).
  const stroke = $derived(
    outlineStroke(kind, checked === null || changed ? 'confirmed' : checked, size),
  );
  const hatched = $derived((!changed && checked === 'not-analysed') || (changed && unparsed));
  const r = $derived(size / 2 + (changed && kind === 'source' ? NODE.changedGrowth * scale : 0));
</script>

<g
  class={[
    'node',
    kind,
    checked,
    { changed, unparsed: changed && unparsed, selected, focused, dimmed },
  ]}
  data-kind={kind}
  data-basis={checked ?? undefined}
  data-changed={changed}
>
  {#if hatched}
    <defs><HatchPattern {id} kind="node" /></defs>
  {/if}
  {#if selected}
    <circle class="select-ring" {cx} {cy} r={NODE.selectRing * scale} />
  {/if}
  {#if focused}
    <circle class="focus-ring" {cx} {cy} r={NODE.focusRing * scale} />
  {/if}
  {#if kind === 'source'}
    <circle
      class="core"
      {cx}
      {cy}
      {r}
      style:fill={hatched ? `url(#${id})` : undefined}
      stroke-width={stroke.width}
      stroke-dasharray={stroke.dasharray}
      stroke-dashoffset={stroke.dashoffset}
      stroke-linecap={stroke.linecap}
    />
  {:else}
    <rect
      class="core"
      x={cx - size / 2}
      y={cy - size / 2}
      width={size}
      height={size}
      style:fill={hatched ? `url(#${id})` : undefined}
      stroke-width={stroke.width}
      stroke-dasharray={stroke.dasharray}
      stroke-dashoffset={stroke.dashoffset}
      stroke-linecap={stroke.linecap}
    />
  {/if}
</g>

<style>
  .core {
    fill: var(--surface);
    stroke: var(--mark);
  }

  .dimmed:not(.changed) .core {
    stroke: var(--mark-dimmed);
  }

  .changed .core {
    fill: var(--pull-request);
    stroke: var(--pull-request);
  }

  /* The hatch shows through; the outline stays this pull request's. */
  .changed.unparsed .core {
    fill: var(--surface);
    stroke-width: var(--node-select-width);
  }

  .select-ring {
    fill: var(--surface);
    stroke: var(--mark);
    stroke-width: var(--node-select-width);
  }

  .focus-ring {
    fill: none;
    stroke: var(--focus);
    stroke-width: var(--focus-width);
  }
</style>
