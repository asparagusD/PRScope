<script lang="ts">
  import NodeGlyph, { type NodeGlyphProps } from './NodeGlyph.svelte';

  interface Props extends Omit<NodeGlyphProps, 'cx' | 'cy'> {
    /** The square box drawn around the mark, in px. 24 holds the focus ring (r 11 + 2 px). */
    box?: number;
    /** A name for the mark when no visible word sits beside it. */
    label?: string;
  }

  let { box = 24, label, ...glyph }: Props = $props();
</script>

<svg
  class="node-mark"
  width={box}
  height={box}
  viewBox="{-box / 2} {-box / 2} {box} {box}"
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  focusable="false"
>
  <NodeGlyph {...glyph} />
</svg>

<style>
  svg {
    flex: none;
    display: inline-block;
    vertical-align: middle;
    overflow: visible;
  }
</style>
