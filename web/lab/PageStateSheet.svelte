<script lang="ts">
  // The explorer's page states (handoff E10d, E10e): ?problem=missing|damaged|newer. Each
  // problem is made by the real reader from real input: an empty block, a sample with one
  // value broken, a sample whose schema_version is newer than this page.
  import { checkReport, parseReport, type Problem } from '$web/explorer/data/read';
  import PageState from '$web/explorer/PageState.svelte';

  const SAMPLES = import.meta.glob<unknown>('../samples/chain.json', {
    eager: true,
    import: 'default',
  });
  const chain = SAMPLES['../samples/chain.json'] as Record<string, unknown>;
  const wanted = new URLSearchParams(location.search).get('problem') ?? 'damaged';

  function problemOf(name: string): Problem | null {
    if (name === 'missing') {
      const read = parseReport('');
      return read.ok ? null : read.problem;
    }
    const broken = structuredClone(chain);
    if (name === 'newer') broken['schema_version'] = '2.0';
    else {
      const [first] = broken['affected'] as Record<string, unknown>[];
      if (first) first['hops'] = 'three';
    }
    const read = checkReport(broken);
    return read.ok ? null : read.problem;
  }
  const problem = problemOf(wanted);
</script>

<section aria-labelledby="sheet-page-state" class="sheet">
  <h2 id="sheet-page-state">Page state: {wanted}</h2>
  {#if problem}
    <PageState {problem} level={3} />
  {:else}
    <p>The reader accepted this input; there is no page state to show.</p>
  {/if}
</section>
