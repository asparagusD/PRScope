<script lang="ts">
  // The plot and the inspector together (handoff E02), on a real sample: select a module on
  // the plot to draw its course line and read why it is here. ?sample=<name> picks the sample.
  import { checkReport } from '$web/explorer/data/read';
  import { buildView } from '$web/explorer/data/view';
  import { courseFor, inspect } from '$web/explorer/inspect';
  import Inspector from '$web/explorer/Inspector.svelte';
  import { layoutPlot } from '$web/plot/layout';
  import Plot from '$web/plot/Plot.svelte';

  const SAMPLES = import.meta.glob<unknown>('../samples/*.json', {
    eager: true,
    import: 'default',
  });
  const LARGEST = 720;
  const wanted = new URLSearchParams(location.search).get('sample') ?? 'large-synthetic-150';
  const sample = `../samples/${wanted}.json` in SAMPLES ? wanted : 'large-synthetic-150';

  let width = $state(0);
  let selected = $state<string | null>(null);
  const size = $derived(width > 0 ? Math.min(width, LARGEST) : LARGEST);
  const read = checkReport(SAMPLES[`../samples/${sample}.json`]);
  const view = read.ok ? buildView(read.report) : null;
  const layout = $derived(view ? layoutPlot(view, { size, includeTests: true }) : null);
  const inspection = $derived(view && selected ? inspect(view, selected) : null);
  const course = $derived(view && layout && selected ? courseFor(view, layout, selected) : []);
</script>

<section aria-labelledby="sheet-inspect" class="sheet">
  <h2 id="sheet-inspect">Inspector: {sample}</h2>
  {#if view && layout}
    <div class="grid">
      <div class="frame" bind:clientWidth={width}>
        <Plot
          {layout}
          notAnalysed={view.report.stats.not_analysed}
          changedCount={view.counts.changedPython}
          {course}
          bind:selected
        />
      </div>
      <div class="side">
        <Inspector {inspection} onclose={() => (selected = null)} />
      </div>
    </div>
  {:else}
    <p>The sample did not pass the contract.</p>
  {/if}
</section>

<style>
  .grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-24);
  }

  @media (min-width: 1024px) {
    .grid {
      grid-template-columns: minmax(0, 1fr) calc(var(--space-96) * 3.5);
    }
  }

  .frame {
    max-inline-size: calc(var(--space-64) * 12);
  }
</style>
