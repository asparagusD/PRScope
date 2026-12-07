<script lang="ts">
  // When the page has no report it can trust (handoff E10d, E10e): a title block, a banner
  // that says nothing below is from a report, and one designed message that says what
  // happened and what to do. Never a blank page, never a stack trace, never a partial read.
  import { cssPx } from '$web/ui/position';
  import Banner from '$web/ui/Banner.svelte';
  import Button from '$web/ui/Button.svelte';
  import EmptyState from '$web/ui/EmptyState.svelte';
  import TitleBlock from '$web/ui/TitleBlock.svelte';
  import { visible } from '$web/ui/text';
  import type { Problem } from './data/read';

  interface Props {
    problem: Problem;
    level?: 1 | 2 | 3;
  }

  let { problem, level = 1 }: Props = $props();

  let copied = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  const message = $derived.by(() => {
    switch (problem.kind) {
      case 'missing':
        return {
          title: 'There is no report on this page',
          body: 'This page holds no report data, so there is nothing to draw. Open the explorer file that came with the workflow run, or read the pull request comment.',
          copy: null,
        };
      case 'damaged':
        return {
          title: 'The report data is damaged',
          body: 'The embedded report.json does not match its schema, so nothing is drawn: a partly read report could show the wrong modules. Run the analysis again or download the report artifact from the workflow run.',
          copy: { label: 'Copy the error', text: problem.detail },
        };
      case 'newer-version':
        return {
          title: 'This report is newer than this page',
          body: `It was written with report format ${problem.found}. This page reads format ${problem.supported.split('.')[0]}.x, so it shows nothing rather than guess. Open the report with the explorer from a newer PRScope, or read the pull request comment, which shows the latest run that finished.`,
          copy: { label: 'Copy the report format', text: `report format ${problem.found}` },
        };
    }
  });

  async function copy(text: string) {
    try {
      await navigator.clipboard?.writeText(text);
      copied = true;
      clearTimeout(timer);
      timer = setTimeout(() => (copied = false), cssPx('--duration-copy-hold', 1600));
    } catch {
      copied = false;
    }
  }
</script>

<div class="page-state" data-problem={problem.kind}>
  <TitleBlock title="PRScope explorer" {level} />
  {#if problem.kind !== 'newer-version'}
    <Banner tone="warning">The report could not be read. Nothing below is from it.</Banner>
  {/if}
  <main class="message">
    <EmptyState title={message.title} body={message.body}>
      {#snippet action()}
        {#if problem.kind === 'damaged'}
          <code class="detail">{visible(problem.detail)}</code>
        {/if}
        {#if message.copy}
          {@const what = message.copy}
          <Button
            variant="primary"
            icon="copy"
            confirmLabel="Copied"
            confirmed={copied}
            onclick={() => copy(what.text)}
          >
            {what.label}
          </Button>
        {/if}
      {/snippet}
    </EmptyState>
  </main>
</div>

<style>
  /* E10d, E10e: the banner runs the page's width under the title bar, and the message is
     centred in the height below the bar, at most 520 px wide. */
  .page-state {
    display: flex;
    flex-direction: column;
    min-block-size: 100vh;
    margin-block-end: calc(var(--space-48) * -1);
  }

  /* E10d, E10e: the bar's mark and title centred in its 56 px. */
  .page-state > :global(.title-block) {
    align-items: center;
  }

  .page-state > :global(.banner) {
    margin-inline: calc(var(--page-pad) * -1);
  }

  .message {
    display: grid;
    flex: 1;
    place-items: center;
  }

  .message :global(.empty) {
    max-inline-size: calc(var(--space-64) * 8 + var(--space-8));
  }

  .detail {
    display: block;
    max-inline-size: 100%;
    padding: var(--space-8) var(--space-12);
    border: var(--border-hairline) solid var(--rule);
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    overflow-wrap: anywhere;
  }
</style>
