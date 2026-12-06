<script lang="ts">
  // The List view (handoff E05): the plot's full equivalent, not a fallback. Five tables of
  // the same report records, filtered by the same chips and search, sharing the selection.
  import Button from '$web/ui/Button.svelte';
  import EmptyState from '$web/ui/EmptyState.svelte';
  import Tabs from '$web/ui/Tabs.svelte';
  import type { View } from './data/view';
  import ListTable from './ListTable.svelte';
  import {
    allRows,
    COLUMNS,
    DEFAULT_SORT,
    LIST_TABS,
    passes,
    rowsFor,
    TAB_LABEL,
    tabCounts,
    type Filters,
    type ListTab,
    type Sort,
  } from './list';

  interface Props {
    view: View;
    filters: Filters;
    tab: ListTab;
    /** Null: the tab's default order. */
    sort: Sort | null;
    selected: string | null;
    ontab: (tab: ListTab) => void;
    onsort: (sort: Sort) => void;
    onselect: (target: string | null) => void;
    /** Turns every chip back on and clears the search. */
    onclearfilters: () => void;
    /** The phone (E10f): show this many rows, then "Show all"; the page scrolls, not a box. */
    preview?: number;
  }

  let {
    view,
    filters,
    tab,
    sort,
    selected,
    ontab,
    onsort,
    onselect,
    onclearfilters,
    preview,
  }: Props = $props();

  const NOUN: Readonly<Record<ListTab, string>> = {
    changed: 'changed files',
    direct: 'direct dependents',
    transitive: 'transitive dependents',
    tests: 'related tests',
    findings: 'findings',
  };
  /** The table "Show all" opened; another tab starts short again. */
  let opened = $state<ListTab | null>(null);

  const counts = $derived(tabCounts(view, filters));
  const order = $derived(sort ?? DEFAULT_SORT[tab]);
  const rows = $derived(rowsFor(view, tab, filters, order));
  // Short only while the selection is among the first rows, so a selection is never hidden.
  const short = $derived(
    preview !== undefined &&
      opened !== tab &&
      rows.length > preview &&
      !rows.slice(preview).some((row) => row.target !== null && row.target === selected),
  );
  const tabs = $derived(
    LIST_TABS.map((id) => ({
      id,
      label: TAB_LABEL[id],
      count: counts[id].shown,
      total: counts[id].total,
    })),
  );

  const WHAT: Readonly<Record<ListTab, string>> = {
    changed: 'Files changed in this pull request',
    direct: 'Direct dependents: files that import a changed file',
    transitive: 'Transitive dependents: files that reach a changed file through others',
    tests: 'Related tests: test files connected to the change by imports or by name',
    findings: 'Findings about the change',
  };
  const NONE: Readonly<Record<ListTab, { title: string; body: string }>> = {
    changed: { title: 'No changed files', body: 'This pull request changes no files.' },
    direct: {
      title: 'No direct dependents',
      body: 'No analysed file imports a changed file.',
    },
    transitive: {
      title: 'No transitive dependents',
      body: 'Nothing reaches the change through another file.',
    },
    tests: {
      title: 'No related tests',
      body: 'No test file imports the change or matches it by name.',
    },
    findings: {
      title: 'No findings',
      body: 'Findings flag unusual things, such as an import that no longer resolves; this change has none.',
    },
  };

  const caption = $derived.by(() => {
    const column = COLUMNS[tab].find((c) => c.key === order.key)?.label.toLowerCase() ?? '';
    const numeric = COLUMNS[tab].find((c) => c.key === order.key)?.numeric ?? false;
    const way = numeric
      ? order.dir === 'asc'
        ? 'nearest first'
        : 'farthest first'
      : order.dir === 'asc'
        ? 'A to Z'
        : 'Z to A';
    return `${WHAT[tab]}, sorted by ${column}, ${way}.`;
  });

  /** A designed state for a table the filters emptied: what hides the rows, and how many. */
  const hiddenBy = $derived.by(() => {
    const total = allRows(view)[tab].length;
    const rowsWord = `${total} ${total === 1 ? 'row' : 'rows'}`;
    const query = filters.query.trim();
    // The filters share the blame only when some row matches the search and they hide it: Show
    // tests off hides nothing in the Changed or Tests table (E05).
    const open: Filters = { ...filters, hidden: new Set(), tests: true };
    const filtered = allRows(view)[tab].some((row) => passes(row, tab, open));
    const quoted = `“${query}”`;
    const body =
      query !== '' && filtered
        ? `The search ${quoted} and the filters hide all ${rowsWord} of this table.`
        : query !== ''
          ? `No path in this table contains ${quoted}; it holds ${rowsWord}.`
          : `The filters hide all ${rowsWord} of this table.`;
    return { total, body };
  });
</script>

<section class={['list', { phone: preview !== undefined }]} aria-label="List">
  <p class="lede">The same data as the plot, as tables. Every module is named.</p>
  <Tabs label="Tables" {tabs} value={tab} onchange={(id) => ontab(id as ListTab)}>
    {#snippet panel()}
      <p class="caption">{caption}</p>
      {#if rows.length > 0}
        <ListTable
          label={TAB_LABEL[tab]}
          columns={COLUMNS[tab]}
          rows={short ? rows.slice(0, preview) : rows}
          sort={order}
          {onsort}
          {selected}
          {onselect}
        />
        {#if short}
          <Button variant="ghost" onclick={() => (opened = tab)}>
            Show all {rows.length}
            {NOUN[tab]}
          </Button>
        {/if}
      {:else if hiddenBy.total === 0}
        <EmptyState title={NONE[tab].title} body={NONE[tab].body} level={3} />
      {:else}
        <EmptyState title="No rows match" body={hiddenBy.body} level={3}>
          {#snippet action()}
            <Button variant="secondary" onclick={onclearfilters}>Clear search and filters</Button>
          {/snippet}
        </EmptyState>
      {/if}
    {/snippet}
  </Tabs>
</section>

<style>
  /* The phone scrolls the page, not a box inside it (E10f); a windowed table keeps its box. */
  .phone :global(.scroller:has(> table:not(.windowed))) {
    max-block-size: none;
  }

  .list {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-8);
    min-inline-size: 0;
  }

  /* A sentence, so the lettering face; mono is for data (C12.8, CRITIQUE-2 #17). */
  .lede {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-secondary);
  }

  .caption {
    margin: var(--space-8) 0;
    font-size: var(--type-small-size);
    color: var(--text-secondary);
  }
</style>
