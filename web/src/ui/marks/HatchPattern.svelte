<svelte:options namespace="svg" />

<script lang="ts" module>
  import { PATTERN } from './geometry';

  /** node: inside a node mark (2.5 px pitch). place: swatches and places (5 px period).
   *  strip: the 3 px underline strip. All at 45°, the one meaning of hatching: not analysed. */
  export type HatchKind = 'node' | 'place' | 'strip';

  const PITCH: Readonly<Record<HatchKind, number>> = {
    node: PATTERN.nodeHatchPitch,
    place: PATTERN.placeHatchPeriod,
    strip: PATTERN.hatchStrip,
  };
</script>

<script lang="ts">
  let { id, kind = 'place' }: { id: string; kind?: HatchKind } = $props();
  const pitch = $derived(PITCH[kind]);
</script>

<!-- One hatch definition; the caller fills a shape with url(#id). -->
<pattern
  {id}
  class={kind}
  width={pitch}
  height={pitch}
  patternUnits="userSpaceOnUse"
  patternTransform="rotate(45)"
>
  <line x1="0" y1="0" x2="0" y2={pitch} />
</pattern>

<style>
  line {
    stroke: var(--basis-not-analysed-stroke);
  }

  .node line {
    stroke-width: var(--node-hatch-line);
  }

  .strip line {
    stroke-width: var(--strip-hatch-line);
  }

  .place line {
    stroke-width: var(--place-hatch-line);
  }
</style>
