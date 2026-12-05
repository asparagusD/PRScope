<script lang="ts">
  import type { Snippet } from 'svelte';
  import { visible } from './text';

  interface Props {
    /** What is true, plainly: "No Python source changed". */
    title: string;
    /** One sentence of why, from the report. */
    body: string;
    level?: 2 | 3;
    action?: Snippet;
  }

  let { title, body, level = 2, action }: Props = $props();
</script>

<!-- An empty sheet, ink only: no illustration and no magenta (CD1.4). -->
<div class="empty">
  <svg class="sheet" viewBox="0 0 72 72" aria-hidden="true" focusable="false">
    <rect class="outer" x="0.75" y="0.75" width="70.5" height="70.5" />
    <rect class="inner" x="5" y="5" width="62" height="62" />
  </svg>
  <svelte:element this={`h${level}`} class="title">{title}</svelte:element>
  <p class="body">{visible(body)}</p>
  {#if action}{@render action()}{/if}
</div>

<style>
  .empty {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-12);
    max-inline-size: calc(var(--space-96) * 4 + var(--space-24));
  }

  .sheet {
    inline-size: var(--empty-mark);
    block-size: var(--empty-mark);
    fill: none;
    stroke: var(--mark);
  }

  .outer {
    stroke-width: var(--border-strong);
  }

  .inner {
    stroke-width: var(--border-neatline-inner);
  }

  .title {
    margin: 0;
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
    font-weight: var(--weight-semibold);
  }

  .body {
    margin: 0;
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    color: var(--text-body);
    overflow-wrap: anywhere;
  }
</style>
