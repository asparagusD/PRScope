<script lang="ts">
  // The demo's island (C11.3): the real explorer, mounted client-only. It reads the report
  // exactly as the one-file explorer does, from the page's
  // <script type="application/json" id="prscope-report"> block, checked against the schema
  // (readEmbeddedReport); a report it cannot trust shows the designed page state instead.
  // The site owns the URL and the theme, so the explorer keeps no fragment and draws no
  // Day · Night of its own (handoff S03); its title sits under the page's h1.
  import { readEmbeddedReport } from '$web/explorer/data/read';
  import { buildView } from '$web/explorer/data/view';
  import Explorer from '$web/explorer/Explorer.svelte';
  import PageState from '$web/explorer/PageState.svelte';

  const read = readEmbeddedReport();
  const view = read.ok ? buildView(read.report) : null;
</script>

{#if view}
  <Explorer {view} fragment={false} titleLevel={2} themeToggle={false} />
{:else if !read.ok}
  <PageState problem={read.problem} />
{/if}
