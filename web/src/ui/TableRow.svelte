<script lang="ts">
  import BasisChip from './marks/BasisChip.svelte';
  import { requireBasis, type Basis } from './marks/basis';
  import HopNumeral from './marks/HopNumeral.svelte';
  import NodeMark from './marks/NodeMark.svelte';
  import PathLabel from './marks/PathLabel.svelte';

  interface Props {
    /** The module's path; text only. */
    path: string;
    test?: boolean;
    hops: number;
    basis: Basis;
    /** The import that links it: the importing file and line ("via model/report.py:21"). */
    via?: { path: string; line: number };
    /** Changed in this pull request: the magenta wash (C01 "Table row / changed"). */
    changed?: boolean;
    /** Only inside a role="grid" table, where aria-selected is allowed. */
    selected?: boolean;
    /** Selecting makes the row a control: focusable, with Enter and Space. */
    onselect?: () => void;
    /** Roving focus belongs to the table; a selectable row defaults to 0. */
    tabindex?: 0 | -1;
  }

  let {
    path,
    test = false,
    hops,
    basis,
    via,
    changed = false,
    selected = false,
    onselect,
    tabindex,
  }: Props = $props();

  const checked = $derived(requireBasis(basis, 'TableRow'));
  const selectable = $derived(onselect !== undefined);

  function onkeydown(event: KeyboardEvent) {
    if (event.target !== event.currentTarget) return;
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    onselect?.();
  }
</script>

<tr
  class={['row', { changed, selected, selectable }]}
  data-basis={checked}
  aria-selected={selectable ? selected : undefined}
  tabindex={selectable ? (tabindex ?? 0) : undefined}
  onclick={onselect}
  onkeydown={selectable ? onkeydown : undefined}
>
  <td class="path">
    <span class="path-row">
      <!-- Slant never travels alone: a test row also has the test square and the word. -->
      {#if test}<NodeMark kind="test" basis={checked} size={8} box={12} />{/if}
      <PathLabel {path} {test} strong fit />
      {#if test}<span class="kind">test</span>{/if}
      <!-- Magenta never alone: the wash also has its word (CRITIQUE-1 finding 7). -->
      {#if changed}<span class="changed-word">changed</span>{/if}
    </span>
  </td>
  <td class="hops"><HopNumeral {hops} /></td>
  <td class="basis"><BasisChip basis={checked} compact /></td>
  <td class="via">
    {#if via}<span class="via-row">
        <span class="via-word">via</span><PathLabel path="{via.path}:{via.line}" fit />
      </span>{/if}
  </td>
</tr>

<style>
  .row {
    background: transparent;
    transition: background-color var(--duration-hover) var(--easing-hover);
  }

  td {
    padding: var(--table-cell-pad-block) var(--space-8);
    border-block-end: var(--border-hairline) solid var(--rule);
    vertical-align: top;
  }

  /* Half the table goes to the path; max-inline-size: 0 lets the cell narrow below its
     text so the label can fit itself instead of widening the table. */
  .path {
    inline-size: 50%;
    max-inline-size: 0;
  }

  .hops {
    inline-size: var(--table-hops-width);
    text-align: end;
  }

  .basis {
    inline-size: var(--table-basis-width);
  }

  .via {
    inline-size: 50%;
    max-inline-size: 0;
  }

  .via-row {
    display: flex;
    gap: var(--space-4);
    min-inline-size: 0;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  .via-row :global(.path-label) {
    flex: 1;
    min-inline-size: 0;
  }

  .via-word {
    flex: none;
  }

  .path-row {
    display: flex;
    align-items: baseline;
    gap: var(--space-4);
    min-inline-size: 0;
  }

  .kind,
  .changed-word {
    flex: none;
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .changed-word {
    color: var(--pull-request);
  }

  .changed {
    background: var(--pull-request-wash);
  }

  .selectable {
    cursor: pointer;
  }

  @media (hover: hover) and (pointer: fine) {
    .selectable:hover:not(.selected) {
      background: var(--row-hover-fill);
    }
  }

  .selectable:active:not(.selected) {
    background: var(--row-press-fill);
  }

  .selected {
    background: var(--row-selected-fill);
  }

  /* Not by fill alone: an ink rule on the leading edge, as the tab indicator (ADR-0042). */
  .selected td:first-child {
    box-shadow: inset var(--row-selected-rule-width) 0 0 var(--row-selected-rule);
  }

  .row:focus-visible {
    outline-offset: calc(-1 * var(--focus-width));
  }

  @media (forced-colors: active) {
    .selected td {
      border-block: var(--border-strong) solid Highlight;
    }
  }
</style>
