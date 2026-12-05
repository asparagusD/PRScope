<script lang="ts">
  // The explorer page: read the embedded report once, then the explorer, or the designed
  // page state when there is no report it can trust (E10d, E10e).
  import { readEmbeddedReport } from './data/read';
  import { buildView } from './data/view';
  import Explorer from './Explorer.svelte';
  import PageState from './PageState.svelte';

  const read = readEmbeddedReport();
  const view = read.ok ? buildView(read.report) : null;
</script>

{#if view}
  <main class="page"><Explorer {view} /></main>
{:else if !read.ok}
  <div class="page"><PageState problem={read.problem} /></div>
{/if}

<style>
  .page {
    padding: var(--space-16) var(--space-24) var(--space-48);
  }

  @media (max-width: 480px) {
    .page {
      padding-inline: var(--space-16);
    }
  }
</style>
