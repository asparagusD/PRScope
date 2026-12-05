<script lang="ts">
  import type { Snippet } from 'svelte';
  import { visible } from './text';

  interface Props {
    /** "Change 50edf97 … 3541022"; from the report, so text only. */
    title: string;
    /** Repository, commits, module count, versions; joined by middots. Never truncated. */
    meta?: string[];
    /** Controls at the end, e.g. the Day · Night segmented control. */
    actions?: Snippet;
    /** The title's heading level: 1 in the explorer; lower where the block sits inside a page
     *  that has its own h1 (the lab, an embedding page; CRITIQUE-1 finding 22). */
    level?: 1 | 2 | 3 | 4 | 5 | 6;
  }

  let { title, meta = [], actions, level = 1 }: Props = $props();
  const tag = $derived(`h${level}`);

  const shown = $derived(visible(title.trim()));
</script>

<header class="title-block">
  <!-- The mark: a course line inside the double neatline, ink only (CD1.3). -->
  <svg class="mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <rect class="frame" x="0.75" y="0.75" width="22.5" height="22.5" />
    <path class="leg" d="M7 17L11.5 11.5L17.5 7" />
    <circle class="stop" cx="11.5" cy="11.5" r="1.9" />
    <circle class="stop" cx="17.5" cy="7" r="1.9" />
    <circle class="origin" cx="7" cy="17" r="2.6" />
  </svg>
  <div class="text">
    {#if shown}
      <svelte:element this={tag} class="title" dir="ltr" title={shown}>
        <bdi dir="ltr">{shown}</bdi>
      </svelte:element>
    {:else}
      <svelte:element this={tag} class="title untitled">Untitled change</svelte:element>
    {/if}
    {#if meta.length > 0}
      <p class="meta">
        {#each meta as item, i (i)}<span><bdi dir="ltr">{visible(item)}</bdi></span>{/each}
      </p>
    {/if}
  </div>
  {#if actions}<div class="actions">{@render actions()}</div>{/if}
</header>

<style>
  /* Top-aligned: a wrapped title or metadata never leaves the mark floating mid-block. */
  .title-block {
    display: flex;
    align-items: flex-start;
    gap: var(--title-block-gap);
    min-block-size: var(--title-block-height);
    padding: var(--space-8) var(--banner-pad-inline);
    border-block-end: var(--border-ink) solid var(--border-strong-color);
  }

  .mark {
    flex: none;
    margin-block-start: var(--space-2);
    inline-size: var(--title-block-mark);
    block-size: var(--title-block-mark);
    fill: none;
    stroke: var(--mark);
    stroke-width: var(--border-strong);
  }

  .stop {
    fill: var(--surface);
    stroke-width: var(--icon-stroke);
  }

  .origin {
    fill: var(--mark);
    stroke: none;
  }

  .text {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    flex: 1;
    min-inline-size: 0;
  }

  /* Two lines at most; the full title stays in the title attribute and the accessible name. */
  .title {
    display: -webkit-box;
    margin: 0;
    overflow: hidden;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    font-size: var(--title-size);
    line-height: var(--title-line);
    font-weight: var(--weight-semibold);
    overflow-wrap: anywhere;
  }

  .untitled {
    color: var(--text-secondary);
  }

  .meta {
    display: flex;
    flex-wrap: wrap;
    column-gap: var(--space-4);
    margin: 0;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
  }

  .meta span {
    overflow-wrap: anywhere;
    min-inline-size: 0;
  }

  /* The middot trails its item, so a wrapped line never starts with a separator. */
  .meta span:not(:last-child)::after {
    content: '\00a0\00b7';
  }

  .actions {
    display: flex;
    align-items: center;
    align-self: center;
    gap: var(--space-8);
    flex: none;
  }

  @media (max-width: 767px) {
    .title-block {
      flex-wrap: wrap;
      padding-inline: var(--space-16);
    }

    .actions {
      inline-size: 100%;
    }
  }
</style>
