<script lang="ts">
  // The explorer's working surface on a real sample (handoff E05): Plot · List, the basis
  // chips, "Show tests", search and the inspector, with the state in the URL fragment.
  // ?sample=<name> picks the sample; prscope-c8 has changed files, tests and findings.
  import { checkReport } from '$web/explorer/data/read';
  import { buildView } from '$web/explorer/data/view';
  import Explorer from '$web/explorer/Explorer.svelte';

  const SAMPLES = import.meta.glob<unknown>('../samples/*.json', {
    eager: true,
    import: 'default',
  });
  const wanted = new URLSearchParams(location.search).get('sample') ?? 'prscope-c8';
  const sample = `../samples/${wanted}.json` in SAMPLES ? wanted : 'prscope-c8';
  const read = checkReport(SAMPLES[`../samples/${sample}.json`]);
  const view = read.ok ? buildView(read.report) : null;
</script>

<section aria-labelledby="sheet-list" class="sheet">
  <h2 id="sheet-list">Explorer: {sample}</h2>
  {#if view}
    <Explorer {view} titleLevel={3} />
  {:else}
    <p>The sample did not pass the contract.</p>
  {/if}
</section>
