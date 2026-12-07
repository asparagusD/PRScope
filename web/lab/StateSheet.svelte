<script lang="ts">
  // Each control in the six states design-review asks for (C03). Disabled and loading are set
  // here. Hover, active and focus-visible cells carry data-force: `python tools/dev.py shots`
  // forces that pseudo-class on the cell and everything in it, as a pointer or keyboard would.
  import Button from '$web/ui/Button.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import FilterChip from '$web/ui/FilterChip.svelte';
  import SearchField from '$web/ui/SearchField.svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import Switch from '$web/ui/Switch.svelte';
  import TableRow from '$web/ui/TableRow.svelte';
  import Tabs from '$web/ui/Tabs.svelte';
  import TreeRow from '$web/ui/TreeRow.svelte';

  const STATES = ['default', 'hover', 'active', 'focus-visible', 'disabled', 'loading'] as const;
  type State = (typeof STATES)[number];
  const ROWS = [
    'Button / primary',
    'Button / secondary',
    'Button / ghost',
    'Button / icon',
    'Segmented',
    'Search field',
    'Checkbox',
    'Switch',
    'Filter chip',
    'Tab',
    'Tree row',
    'Table row',
  ] as const;
  // Rows cannot be disabled or loading: C03 says why instead of inventing a state.
  const ROW_NA = 'n/a (C03)';
  const view = [
    { value: 'plot', label: 'Plot', icon: 'plot' as const },
    { value: 'list', label: 'List', icon: 'list' as const },
  ];
  const forced = (state: State) =>
    state === 'hover' || state === 'active' || state === 'focus-visible' ? state : undefined;
</script>

<section aria-labelledby="sheet-states">
  <h2 id="sheet-states">States</h2>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>Component</th>
          {#each STATES as state (state)}<th>{state}</th>{/each}
        </tr>
      </thead>
      <tbody>
        {#each ROWS as row (row)}
          <tr>
            <th scope="row">{row}</th>
            {#each STATES as state (state)}
              {@const off = state === 'disabled'}
              {@const busy = state === 'loading'}
              <td data-force={forced(state)}>
                {#if row === 'Button / primary'}
                  <Button variant="primary" disabled={off} loading={busy}>Show in list</Button>
                {:else if row === 'Button / secondary'}
                  <Button variant="secondary" icon="copy" disabled={off} loading={busy}>
                    Copy path
                  </Button>
                {:else if row === 'Button / ghost'}
                  <Button variant="ghost" disabled={off} loading={busy}>Full key</Button>
                {:else if row === 'Button / icon'}
                  <Button variant="icon" icon="close" label="Close" disabled={off} loading={busy} />
                {:else if row === 'Segmented'}
                  <SegmentedControl
                    label="View, {state}"
                    options={view}
                    value="plot"
                    disabled={off}
                    loading={busy ? 'list' : undefined}
                  />
                {:else if row === 'Search field'}
                  <SearchField
                    label="Search modules, {state}"
                    shortcut
                    disabled={off}
                    loading={busy}
                  />
                {:else if row === 'Checkbox'}
                  <Checkbox checked disabled={off} loading={busy}>Show tests</Checkbox>
                {:else if row === 'Switch'}
                  <Switch checked disabled={off} loading={busy}>Tests</Switch>
                {:else if row === 'Filter chip'}
                  <FilterChip basis="conditional" count={2} pressed disabled={off} loading={busy} />
                {:else if row === 'Tab'}
                  <Tabs
                    label="Dependents, {state}"
                    tabs={[
                      { id: 'direct', label: 'Direct', count: 29 },
                      { id: 'tests', label: 'Tests', count: 55, disabled: off, loading: busy },
                    ]}
                    value="direct"
                  >
                    {#snippet panel(current)}<span class="panel">{current.label}</span>{/snippet}
                  </Tabs>
                {:else if off || busy}
                  <span class="na">{ROW_NA}</span>
                {:else if row === 'Tree row'}
                  <div role="tree" aria-label="Modules, {state}">
                    <TreeRow
                      label="prscope/reporting/"
                      level={1}
                      count={4}
                      tabindex={0}
                      onselect={() => {}}
                    />
                  </div>
                {:else}
                  <table class="inner" role="grid" aria-label="Dependents, {state}">
                    <tbody>
                      <TableRow
                        path="prscope/reporting/graph.py"
                        hops={2}
                        basis="conditional"
                        onselect={() => {}}
                      />
                    </tbody>
                  </table>
                {/if}
              </td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</section>

<style>
  section {
    margin-block-end: var(--space-48);
  }

  h2 {
    margin: 0 0 var(--space-16);
    padding-block-start: var(--space-8);
    border-block-start: var(--border-strong) solid var(--border-strong-color);
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
  }

  /* A scroll cue (CRITIQUE-1 finding 24): an ink shade at an edge with more columns beyond it.
     The ground-coloured covers scroll with the content and hide the shade at either end. */
  .scroll {
    overflow-x: auto;
    background:
      linear-gradient(to right, var(--surface), var(--surface)) left / var(--space-24) 100%
        no-repeat local,
      linear-gradient(to left, var(--surface), var(--surface)) right / var(--space-24) 100%
        no-repeat local,
      linear-gradient(to right, var(--mark-dimmed), transparent) left / var(--space-8) 100%
        no-repeat scroll,
      linear-gradient(to left, var(--mark-dimmed), transparent) right / var(--space-8) 100%
        no-repeat scroll;
  }

  table {
    border-collapse: collapse;
  }

  th,
  td {
    padding: var(--space-12) var(--space-16) var(--space-12) 0;
    border-block-end: var(--border-hairline) solid var(--rule);
    text-align: start;
    vertical-align: middle;
    white-space: nowrap;
  }

  .inner {
    inline-size: calc(var(--space-96) * 3);
  }

  /* No "via" on this row: its cell gives its room to the path, so the file name is whole. */
  .inner :global(.via) {
    inline-size: 0;
    padding-inline: 0;
  }

  .inner :global(.path) {
    inline-size: auto;
  }

  .panel,
  .na {
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  thead th,
  tbody th {
    font-size: var(--type-micro-size);
    font-weight: var(--weight-medium);
    color: var(--text-secondary);
  }
</style>
