<script lang="ts">
  import Icon from './Icon.svelte';
  import PathLabel from './marks/PathLabel.svelte';
  import VisuallyHidden from './VisuallyHidden.svelte';

  interface Props {
    /** A package or module path; text only. */
    label: string;
    /** Depth in the tree, from 1. */
    level: number;
    /** Modules under it; zero stays visible. */
    count?: number;
    /** Changed modules under it, in magenta; omitted when there are none. */
    changed?: number;
    /** undefined for a leaf; true or false for a package. */
    expanded?: boolean;
    selected?: boolean;
    test?: boolean;
    /** Roving focus belongs to the tree: one row at 0, the rest at -1. */
    tabindex?: 0 | -1;
    onselect?: () => void;
    ontoggle?: (expanded: boolean) => void;
  }

  let {
    label,
    level,
    count,
    changed = 0,
    expanded,
    selected = false,
    test = false,
    tabindex = -1,
    onselect,
    ontoggle,
  }: Props = $props();

  const branch = $derived(expanded !== undefined);

  /** APG tree: Enter and Space select; Right opens, Left closes; Up and Down are the tree's. */
  function onkeydown(event: KeyboardEvent) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onselect?.();
    } else if (event.key === 'ArrowRight' && branch && !expanded) {
      event.preventDefault();
      ontoggle?.(true);
    } else if (event.key === 'ArrowLeft' && branch && expanded) {
      event.preventDefault();
      ontoggle?.(false);
    }
  }

  function onclick() {
    if (branch) ontoggle?.(!expanded);
    onselect?.();
  }
</script>

<div
  class={['tree-row', { selected }]}
  role="treeitem"
  aria-level={level}
  aria-expanded={expanded}
  aria-selected={selected}
  {tabindex}
  style:--depth={level - 1}
  {onclick}
  {onkeydown}
>
  <span class="chevron">
    {#if branch}<Icon name={expanded ? 'chevron-down' : 'chevron-right'} size={14} />{/if}
  </span>
  <!-- A flex child itself, so the fitted label measures the row's free space, not its own
       shrunken width (G7 round 11: "prs…/" in a 382 px row). -->
  <PathLabel path={label} {test} strong={branch} fit />
  <!-- Slant never travels alone. The list has no basis to draw a square with, so the word. -->
  {#if test}<span class="kind">test</span>{/if}
  <!-- "4 · 1 changed", never "4 1 changed" (read as 41); the unit is spoken, not shown. -->
  {#if count !== undefined}<span class="count">
      {count}
      <VisuallyHidden>modules</VisuallyHidden>
    </span>{/if}
  {#if count !== undefined && changed > 0}<span class="sep" aria-hidden="true">·</span>{/if}
  {#if changed > 0}<span class="changed">{changed} changed</span>{/if}
</div>

<style>
  .tree-row {
    display: flex;
    align-items: center;
    gap: var(--control-gap);
    min-block-size: var(--tree-row-height);
    padding-inline: calc(var(--space-8) + var(--depth) * var(--tree-indent)) var(--space-8);
    background: transparent;
    font-size: var(--type-small-size);
    cursor: pointer;
    transition: background-color var(--duration-hover) var(--easing-hover);
  }

  .chevron {
    display: inline-flex;
    flex: none;
    inline-size: var(--control-icon-small);
    color: var(--text-secondary);
  }

  .tree-row :global(.path-label) {
    flex: 0 1 auto;
    min-inline-size: 0;
  }

  .count,
  .sep,
  .changed {
    flex: none;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-variant-numeric: var(--numeric-data);
    color: var(--text-secondary);
  }

  .changed {
    color: var(--pull-request);
  }

  .kind {
    flex: none;
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  @media (hover: hover) and (pointer: fine) {
    .tree-row:hover:not(.selected) {
      background: var(--row-hover-fill);
    }
  }

  .tree-row:active:not(.selected) {
    background: var(--row-press-fill);
  }

  .selected {
    background: var(--row-selected-fill);
    /* Not by fill alone: an ink rule on the leading edge, as the tab indicator (ADR-0042). */
    box-shadow: inset var(--row-selected-rule-width) 0 0 var(--row-selected-rule);
  }

  .tree-row:focus-visible {
    outline-offset: calc(-1 * var(--focus-width));
  }

  @media (pointer: coarse) {
    .tree-row {
      min-block-size: var(--control-height-touch);
    }
  }

  @media (forced-colors: active) {
    .selected {
      outline: var(--border-strong) solid Highlight;
      outline-offset: calc(-1 * var(--border-strong));
    }
  }
</style>
