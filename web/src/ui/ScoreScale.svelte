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
  //
  // Assembly (C12.4a, storyboard 3 as ADR-0048 amends it): with `assemble`, the fills are held
  // empty until `go` and the scale is on screen, then each factor's fill extends from its start
  // in order of contribution (score-segment each, score-stagger apart), its number fading in with
  // it; a floor's hollow lift and the marker come last. The numbers never count: every printed
  // value is final from the first frame. Once; any input skips it; reduced motion shows it all.
  import { untrack } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import { isReduced } from '$web/motion/reduced';
  import { createSequencer, type Sequencer, type Step } from '$web/motion/sequencer';

  interface Props {
    segments: readonly ScaleSegment[];
    /** A floor that raised the score above the factors' sum. */
    lift?: { from: number; to: number } | null;
    score: number;
    bands: readonly ScaleBand[];
    /** The whole scale's text alternative: "Score 68 of 100, level High; ...". */
    label: string;
    /** Assemble on first sight (the explorer's side column, once per load). */
    assemble?: boolean;
    /** The cue: the plot's sounding has ended. */
    go?: boolean;
    /** Called once when it has assembled, been skipped, or reduced motion showed it whole. */
    onassembled?: () => void;
  }

  let {
    segments,
    lift = null,
    score,
    bands,
    label,
    assemble = false,
    go = false,
    onassembled,
  }: Props = $props();

  let sequence: Sequencer | null = null;
  let target: HTMLElement | null = null;
  let ended = false;
  const skip = () => sequence?.skip();

  function end() {
    if (ended) return;
    ended = true;
    window.removeEventListener('pointerdown', skip, true);
    window.removeEventListener('keydown', skip, true);
    sequence?.destroy();
    sequence = null;
    onassembled?.();
  }

  function steps(bar: HTMLElement): Step[] {
    const list: Step[] = [
      {
        targets: [...bar.querySelectorAll('.segment .fill')],
        from: { scaleX: 0 },
        to: { scaleX: 1 },
        duration: 'score-segment',
        easing: 'out',
        stagger: 'score-stagger',
      },
      {
        targets: [...bar.querySelectorAll('.segment .label')],
        from: { opacity: 0 },
        to: { opacity: 1 },
        duration: 'score-segment',
        easing: 'out',
        stagger: 'score-stagger',
        with: true,
      },
    ];
    const floor = bar.querySelector('.lift .fill');
    if (floor) {
      list.push({
        targets: [floor],
        from: { scaleX: 0 },
        to: { scaleX: 1 },
        duration: 'score-segment',
        easing: 'out',
      });
    }
    list.push({
      targets: [...bar.querySelectorAll('.lift .label, .marker')],
      from: { opacity: 0 },
      to: { opacity: 1 },
      duration: 'score-segment',
      easing: 'out',
      with: floor !== null,
    });
    return list;
  }

  /** Builds the sequence held at its start, once, when the bar mounts with `assemble`. */
  const held: Attachment<HTMLElement> = (bar) =>
    untrack(() => {
      if (!assemble) return;
      if (isReduced()) {
        queueMicrotask(end);
        return;
      }
      target = bar;
      sequence = createSequencer(steps(bar), { oncomplete: end });
      sequence.jump('start');
      window.addEventListener('pointerdown', skip, true);
      window.addEventListener('keydown', skip, true);
      return () => {
        window.removeEventListener('pointerdown', skip, true);
        window.removeEventListener('keydown', skip, true);
        sequence?.destroy();
        sequence = null;
      };
    });

  /** Plays it when the cue has come and the scale is on screen. */
  const cue: Attachment<HTMLElement> = () => {
    if (!go) return;
    return untrack(() => {
      const running = sequence;
      const bar = target;
      if (!running || !bar) return;
      if (typeof IntersectionObserver === 'undefined') {
        void running.play();
        return;
      }
      const seen = new IntersectionObserver((entries) => {
        if (!entries.some((e) => e.isIntersecting)) return;
        seen.disconnect();
        void running.play();
      });
      seen.observe(bar);
      return () => seen.disconnect();
    });
  };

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
  <div class="bar" aria-hidden="true" {@attach held} {@attach cue}>
    {#each segments as segment, i (segment.key)}
      <span
        class={['segment', i % 2 === 0 ? 'a' : 'b']}
        data-key={segment.key}
        data-points={segment.points}
        style:inset-inline-start={pct(segment.start)}
        style:inline-size={pct(segment.points)}
      >
        <span class="fill"></span><span class="label">
          {segment.points >= LABEL_MIN_POINTS ? segment.label : ''}
        </span>
      </span>
    {/each}
    {#if lift}
      <span
        class="lift"
        data-points={lift.to - lift.from}
        style:inset-inline-start={pct(lift.from)}
        style:inline-size={pct(lift.to - lift.from)}
      >
        <span class="fill"></span><span class="label">
          {lift.to - lift.from >= 2 * LABEL_MIN_POINTS ? 'floor' : ''}
        </span>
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

  /* The fill carries the segment's ground and rule, so it can extend from its start while the
     number above it only fades (C12.4a). */
  .fill {
    position: absolute;
    inset: 0;
    box-sizing: border-box;
    transform-origin: left center;
  }

  .label {
    position: relative;
  }

  .segment .fill {
    border: var(--border-hairline) solid var(--score-segment-border);
  }

  .segment + .segment .fill {
    border-inline-start-width: 0;
  }

  .segment.a .fill {
    background: var(--score-segment-a);
  }

  .segment.b .fill {
    background: var(--score-segment-b);
  }

  /* A floor's lift: hollow, drawn as an outline only, and named. Never dashed (the grammar
     reserves dashes for conditional imports). */
  .lift .fill {
    border: var(--border-hairline) solid var(--score-segment-border);
    background: transparent;
  }

  .lift {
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
