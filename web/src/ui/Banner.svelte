<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon from './Icon.svelte';

  interface Props {
    /** info: a fact about this page; warning: something the analysis could not do. */
    tone?: 'info' | 'warning';
    children: Snippet;
    /** An optional control at the end, e.g. a link to the newer run. */
    action?: Snippet;
  }

  let { tone = 'info', children, action }: Props = $props();

  // Words, not only the icon, tell the two apart (CRITIQUE-1 finding 19).
  const LEAD = { info: 'Note', warning: 'Warning' } as const;
</script>

<!-- Claims only what the page itself knows (C01 note, CD1.4). Colour plays no part. -->
<div class={['banner', tone]} role="status">
  <Icon name={tone} />
  <span class="text"><strong class="lead">{LEAD[tone]}:</strong> {@render children()}</span>
  {#if action}<span class="action">{@render action()}</span>{/if}
</div>

<style>
  .banner {
    display: flex;
    align-items: flex-start;
    gap: var(--toast-gap);
    padding: var(--banner-pad-block) var(--banner-pad-inline);
    border-block-end: var(--border-hairline) solid var(--border-strong-color);
    background: var(--surface-raised);
    color: var(--text);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
  }

  .banner :global(.icon) {
    margin-block-start: var(--space-2);
  }

  .warning {
    border-block-end-width: var(--border-strong);
  }

  .lead {
    font-weight: var(--weight-semibold);
  }

  .text {
    flex: 1;
    min-inline-size: 0;
    overflow-wrap: anywhere;
  }

  .action {
    flex: none;
  }

  @media (max-width: 767px) {
    .banner {
      padding-inline: var(--space-16);
    }
  }
</style>
