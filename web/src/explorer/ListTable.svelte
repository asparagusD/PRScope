<script lang="ts">
  // One List table (handoff E05): a grid of report rows, sortable by any column, one tab stop
  // with a roving row focus, and windowed so 2,000 rows stay smooth. aria-rowcount and
  // aria-rowindex give assistive technology the true size and position of every row.
  import { tick } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import BasisChip from '$web/ui/marks/BasisChip.svelte';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import NodeMark from '$web/ui/marks/NodeMark.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { visible } from '$web/ui/text';
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import type { Column, ListRow, Sort, SortKey } from './list';

  interface Props {
    /** The table's name: "Transitive dependents". */
    label: string;
    columns: readonly Column[];
    rows: readonly ListRow[];
    sort: Sort;
    onsort: (sort: Sort) => void;
    /** The shared selection (m:path), the plot's and the inspector's. */
    selected: string | null;
    onselect: (target: string | null) => void;
  }

  let { label, columns, rows, sort, onsort, selected, onselect }: Props = $props();

  /** Rows drawn above and below the visible ones, so a fast scroll never shows a gap. */
  const OVERSCAN = 8;
  /** Drawn before the first measurement (and in jsdom, which measures nothing). */
  const FIRST_WINDOW = 40;
  const FALLBACK_ROW = 36;
  /** Up to this many rows every row is drawn, so a row may wrap (E05's whole chain); a longer
   *  table is windowed by a fixed row height, and its rows keep to one line (G7). */
  const WINDOW_FROM = 200;

  let scroller = $state<HTMLElement | null>(null);
  let scrollTop = $state(0);
  let viewport = $state(0);
  let rowHeight = $state(FALLBACK_ROW);
  let active = $state<string | null>(null);

  const visibleCount = $derived(
    viewport > 0 ? Math.ceil(viewport / rowHeight) + 2 * OVERSCAN : FIRST_WINDOW,
  );
  const windowed = $derived(rows.length > WINDOW_FROM);
  const first = $derived(windowed ? Math.max(0, Math.floor(scrollTop / rowHeight) - OVERSCAN) : 0);
  const last = $derived(windowed ? Math.min(rows.length, first + visibleCount) : rows.length);
  const shown = $derived(rows.slice(first, last));
  const indexOf = $derived(new Map(rows.map((row, i) => [row.id, i])));
  /** The row that holds the tab stop: the active one, else the selected one, else the first. */
  const tabStop = $derived.by(() => {
    if (active !== null && indexOf.has(active)) return active;
    const chosen = rows.find((row) => row.target !== null && row.target === selected);
    return chosen?.id ?? rows[0]?.id ?? null;
  });

  /** The row height is a token (--list-row-height, 44 px on coarse pointers): read, not
   *  guessed, and read again when the viewport changes. */
  const measure: Attachment<HTMLElement> = (node) => {
    scroller = node;
    const read = () => {
      const value = parseFloat(getComputedStyle(node).getPropertyValue('--list-row-height'));
      if (value > 0) rowHeight = value;
      viewport = node.clientHeight;
    };
    read();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(read);
    observer.observe(node);
    return () => observer.disconnect();
  };

  /** Brings row i into the window (under the sticky header) and focuses it. */
  function reveal(i: number, focus: boolean) {
    const row = rows[i];
    if (!row) return;
    active = row.id;
    const node = scroller;
    if (!windowed) {
      // Every row is drawn and may wrap: the row itself says where it is.
      void tick().then(() => {
        const tr = node?.querySelector<HTMLElement>(`tr[data-row="${i}"]`);
        tr?.scrollIntoView?.({ block: 'nearest' });
        if (focus) tr?.focus({ preventScroll: true });
      });
      return;
    }
    if (node) {
      const header = node.querySelector('thead')?.getBoundingClientRect().height ?? 0;
      const top = i * rowHeight;
      if (top < node.scrollTop) node.scrollTop = top;
      else if (top + rowHeight > node.scrollTop + node.clientHeight - header)
        node.scrollTop = top + rowHeight - node.clientHeight + header;
      scrollTop = node.scrollTop;
    }
    if (focus) {
      // The row exists once the window has moved and the DOM has updated.
      void tick().then(() =>
        scroller?.querySelector<HTMLElement>(`tr[data-row="${i}"]`)?.focus({ preventScroll: true }),
      );
    }
  }

  // The selection may come from the plot: show its row when this table opens.
  const revealSelected: Attachment<HTMLElement> = () => {
    const i = rows.findIndex((row) => row.target !== null && row.target === selected);
    if (i >= 0) reveal(i, false);
  };

  /** Row keys only: a key pressed on a column's sort button stays with the button. */
  function onkeydown(event: KeyboardEvent) {
    if (!(event.target instanceof HTMLElement) || !event.target.matches('tr.row')) return;
    const at = indexOf.get(tabStop ?? '') ?? 0;
    const page = Math.max(1, Math.floor(viewport / rowHeight) - 1);
    const next = {
      ArrowDown: at + 1,
      ArrowUp: at - 1,
      PageDown: at + page,
      PageUp: at - page,
      Home: 0,
      End: rows.length - 1,
    }[event.key];
    if (next !== undefined) {
      event.preventDefault();
      reveal(Math.min(rows.length - 1, Math.max(0, next)), true);
      return;
    }
    const row = rows[at];
    if ((event.key === 'Enter' || event.key === ' ') && row) {
      event.preventDefault();
      if (row.target !== null) onselect(row.target);
    } else if (event.key === 'Escape' && selected !== null) {
      event.preventDefault();
      onselect(null);
    }
  }

  function sortBy(key: SortKey) {
    const dir = sort.key === key ? (sort.dir === 'asc' ? 'desc' : 'asc') : 'asc';
    onsort({ key, dir });
  }

  const ariaSort = (key: SortKey) =>
    sort.key === key ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined;
</script>

<div
  class="scroller"
  {@attach measure}
  {@attach revealSelected}
  onscroll={(event) => (scrollTop = event.currentTarget.scrollTop)}
>
  <table
    role="grid"
    aria-label={label}
    aria-rowcount={rows.length + 1}
    aria-colcount={columns.length}
    class={{ windowed }}
    {onkeydown}
    data-columns={columns.map((c) => c.key).join(' ')}
  >
    <thead>
      <tr aria-rowindex={1}>
        {#each columns as column (column.key)}
          <th scope="col" class={['col', column.key]} aria-sort={ariaSort(column.key)}>
            <button type="button" class="sort" onclick={() => sortBy(column.key)}>
              {column.label}
              <span class="arrow" aria-hidden="true">
                {sort.key === column.key ? (sort.dir === 'asc' ? '↑' : '↓') : ''}
              </span>
            </button>
          </th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#if first > 0}
        <tr class="spacer" aria-hidden="true" style:block-size="{first * rowHeight}px">
          <td colspan={columns.length}></td>
        </tr>
      {/if}
      {#each shown as row, k (row.id)}
        {@const i = first + k}
        {@const isSelected = row.target !== null && row.target === selected}
        <tr
          class={[
            'row',
            { changed: row.changed, selected: isSelected, inert: row.target === null },
          ]}
          data-row={i}
          data-id={row.id}
          aria-rowindex={i + 2}
          aria-selected={isSelected}
          tabindex={row.id === tabStop ? 0 : -1}
          onfocus={() => (active = row.id)}
          onclick={() => {
            active = row.id;
            if (row.target !== null) onselect(row.target);
          }}
        >
          {#each columns as column (column.key)}
            <td class={['cell', column.key]}>
              {#if column.key === 'path'}
                <span class="path-row">
                  {#if row.test}<NodeMark
                      kind="test"
                      basis={row.basis}
                      changed={row.changed}
                      size={8}
                      box={12}
                    />{/if}
                  <PathLabel path={row.path} test={row.test} strong fit />
                  {#if row.test}<span class="word">test</span>{/if}
                  {#if row.changed}<span class="word changed-word">changed</span>{/if}
                </span>
              {:else if column.key === 'hops'}
                {#if row.hops === null}
                  <span aria-hidden="true">–</span><VisuallyHidden>no hop distance</VisuallyHidden>
                {:else}
                  <HopNumeral hops={row.hops} />
                {/if}
              {:else if column.key === 'basis'}
                {#if row.basis !== null}<BasisChip basis={row.basis} compact />{/if}
              {:else if column.key === 'via'}
                <span class="text" title={visible(row.via)}>{visible(row.via)}</span>
              {:else if column.key === 'origin'}
                {#if row.origin === null}
                  <span aria-hidden="true">–</span><VisuallyHidden>none</VisuallyHidden>
                {:else}
                  <PathLabel path={row.origin} fit />
                {/if}
              {:else if column.key === 'change'}
                <span class="text plain" title={row.change}>{row.change}</span>
              {:else if column.key === 'severity'}
                <span class="text plain">{row.severity ?? ''}</span>
              {/if}
            </td>
          {/each}
        </tr>
      {/each}
      {#if last < rows.length}
        <tr
          class="spacer"
          aria-hidden="true"
          style:block-size="{(rows.length - last) * rowHeight}px"
        >
          <td colspan={columns.length}></td>
        </tr>
      {/if}
    </tbody>
  </table>
</div>

<style>
  .scroller {
    position: relative;
    max-block-size: var(--list-max-height);
    overflow: auto;
    overscroll-behavior: contain;
    border-block-start: var(--border-hairline) solid var(--rule);
    container-type: inline-size;
  }

  /* Below this the columns would cut paths to their floor: the table scrolls inside its own
     frame instead, so the page never scrolls sideways. */
  table {
    inline-size: 100%;
    min-inline-size: var(--list-min-width);
    border-collapse: collapse;
    table-layout: fixed;
  }

  thead th {
    position: sticky;
    inset-block-start: 0;
    z-index: 1;
    padding: 0 var(--space-8);
    border-block-end: var(--border-hairline) solid var(--border-strong-color);
    background: var(--surface);
    text-align: start;
    font-weight: var(--weight-regular);
  }

  .sort {
    display: inline-flex;
    align-items: center;
    gap: var(--space-4);
    block-size: var(--list-row-height);
    padding: 0;
    border: 0;
    background: none;
    color: var(--text-secondary);
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    cursor: pointer;
    transition: color var(--duration-hover) var(--easing-hover);
  }

  th[aria-sort] .sort {
    color: var(--text);
    font-weight: var(--weight-medium);
  }

  @media (hover: hover) and (pointer: fine) {
    .sort:hover {
      color: var(--text);
    }
  }

  .sort:active {
    color: var(--text);
  }

  .arrow {
    display: inline-block;
    min-inline-size: 1ch;
    font-family: var(--font-data);
  }

  /* Column widths: the path and the why share what the fixed columns leave. */
  .col.path {
    inline-size: 40%;
  }

  /* Tests: a whole test path, and the relation's path on one line under "imports" (E07). */
  @container (min-width: 600px) {
    [aria-label='Tests'] .col.path {
      inline-size: 46%;
    }
  }

  /* Changed files: two columns, and the file's is the wide one. */
  [data-columns='path change'] .col.path {
    inline-size: 60%;
  }

  .col.hops {
    inline-size: var(--table-hops-width);
  }

  .col.hops,
  .cell.hops {
    text-align: end;
  }

  .col.basis {
    inline-size: var(--table-basis-width);
  }

  .col.origin {
    inline-size: 20%;
  }

  .col.severity {
    inline-size: var(--table-basis-width);
  }

  /* Under 600 px of list the table drops its 600 px floor, so it fits without scrolling
     sideways (the 1024 column is about 576 px, G7). */
  @container (max-width: 599px) {
    table {
      min-inline-size: 0;
    }

    .col.path {
      inline-size: auto;
    }

    /* The 1024 column (576 px): the path and the chain share it evenly, so a chain's
       "file.py:23" stays whole; the tests' relation goes, as on a phone (the Related tests
       panel groups by it), so a test's name is whole. */
    [aria-label='Tests'] .col.via,
    [aria-label='Tests'] .cell.via {
      display: none;
    }
  }

  /* A phone-wide list (handoff E10f: one line per module): the path, its hops and its basis
     fit the screen; Via and Origin go, and the inspector gives the why on selection
     (C12.8, CRITIQUE-2 #10). Under 480 px, so the 1024 column keeps E05's four columns (G7). */
  @container (max-width: 479px) {
    .col.via,
    .cell.via,
    .col.origin,
    .cell.origin {
      display: none;
    }
  }

  .row {
    block-size: var(--list-row-height);
    /* Under the sticky header when scrolled to. */
    scroll-margin-block-start: var(--list-row-height);
    background: transparent;
    cursor: pointer;
    transition: background-color var(--duration-hover) var(--easing-hover);
  }

  .row.inert {
    cursor: default;
  }

  .cell {
    overflow: hidden;
    padding: 0 var(--space-8);
    border-block-end: var(--border-hairline) solid var(--rule);
    white-space: nowrap;
    vertical-align: middle;
  }

  .path-row {
    display: flex;
    align-items: baseline;
    gap: var(--space-4);
    min-inline-size: 0;
  }

  .path-row :global(.path-label) {
    flex: 0 1 auto;
    min-inline-size: 0;
  }

  .cell :global(.path-label) {
    display: block;
    min-inline-size: 0;
  }

  .word {
    flex: none;
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .changed-word {
    color: var(--pull-request);
  }

  /* The Tests table (told by its name, list.ts TAB_LABEL): its column's heading is the word
     every test carries elsewhere, so the rows do not repeat it (E07). */
  [aria-label='Tests'] .word:not(.changed-word) {
    display: none;
  }

  .text {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  /* The chain and the test relation wrap whole, as E05's "Why it is here" (G7); a windowed table
     keeps one line per row and the whole chain in the title. */
  table:not(.windowed) .cell.via {
    white-space: normal;
  }

  table:not(.windowed) .cell.via .text {
    padding-block: var(--space-4);
    overflow-wrap: break-word;
  }

  /* A finding's title wraps rather than end in an ellipsis (G7 round 13, the phone). */
  table:not(.windowed) .cell.change {
    white-space: normal;
  }

  .text.plain {
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    color: var(--text);
  }

  .changed {
    background: var(--pull-request-wash);
  }

  @media (hover: hover) and (pointer: fine) {
    .row:hover:not(.selected, .inert) {
      background: var(--row-hover-fill);
    }
  }

  .row:active:not(.selected, .inert) {
    background: var(--row-press-fill);
  }

  .selected {
    background: var(--row-selected-fill);
  }

  /* Not by fill alone: an ink rule on the leading edge, as the tab indicator (ADR-0042). */
  .selected .cell:first-child {
    box-shadow: inset var(--row-selected-rule-width) 0 0 var(--row-selected-rule);
  }

  .row:focus-visible {
    outline-offset: calc(-1 * var(--focus-width));
  }

  .spacer td {
    padding: 0;
    border: 0;
  }

  @media (pointer: coarse) {
    .scroller {
      --list-row-height: var(--control-height-touch);
    }
  }

  @media (forced-colors: active) {
    .selected .cell {
      border-block: var(--border-strong) solid Highlight;
    }
  }
</style>
