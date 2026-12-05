<script lang="ts">
  // The explorer's working surface (handoff E01–E05): the toolbar, the Plot or the List, and
  // the inspector beside them. One state drives both views: the filters, the search and the
  // selection, kept in the URL fragment so a link can be shared. Nothing goes to storage.
  import type { Attachment } from 'svelte/attachments';
  import { layoutPlot } from '$web/plot/layout';
  import Plot from '$web/plot/Plot.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import FilterChip from '$web/ui/FilterChip.svelte';
  import { BASES, type Basis } from '$web/ui/marks/basis';
  import SearchField from '$web/ui/SearchField.svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import type { View } from './data/view';
  import { courseFor, inspect } from './inspect';
  import Inspector from './Inspector.svelte';
  import {
    basisCounts,
    LIST_TABS,
    plotInputFor,
    allRows,
    passes,
    testCount,
    type Filters,
    type ListTab,
    type Sort,
  } from './list';
  import ListView from './ListView.svelte';
  import { parseFragment, toFragment, type ExplorerState, type ExplorerView } from './state';

  interface Props {
    view: View;
    /** Keep the state in location.hash (the explorer page); off where the host owns the URL. */
    fragment?: boolean;
  }

  let { view, fragment = true }: Props = $props();

  /** The plot is laid out at the width it is drawn, never scaled (C10.3 caller's duty). */
  const LARGEST = 720;

  const initial = (): ExplorerState =>
    parseFragment(fragment && typeof location !== 'undefined' ? location.hash : '', view);
  const start = initial();
  let mode = $state<ExplorerView>(start.view);
  let tab = $state<ListTab>(start.tab);
  let sort = $state<Sort | null>(start.sort);
  let hidden = $state<ReadonlySet<Basis>>(start.hidden);
  let tests = $state(start.tests);
  let query = $state(start.query);
  let selected = $state<string | null>(start.selected);
  let width = $state(0);

  const filters = $derived<Filters>({ hidden, tests, query });
  const current = $derived<ExplorerState>({
    view: mode,
    tab,
    sort,
    hidden,
    tests,
    query,
    selected,
  });
  const size = $derived(width > 0 ? Math.min(width, LARGEST) : LARGEST);
  const layout = $derived(layoutPlot(plotInputFor(view, filters), { size, includeTests: tests }));
  const inspection = $derived(selected ? inspect(view, selected) : null);
  const course = $derived(selected ? courseFor(view, layout, selected) : []);
  const chips = $derived(basisCounts(view, filters));
  const testTotal = $derived(testCount(view, filters));

  /** Writes the state into the fragment without adding history entries. */
  const syncFragment: Attachment = () => {
    if (!fragment) return;
    const next = toFragment(current);
    if (next === location.hash || (next === '' && location.hash === '')) return;
    history.replaceState(history.state, '', `${location.pathname}${location.search}${next}`);
  };

  /** A link pasted or edited by hand: read it again, as untrusted as the first one. */
  function onhashchange() {
    if (!fragment || location.hash === toFragment(current)) return;
    const next = initial();
    mode = next.view;
    tab = next.tab;
    sort = next.sort;
    hidden = next.hidden;
    tests = next.tests;
    query = next.query;
    selected = next.selected;
  }

  /** A filter that hides the selected row clears the selection rather than keep a hidden one. */
  function keepSelection(next: Filters) {
    if (selected === null) return;
    const rows = allRows(view);
    const still = LIST_TABS.some((t) =>
      rows[t].some((row) => row.target === selected && passes(row, t, next)),
    );
    if (!still) selected = null;
  }

  function toggleBasis(basis: Basis, shown: boolean) {
    // Replaced, never mutated: the state holds a new read-only set each time.
    const next: ReadonlySet<Basis> = new Set(
      shown ? [...hidden].filter((b) => b !== basis) : [...hidden, basis],
    );
    hidden = next;
    keepSelection({ hidden: next, tests, query });
  }

  function setTests(shown: boolean) {
    tests = shown;
    keepSelection({ hidden, tests: shown, query });
  }

  function clearFilters() {
    hidden = new Set();
    tests = true;
    query = '';
  }
</script>

<svelte:window {onhashchange} />

<div class="explorer" {@attach syncFragment}>
  <div class="toolbar" role="group" aria-label="View and filters">
    <SegmentedControl
      label="View"
      options={[
        { value: 'plot', label: 'Plot', icon: 'plot' },
        { value: 'list', label: 'List', icon: 'list' },
      ]}
      value={mode}
      onchange={(value) => (mode = value === 'list' ? 'list' : 'plot')}
    />
    <SearchField label="Search paths" shortcut bind:value={query} />
    <div class="chips" role="group" aria-label="Show by basis">
      {#each BASES as basis (basis)}
        <FilterChip
          {basis}
          count={chips[basis]}
          pressed={!hidden.has(basis)}
          onchange={(shown) => toggleBasis(basis, shown)}
        />
      {/each}
      <Checkbox checked={tests} onchange={setTests}>
        Show tests <span class="count">
          {testTotal.shown === testTotal.total
            ? testTotal.total
            : `${testTotal.shown} of ${testTotal.total}`}
        </span>
      </Checkbox>
    </div>
  </div>

  <div class="body">
    <div class="main" bind:clientWidth={width}>
      {#if mode === 'plot'}
        <Plot
          {layout}
          notAnalysed={view.report.stats.not_analysed}
          changedCount={view.counts.changedPython}
          {course}
          {query}
          {selected}
          onselect={(id) => (selected = id)}
        />
      {:else}
        <ListView
          {view}
          {filters}
          {tab}
          {sort}
          {selected}
          ontab={(next) => {
            tab = next;
            sort = null;
          }}
          onsort={(next) => (sort = next)}
          onselect={(target) => (selected = target)}
          onclearfilters={clearFilters}
        />
      {/if}
    </div>
    <aside class="side" aria-label="Selected module">
      <Inspector {inspection} onclose={() => (selected = null)} />
    </aside>
  </div>
</div>

<style>
  .explorer {
    display: grid;
    gap: var(--space-16);
    min-inline-size: 0;
  }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8) var(--space-16);
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .body {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-24);
  }

  @media (min-width: 1024px) {
    .body {
      grid-template-columns: minmax(0, 1fr) calc(var(--space-96) * 3.5);
    }
  }

  .main {
    min-inline-size: 0;
  }
</style>
