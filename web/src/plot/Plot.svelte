<script lang="ts">
  // The Soundings plot (ADR-0014, handoff E01, E03, E04, E09): draws a layout's data and nothing
  // else. Every position comes from layoutPlot() or anchorsFor(); this file computes none
  // (plot-boundary.test.ts). It renders on the server as well, so the site can print a plot
  // with no JavaScript.
  import { lineStroke } from '$web/ui/marks/geometry';
  import HatchPattern from '$web/ui/marks/HatchPattern.svelte';
  import NodeGlyph from '$web/ui/marks/NodeGlyph.svelte';
  import { visible } from '$web/ui/text';
  import { anchorsFor, barKey } from './anchors';
  import type { Aggregate, Layout, RingBand } from './layout';

  interface Props {
    layout: Layout;
    /** Python files the analysis could not parse: drawn as a named place, never left blank. */
    notAnalysed: number;
    /** Changed Python files, for the centre caption when they are more than one mark. */
    changedCount: number;
  }

  let { layout, notAnalysed, changedCount }: Props = $props();

  const id = $props.id();
  const anchors = $derived(anchorsFor(layout));
  const bands = $derived([...layout.rings].reverse());
  const labelAt = $derived(new Map(anchors.ringLabels.map((l) => [l.ring, l])));
  const barAt = $derived(new Map(anchors.bars.map((b) => [b.key, b])));
  const TINTS = ['ring-1', 'ring-2', 'ring-3', 'ring-4'] as const;
  /** An aggregated change: one filled mark at the largest node size (D01: 8, 10 or 12). */
  const CHANGE_MARK = 12;
  const tint = (ring: number) => TINTS[ring - 1] ?? 'ring-4';
  /** "1 hop 29", "2 hops 0", "8+ hops 6": zero stays visible (DESIGN.md). */
  const ringText = (band: RingBand) =>
    `${band.label} ${band.label === '1' ? 'hop' : 'hops'} ${band.count}`;
  const barStroke = (a: Aggregate) =>
    a.weakest === null || a.weakest === 'not-analysed' ? null : lineStroke(a.weakest, 'edge');
</script>

<svg
  class="plot"
  viewBox="0 0 {layout.size} {layout.size}"
  role="img"
  aria-labelledby="{id}-title"
  data-size={layout.size}
>
  <title id="{id}-title">Plot of the change: rings are hops from the changed files</title>
  <defs>
    <HatchPattern id="{id}-place" kind="place" />
  </defs>

  <g class="bands" aria-hidden="true">
    {#each bands as band (band.ring)}
      <circle
        class={['band', tint(band.ring)]}
        cx={layout.centre}
        cy={layout.centre}
        r={band.outer}
      />
    {/each}
    <circle class="disc" cx={layout.centre} cy={layout.centre} r={layout.r0} />
    {#each layout.rings as band (band.ring)}
      <circle class="rule" cx={layout.centre} cy={layout.centre} r={band.outer} />
    {/each}
    {#if layout.rings.length}
      <circle class="rule" cx={layout.centre} cy={layout.centre} r={layout.r0} />
    {/if}
    {#each anchors.ticks as tick, i (i)}
      <line class="tick" x1={tick.x1} y1={tick.y1} x2={tick.x2} y2={tick.y2} />
    {/each}
  </g>

  <g class="sectors" aria-hidden="true">
    {#each anchors.sectorLabels as label (label.key)}
      <text class="sector-label" x={label.x} y={label.y} text-anchor={label.anchor}>
        <tspan>{visible(label.text)}</tspan>
        {#if label.changed > 0}
          <tspan class="changed-count" x={label.x} dy="1.33em">{label.changed} changed</tspan>
        {/if}
      </text>
    {/each}
  </g>

  <g class="aggregates">
    {#each layout.aggregates as aggregate (barKey(aggregate))}
      {@const bar = barAt.get(barKey(aggregate))}
      {@const stroke = barStroke(aggregate)}
      {#if bar}
        <line
          class={['bar', aggregate.weakest]}
          data-count={aggregate.count}
          x1={bar.x1}
          y1={bar.y1}
          x2={bar.x2}
          y2={bar.y2}
          stroke={stroke ? undefined : `url(#${id}-place)`}
          stroke-dasharray={stroke?.dasharray}
          stroke-linecap={stroke?.linecap}
        />
      {/if}
    {/each}
  </g>

  <g class="marks">
    {#each layout.marks as mark (mark.path)}
      <g class="mark" data-path={mark.path} data-ring={mark.ring}>
        <NodeGlyph
          kind={mark.kind}
          basis={mark.basis}
          changed={mark.changed}
          cx={mark.x}
          cy={mark.y}
        />
        {#if mark.label}
          <text
            class={['mark-label', { test: mark.kind === 'test', changed: mark.changed }]}
            x={mark.label.x}
            y={mark.label.y}
            text-anchor={mark.label.anchor}
          >
            {visible(mark.label.text)}
          </text>
        {/if}
      </g>
    {/each}
  </g>

  {#each layout.aggregates.filter((a) => a.ring === 0) as change (barKey(change))}
    <g class="mark changed-aggregate" data-count={change.count}>
      <NodeGlyph
        kind="source"
        basis={null}
        changed
        size={CHANGE_MARK}
        cx={change.x}
        cy={change.y}
      />
    </g>
  {/each}

  {#if anchors.caption}
    <text class="caption" x={anchors.caption.x} y={anchors.caption.y} text-anchor="middle">
      <tspan class="caption-count">{changedCount}</tspan>
      <tspan x={anchors.caption.x} dy="1.33em">changed</tspan>
    </text>
  {/if}

  <g class="ring-labels">
    {#each layout.rings as band (band.ring)}
      {@const at = labelAt.get(band.ring)}
      {#if at}
        <text class="ring-label" x={at.x} y={at.y} text-anchor="middle">{ringText(band)}</text>
      {/if}
    {/each}
  </g>

  <g class="place" aria-hidden="true">
    <rect
      class="swatch"
      x={anchors.notAnalysed.swatch.x}
      y={anchors.notAnalysed.swatch.y}
      width={anchors.notAnalysed.swatch.width}
      height={anchors.notAnalysed.swatch.height}
      fill="url(#{id}-place)"
    />
    <text
      class="place-label"
      x={anchors.notAnalysed.text.x}
      y={anchors.notAnalysed.text.y}
      text-anchor="end"
    >
      Not analysed {notAnalysed}
    </text>
  </g>

  <g class="neatline" aria-hidden="true">
    <rect
      class="outer"
      x={anchors.frame.outer.x}
      y={anchors.frame.outer.y}
      width={anchors.frame.outer.width}
      height={anchors.frame.outer.height}
    />
    <rect
      class="inner"
      x={anchors.frame.inner.x}
      y={anchors.frame.inner.y}
      width={anchors.frame.inner.width}
      height={anchors.frame.inner.height}
    />
  </g>
</svg>

<style>
  .plot {
    display: block;
    inline-size: 100%;
    block-size: auto;
    max-inline-size: 100%;
    background: var(--surface);
    font-family: var(--font-lettering);
    font-size: var(--type-micro-size);
    /* Text in the plot is data: it takes the page's selection colours, never the browser's. */
    user-select: none;
  }

  /* Hairlines keep their width at any scale and device pixel ratio. */
  .rule,
  .tick,
  .neatline rect {
    vector-effect: non-scaling-stroke;
    fill: none;
  }

  .band {
    stroke: none;
  }

  .ring-1 {
    fill: var(--ring-1);
  }

  .ring-2 {
    fill: var(--ring-2);
  }

  .ring-3 {
    fill: var(--ring-3);
  }

  .ring-4 {
    fill: var(--ring-4);
  }

  .disc {
    fill: var(--surface);
  }

  .rule {
    stroke: var(--mark-dimmed);
    stroke-width: var(--ring-rule-width);
  }

  .tick {
    stroke: var(--text-secondary);
    stroke-width: var(--border-hairline);
  }

  .neatline .outer {
    stroke: var(--mark);
    stroke-width: var(--neatline-outer-width);
  }

  .neatline .inner {
    stroke: var(--mark);
    stroke-width: var(--border-neatline-inner);
  }

  text {
    fill: var(--text);
    dominant-baseline: middle;
    /* The label halo: a ground-coloured stroke painted under each glyph. */
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: var(--label-halo);
    stroke-linejoin: round;
  }

  .sector-label {
    fill: var(--text-secondary);
  }

  .changed-count,
  .caption,
  .mark-label.changed {
    fill: var(--pull-request);
  }

  .mark-label {
    font-family: var(--font-data);
  }

  .mark-label.test {
    font-style: italic;
  }

  .ring-label,
  .caption-count {
    font-family: var(--font-soundings);
    font-weight: var(--weight-soundings);
    font-variant-numeric: var(--numeric-soundings);
  }

  .place-label {
    fill: var(--text-secondary);
  }

  .swatch {
    stroke: var(--basis-not-analysed-stroke);
    stroke-width: var(--border-hairline);
  }

  .bar {
    stroke: var(--mark);
    stroke-width: var(--aggregate-bar-width);
  }

  @media (forced-colors: active) {
    .band,
    .disc {
      fill: Canvas;
    }

    .changed-count,
    .caption,
    .mark-label.changed {
      fill: CanvasText;
    }
  }
</style>
