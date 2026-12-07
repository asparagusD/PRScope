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
  /* E01: the title bar runs the page's full width at the top, its ink rule edge to edge; the
     rest keeps the page's gutter. */
  .page {
    --page-pad: var(--banner-pad-inline);
    padding: 0 var(--page-pad) var(--space-48);
  }

  .page :global(.title-block) {
    margin-inline: calc(var(--page-pad) * -1);
  }

  @media (max-width: 480px) {
    .page {
      --page-pad: var(--space-16);
    }
  }
</style>
