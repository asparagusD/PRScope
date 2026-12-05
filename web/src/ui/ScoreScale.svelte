<script lang="ts" module>
  export interface ScaleSegment {
    /** Stable key, e.g. the factor id. */
    key: string;
    /** Printed inside the segment when it is wide enough: the factor's number. */
    label: string;
    /** The factor's name, for the text alternative. */
    name: string;
    points: number;
    /** Where it starts on the 0-100 scale. */
    start: number;
  }

  export interface ScaleBand {
    label: string;
    from: number;
    to: number;
    /** The band the score falls in: its rule is drawn heavier and its word set bold. */
    current: boolean;
  }
</script>

<script lang="ts">
  // The ruled 0-100 score scale (E06, D01): bands above, the factors as segments whose
  // lengths are their points, a floor's lift drawn hollow, the score as an ink marker, ticks
  // at the band edges below. A linear scale beside its factors, never a dial (DESIGN.md).
  // Positions are percentages of the data; the component computes no layout of its own.
  interface Props {
    segments: readonly ScaleSegment[];
    /** A floor that raised the score above the factors' sum. */
    lift?: { from: number; to: number } | null;
    score: number;
    bands: readonly ScaleBand[];
    /** The whole scale's text alternative: "Score 68 of 100, level High; ...". */
    label: string;
  }

  let { segments, lift = null, score, bands, label }: Props = $props();

  /** A number needs about four points of width at the narrowest panel (D01: 12 px type). */
  const LABEL_MIN_POINTS = 4;
  const ticks = $derived([...new Set([0, ...bands.map((b) => b.to)])]);
  const pct = (value: number) => `${Math.min(100, Math.max(0, value))}%`;
</script>

<div class="scale" role="img" aria-label={label}>
  <div class="bands" aria-hidden="true">
    {#each bands as band (band.label)}
      <span
        class={['band', { current: band.current }]}
        style:inset-inline-start={pct(band.from)}
        style:inline-size={pct(band.to - band.from)}
      >
        {band.label}
      </span>
    {/each}
  </div>
  <div class="bar" aria-hidden="true">
    {#each segments as segment, i (segment.key)}
      <span
        class={['segment', i % 2 === 0 ? 'a' : 'b']}
        data-key={segment.key}
        data-points={segment.points}
        style:inset-inline-start={pct(segment.start)}
        style:inline-size={pct(segment.points)}
      >
        {segment.points >= LABEL_MIN_POINTS ? segment.label : ''}
      </span>
    {/each}
    {#if lift}
      <span
        class="lift"
        data-points={lift.to - lift.from}
        style:inset-inline-start={pct(lift.from)}
        style:inline-size={pct(lift.to - lift.from)}
      >
        {lift.to - lift.from >= 2 * LABEL_MIN_POINTS ? 'floor' : ''}
      </span>
    {/if}
    <span class="marker" style:inset-inline-start={pct(score)}></span>
  </div>
  <div class="ticks" aria-hidden="true">
    {#each ticks as tick (tick)}
      <span
        class={['tick', { first: tick === 0, last: tick === 100 }]}
        style:inset-inline-start={pct(tick)}
      >
        {tick}
      </span>
    {/each}
  </div>
</div>

<style>
  .scale {
    display: grid;
    gap: var(--space-4);
    min-inline-size: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  .bands,
  .bar,
  .ticks {
    position: relative;
  }

  .bands {
    block-size: calc(var(--type-micro-line) + var(--space-4));
  }

  .band {
    position: absolute;
    inset-block: 0;
    box-sizing: border-box;
    padding-inline: var(--space-2);
    border-block-end: var(--border-hairline) solid var(--mark-dimmed);
    color: var(--text-secondary);
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
  }

  /* The current band: heavier rule and bold word, so the level reads without colour. */
  .band.current {
    border-block-end: var(--border-strong) solid var(--mark);
    color: var(--text);
    font-weight: var(--weight-semibold);
  }

  .bar {
    block-size: var(--score-bar-height);
    box-sizing: border-box;
    border: var(--border-hairline) solid var(--score-floor-border);
  }

  .segment,
  .lift {
    position: absolute;
    inset-block: calc(-1 * var(--border-hairline));
    box-sizing: border-box;
    display: grid;
    place-items: center;
    overflow: hidden;
    color: var(--text);
    font-family: var(--font-soundings);
    font-weight: var(--weight-semibold);
    white-space: nowrap;
  }

  .segment {
    border: var(--border-hairline) solid var(--score-segment-border);
  }

  .segment + .segment {
    border-inline-start-width: 0;
  }

  .segment.a {
    background: var(--score-segment-a);
  }

  .segment.b {
    background: var(--score-segment-b);
  }

  /* A floor's lift: hollow, drawn as an outline only, and named. Never dashed (the grammar
     reserves dashes for conditional imports). */
  .lift {
    border: var(--border-hairline) solid var(--score-segment-border);
    background: transparent;
    color: var(--text-secondary);
    font-family: var(--font-lettering);
    font-weight: var(--weight-regular);
  }

  .marker {
    position: absolute;
    inset-block: calc(-1 * var(--space-4)) calc(-1 * var(--score-tick));
    inline-size: var(--score-marker-width);
    margin-inline-start: calc(-0.5 * var(--score-marker-width));
    background: var(--mark);
  }

  .ticks {
    block-size: calc(var(--score-tick) + var(--type-micro-line));
    font-family: var(--font-data);
    color: var(--text-secondary);
  }

  .tick {
    position: absolute;
    inset-block-start: 0;
    padding-block-start: var(--score-tick);
    transform: translateX(-50%);
  }

  .tick::before {
    content: '';
    position: absolute;
    inset-block-start: 0;
    inset-inline-start: 50%;
    inline-size: var(--border-hairline);
    block-size: var(--score-tick);
    background: var(--mark);
  }

  .tick.first {
    transform: none;
  }

  .tick.first::before {
    inset-inline-start: 0;
  }

  .tick.last {
    transform: translateX(-100%);
  }

  .tick.last::before {
    inset-inline-start: auto;
    inset-inline-end: 0;
  }

  @media (forced-colors: active) {
    .marker,
    .tick::before {
      forced-color-adjust: none;
      background: CanvasText;
    }
  }
</style>
