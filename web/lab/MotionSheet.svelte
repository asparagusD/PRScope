<script lang="ts">
  // The motion language at work (docs/design/MOTION.md): a short course line on the explorer's
  // engine (Web Animations), drawn leg by leg from the change outward, with the controls the
  // sequencer offers; and the sequencer contract run in this browser on that engine.
  import type { Attachment } from 'svelte/attachments';
  import Button from '$web/ui/Button.svelte';
  import { lineStroke } from '$web/ui/marks/geometry';
  import { runContract, type Outcome } from '$web/motion/contract';
  import { useSequencer, waapi } from '$web/motion/sequencer';

  const id = $props.id();
  const confirmed = lineStroke('confirmed', 'edge');
  const conditional = lineStroke('conditional', 'edge');
  // Elements the sequencer moves; it reads them on the first play, when they exist.
  const legs: Element[] = [];
  const rows: Element[] = [];
  const keep =
    (list: Element[], i: number): Attachment =>
    (node) => {
      list[i] = node;
    };
  let last = $state('—');
  let outcomes = $state<Outcome[] | undefined>(undefined);
  const stage: Element[] = [];

  // Legs draw outward 90 ms each; the inspector rows follow (storyboard 2). The dashed leg is
  // revealed by its solid mask path, so its dashes never change while it draws.
  const course = useSequencer(
    () => [
      ...legs.map((leg) => ({
        targets: [leg],
        from: { draw: 0 },
        to: { draw: 1 },
        duration: 'course-leg' as const,
        easing: 'in-out' as const,
      })),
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
  <svg class="course" viewBox="0 0 240 24" aria-hidden="true" focusable="false">
    <defs>
      <mask id="{id}-reveal" maskUnits="userSpaceOnUse">
        <path {@attach keep(legs, 1)} d="M80 12 H160" stroke="white" stroke-width="4" />
      </mask>
    </defs>
    <path {@attach keep(legs, 0)} d="M8 12 H80" stroke-width={confirmed.width} />
    <path
      d="M80 12 H160"
      mask="url(#{id}-reveal)"
      stroke-width={conditional.width}
      stroke-dasharray={conditional.dasharray}
    />
    <path {@attach keep(legs, 2)} d="M160 12 H232" stroke-width={confirmed.width} />
  </svg>
  <ul class="rows">
    {#each ['graph.py', 'report.py', 'test_graph.py'] as row, i (row)}
      <li {@attach keep(rows, i)}>{row}</li>
    {/each}
  </ul>
  <div class="controls">
    <Button onclick={() => course.play()}>Play</Button>
    <Button variant="secondary" onclick={() => course.reverse(2)}>Deselect</Button>
    <Button variant="secondary" onclick={() => course.skip()}>Skip</Button>
    <Button variant="ghost" onclick={() => course.interrupt()}>Interrupt</Button>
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
    inline-size: 100%;
    max-inline-size: calc(var(--space-96) * 4);
    fill: none;
    stroke: var(--mark);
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
