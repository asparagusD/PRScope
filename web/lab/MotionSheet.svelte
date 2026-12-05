<script lang="ts">
  // The motion language at work (docs/design/MOTION.md): storyboard 2's course line on the
  // explorer's engine (Web Animations). Selecting dims the unrelated marks to ink4, the legs draw
  // from the change outward with their hop badges, and the inspector rows follow; deselect
  // retracts at twice the speed. Below it, the sequencer contract run in this browser.
  import type { Attachment } from 'svelte/attachments';
  import Button from '$web/ui/Button.svelte';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import NodeGlyph from '$web/ui/marks/NodeGlyph.svelte';
  import { lineStroke } from '$web/ui/marks/geometry';
  import { runContract, type Outcome } from '$web/motion/contract';
  import { useSequencer, waapi } from '$web/motion/sequencer';

  const id = $props.id();
  const confirmed = lineStroke('confirmed', 'edge');
  const conditional = lineStroke('conditional', 'edge');
  // The course, in the svg's own pixels (drawn at 1x, so the patterns never scale): the change
  // at the origin, three stops, and one unrelated module off the second stop.
  const Y = 14;
  const STOPS = [8, 84, 164, 244] as const;
  const legMid = (i: number) => ((STOPS[i] ?? 0) + (STOPS[i + 1] ?? 0)) / 2;
  // Elements the sequencer moves; it reads them on the first play, when they exist.
  const legs: Element[] = [];
  const badges: Element[] = [];
  const rows: Element[] = [];
  const keep =
    (list: Element[], i: number): Attachment =>
    (node) => {
      list[i] = node;
    };
  let selected = $state(false);
  let last = $state('—');
  let outcomes = $state<Outcome[] | undefined>(undefined);
  const stage: Element[] = [];

  // Each leg draws in 90 ms with its badge fading in beside it; the rows follow (storyboard 2).
  // The dashed leg is revealed by its solid mask path, so its dashes never change while it draws.
  const course = useSequencer(
    () => [
      ...legs.flatMap((leg, i) => [
        {
          targets: [leg],
          from: { draw: 0 },
          to: { draw: 1 },
          duration: 'course-leg' as const,
          easing: 'in-out' as const,
        },
        {
          targets: badges[i] ? [badges[i]] : [],
          from: { opacity: 0 },
          to: { opacity: 1 },
          duration: 'course-leg' as const,
          easing: 'in-out' as const,
          with: true,
        },
      ]),
      {
        targets: rows,
        from: { opacity: 0, y: 4 },
        to: { opacity: 1, y: 0 },
        duration: 'course-detail',
        easing: 'out',
        stagger: 'score-stagger',
      },
    ],
    { engine: waapi, oncomplete: (d) => (last = d) },
  );

  function play() {
    selected = true;
    course.play();
  }

  function deselect() {
    selected = false;
    course.reverse(2);
  }

  async function contract() {
    const host = stage[0];
    if (!host) return;
    outcomes = undefined;
    outcomes = await runContract(waapi, host);
  }
  const passed = $derived(outcomes?.every((o) => o.ok));
</script>

<section aria-labelledby="{id}-motion">
  <h2 id="{id}-motion">Motion</h2>
  <div class={['course', { selected }]}>
    <svg width="252" height="44" viewBox="0 0 252 44" aria-hidden="true" focusable="false">
      <defs>
        <mask id="{id}-reveal" maskUnits="userSpaceOnUse">
          <path {@attach keep(legs, 1)} d="M84 {Y} H164" stroke="white" stroke-width="4" />
        </mask>
      </defs>
      <g class="unrelated">
        <path d="M84 {Y} L124 36" stroke-width={confirmed.width} />
        <NodeGlyph kind="source" basis="confirmed" dimmed={selected} cx={124} cy={36} />
      </g>
      <path {@attach keep(legs, 0)} d="M8 {Y} H84" stroke-width={confirmed.width} />
      <path
        d="M84 {Y} H164"
        mask="url(#{id}-reveal)"
        stroke-width={conditional.width}
        stroke-dasharray={conditional.dasharray}
      />
      <path {@attach keep(legs, 2)} d="M164 {Y} H244" stroke-width={confirmed.width} />
      <NodeGlyph kind="source" basis="confirmed" cx={84} cy={Y} />
      <NodeGlyph kind="source" basis="conditional" cx={164} cy={Y} />
      <NodeGlyph kind="test" basis="confirmed" cx={244} cy={Y} />
      <NodeGlyph kind="source" basis="confirmed" changed cx={8} cy={Y} />
    </svg>
    {#each [0, 1, 2] as i (i)}
      <span class="hop-at" style:left="{legMid(i)}px" style:top="{Y}px" {@attach keep(badges, i)}>
        <HopNumeral hops={i + 1} variant="badge" />
      </span>
    {/each}
  </div>
  <ul class="rows">
    {#each ['graph.py', 'report.py', 'test_graph.py'] as row, i (row)}
      <li {@attach keep(rows, i)}>{row}</li>
    {/each}
  </ul>
  <div class="controls">
    <Button variant="primary" onclick={play}>Select</Button>
    <Button variant="secondary" onclick={deselect}>Deselect</Button>
    <Button variant="secondary" onclick={() => course.skip()}>Skip</Button>
    <Button variant="secondary" onclick={() => course.interrupt()}>Interrupt</Button>
    <output data-testid="completed">Completed: {last}</output>
  </div>
  <div class="controls">
    <Button variant="secondary" onclick={contract}>Run the sequencer contract</Button>
    {#if outcomes}
      <output data-contract={passed ? 'pass' : 'fail'}>
        {outcomes.filter((o) => o.ok).length} of {outcomes.length} pass
      </output>
    {/if}
  </div>
  {#if outcomes}
    <ul class="outcomes">
      {#each outcomes as o (o.name)}
        <li>{o.ok ? 'pass' : 'FAIL'} · {o.name}{o.ok ? '' : ` · ${o.detail}`}</li>
      {/each}
    </ul>
  {/if}
  <div class="stage" {@attach keep(stage, 0)} aria-hidden="true"></div>
</section>

<style>
  section {
    margin-block-end: var(--space-32);
  }

  h2 {
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
    font-weight: var(--weight-semibold);
  }

  .course {
    position: relative;
    inline-size: max-content;
    max-inline-size: 100%;
  }

  svg {
    display: block;
    fill: none;
    stroke: var(--mark);
  }

  /* Storyboard 2: unrelated marks dim to ink4 as a colour cross-fade, never by movement. */
  .unrelated path,
  .unrelated :global(.core) {
    transition: stroke var(--duration-course-dim) var(--easing-hover);
  }

  .selected .unrelated path {
    stroke: var(--mark-dimmed);
  }

  .hop-at {
    position: absolute;
    translate: -50% -50%;
    display: inline-flex;
  }

  .rows,
  .outcomes {
    margin: var(--space-8) 0;
    padding: 0;
    list-style: none;
    font-family: var(--font-data);
    font-size: var(--type-small-size);
  }

  .controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8);
    margin-block: var(--space-12);
  }

  .stage {
    block-size: 0;
    overflow: hidden;
  }
</style>
