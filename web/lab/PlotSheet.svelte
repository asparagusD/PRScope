<script lang="ts">
  // The plot on real engine output (web/samples/, made by `python tools/dev.py samples`): the
  // data goes through the same contract and view-model as the explorer, then layoutPlot().
  import { checkReport } from '$web/explorer/data/read';
  import { buildView } from '$web/explorer/data/view';
  import { layoutPlot } from '$web/plot/layout';
  import Plot from '$web/plot/Plot.svelte';

  let { sample }: { sample: string } = $props();

  const SAMPLES = import.meta.glob<unknown>('../samples/*.json', {
    eager: true,
    import: 'default',
  });
  /** The plot is laid out at the width it is drawn at, never scaled down: text stays at
   *  12 px (DESIGN.md). Before the first measurement, and on the server, 720. */
  const LARGEST = 720;
  let width = $state(0);
  const size = $derived(width > 0 ? Math.min(width, LARGEST) : LARGEST);

  const result = $derived.by(() => {
    const raw = SAMPLES[`../samples/${sample}.json`];
    const read = checkReport(raw);
    if (!read.ok) return { ok: false as const, why: read.problem.kind };
    const view = buildView(read.report);
    return {
      ok: true as const,
      view,
      layout: layoutPlot(view, { size }),
    };
  });
</script>

<section aria-labelledby="sheet-plot">
  <h2 id="sheet-plot">Plot: {sample}</h2>
  {#if result.ok}
    <p>
      {result.layout.marks.length} marks, {result.layout.aggregates.length} aggregates,
      {result.layout.rings.length} rings, {result.layout.sectors.length} sectors.
    </p>
    <div class="frame" bind:clientWidth={width}>
      <Plot
        layout={result.layout}
        notAnalysed={result.view.report.stats.not_analysed}
        changedCount={result.view.counts.changedPython}
      />
    </div>
  {:else}
    <p>The sample did not pass the contract: {result.why}.</p>
  {/if}
</section>

<style>
  .frame {
    max-inline-size: calc(var(--space-64) * 12);
  }
</style>
