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
  ] as const;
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
                  <SearchField label="Search modules, {state}" disabled={off} loading={busy} />
                {:else if row === 'Checkbox'}
                  <Checkbox checked disabled={off} loading={busy}>Show tests</Checkbox>
                {:else if row === 'Switch'}
                  <Switch checked disabled={off} loading={busy}>Tests</Switch>
                {:else}
                  <FilterChip basis="conditional" count={2} pressed disabled={off} loading={busy} />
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

  .scroll {
    overflow-x: auto;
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

  thead th,
  tbody th {
    font-size: var(--type-micro-size);
    font-weight: var(--weight-medium);
    color: var(--text-secondary);
  }
</style>
