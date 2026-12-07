<script lang="ts" module>
  export interface Tab {
    id: string;
    label: string;
    /** A count beside the label; zero stays visible. */
    count?: number;
    /** The unfiltered total: when it differs from count, the tab reads "9 of 14". */
    total?: number;
    disabled?: boolean;
    /** Its panel is still being prepared. */
    loading?: boolean;
  }
</script>

<script lang="ts">
  import type { Snippet } from 'svelte';
  import Spinner from './Spinner.svelte';

  interface Props {
    /** The tab list's name, e.g. "Impact" or "Dependents". */
    label: string;
    tabs: Tab[];
    value: string;
    panel: Snippet<[Tab]>;
    onchange?: (id: string) => void;
  }

  let { label, tabs, value = $bindable(), panel, onchange }: Props = $props();

  const base = $props.id();
  const enabled = $derived(tabs.filter((tab) => !tab.disabled));

  function select(id: string) {
    if (id === value) return;
    value = id;
    onchange?.(id);
  }

  /** APG tabs, automatic activation: arrows wrap, Home and End jump; disabled tabs are skipped. */
  function onkeydown(event: KeyboardEvent & { currentTarget: EventTarget & HTMLElement }) {
    const at = enabled.findIndex((tab) => tab.id === value);
    const last = enabled.length - 1;
    const next = {
      ArrowRight: at >= last ? 0 : at + 1,
      ArrowLeft: at <= 0 ? last : at - 1,
      Home: 0,
      End: last,
    }[event.key];
    const target = next === undefined ? undefined : enabled[next];
    if (!target) return;
    event.preventDefault();
    select(target.id);
    event.currentTarget
      .querySelector<HTMLElement>(`#${CSS.escape(`${base}-tab-${target.id}`)}`)
      ?.focus();
  }
</script>

<div class="tabs">
  <div class="list" role="tablist" aria-label={label} tabindex="-1" {onkeydown}>
    {#each tabs as tab (tab.id)}
      {@const selected = tab.id === value}
      <button
        type="button"
        role="tab"
        class="tab"
        id="{base}-tab-{tab.id}"
        aria-selected={selected}
        aria-controls="{base}-panel-{tab.id}"
        aria-busy={tab.loading || undefined}
        tabindex={selected ? 0 : -1}
        disabled={tab.disabled}
        onclick={() => select(tab.id)}
      >
        {#if tab.loading}<Spinner />{/if}
        {tab.label}
        {#if tab.count !== undefined}<span class="count">
            {tab.total !== undefined && tab.total !== tab.count
              ? `${tab.count} of ${tab.total}`
              : tab.count}
          </span>{/if}
      </button>
    {/each}
  </div>
  {#each tabs as tab (tab.id)}
    <div
      class="panel"
      role="tabpanel"
      id="{base}-panel-{tab.id}"
      aria-labelledby="{base}-tab-{tab.id}"
      tabindex="0"
      hidden={tab.id !== value}
    >
      {#if tab.id === value}{@render panel(tab)}{/if}
    </div>
  {/each}
</div>

<style>
  .list {
    display: flex;
    gap: var(--tab-gap);
    border-block-end: var(--border-hairline) solid var(--rule);
    overflow-x: auto;
    scrollbar-width: none;
    /* A scroll cue, as the lab's States table (CRITIQUE-1 #24): an ink shade at an edge with
       more tabs beyond it; the ground-coloured covers scroll with the tabs and hide the shade at
       either end, so a strip that fits shows none (C12.8, CRITIQUE-2 #10). */
    background:
      linear-gradient(to right, var(--surface), var(--surface)) left / var(--space-24) 100%
        no-repeat local,
      linear-gradient(to left, var(--surface), var(--surface)) right / var(--space-24) 100%
        no-repeat local,
      linear-gradient(to right, var(--mark-dimmed), transparent) left / var(--space-8) 100%
        no-repeat scroll,
      linear-gradient(to left, var(--mark-dimmed), transparent) right / var(--space-8) 100%
        no-repeat scroll;
    /* Gives back the tabs' ring padding below, so the first label keeps the column edge. */
    margin-inline: calc(-1 * (var(--focus-width) + var(--focus-offset)));
  }

  .list:focus {
    outline: none;
  }

  .tab {
    display: inline-flex;
    align-items: center;
    gap: var(--space-4);
    flex: none;
    padding: var(--space-8) 0 var(--control-gap);
    /* Room for the inset focus ring plus its usual gap, so it never sits on the label
       (CRITIQUE-1 finding 25). */
    padding-inline: calc(var(--focus-width) + var(--focus-offset));
    margin-block-end: calc(-1 * var(--border-hairline));
    border: 0;
    border-block-end: var(--tab-indicator) solid transparent;
    background: none;
    color: var(--text-secondary);
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    font-weight: var(--weight-medium);
    white-space: nowrap;
    cursor: pointer;
    transition:
      transform var(--duration-press-release) var(--easing-press),
      border-color var(--duration-hover) var(--easing-hover),
      color var(--duration-hover) var(--easing-hover);
  }

  .tab[aria-selected='true'] {
    border-block-end-color: var(--border-strong-color);
    color: var(--text);
    font-weight: var(--weight-semibold);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  @media (hover: hover) and (pointer: fine) {
    .tab[aria-selected='false']:hover:enabled {
      border-block-end-color: var(--mark-dimmed);
      color: var(--text);
    }
  }

  .tab:active:enabled:not([aria-busy], :focus-visible) {
    transition-duration: var(--duration-press), var(--duration-hover), var(--duration-hover);
    transform: scale(var(--press-scale));
  }

  /* Unselected tabs are already secondary ink: a disabled one drops to the disabled ink. */
  .tab:disabled,
  .tab:disabled .count {
    color: var(--text-disabled);
    cursor: not-allowed;
  }

  .tab[aria-busy='true'] {
    cursor: progress;
  }

  /* The outline would be cut by the scrolling list; draw it inside the tab. */
  .tab:focus-visible {
    outline-offset: calc(-1 * var(--focus-width));
  }

  .panel:focus-visible {
    outline-offset: calc(-1 * var(--focus-width));
  }

  @media (forced-colors: active) {
    .tab {
      border-block-end-color: Canvas;
    }

    .tab[aria-selected='true'] {
      border-block-end-color: Highlight;
    }
  }

  @media (pointer: coarse) {
    .tab {
      min-block-size: var(--control-height-touch);
    }
  }
</style>
