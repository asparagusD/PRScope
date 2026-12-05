<script lang="ts">
  // Controls in their stated states (C01 "Controls in every state"). Hover, press and focus
  // are real: use the mouse and the keyboard. Disabled and loading are set here.
  import Button from '$web/ui/Button.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import FilterChip from '$web/ui/FilterChip.svelte';
  import { BASES } from '$web/ui/marks/basis';
  import SearchField from '$web/ui/SearchField.svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import Switch from '$web/ui/Switch.svelte';
  import Tabs from '$web/ui/Tabs.svelte';

  const states = ['default', 'disabled', 'loading'] as const;
  const variants = ['primary', 'secondary', 'ghost'] as const;
  const counts = { confirmed: 37, conditional: 2, heuristic: 0, 'not-analysed': 1 } as const;
  const view = [
    { value: 'plot', label: 'Plot', icon: 'plot' as const },
    { value: 'list', label: 'List', icon: 'list' as const },
  ];
  const tabs = [
    { id: 'direct', label: 'Direct', count: 29 },
    { id: 'transitive', label: 'Transitive', count: 8 },
    { id: 'tests', label: 'Tests', count: 55, loading: true },
    { id: 'none', label: 'Findings', count: 0, disabled: true },
  ];

  let mode = $state('plot');
  let tab = $state('direct');
  let query = $state('');
  let showTests = $state(true);
  let settings = $state(false);
  let pressed = $state<Record<string, boolean>>({
    confirmed: true,
    conditional: true,
    heuristic: false,
    'not-analysed': true,
  });
</script>

<section aria-labelledby="sheet-controls">
  <h2 id="sheet-controls">Controls</h2>
  <table>
    <thead>
      <tr>
        <th>Component</th>
        {#each states as state (state)}<th>{state}</th>{/each}
      </tr>
    </thead>
    <tbody>
      {#each variants as variant (variant)}
        <tr>
          <th scope="row">Button / {variant}</th>
          {#each states as state (state)}
            <td>
              <Button
                {variant}
                icon={variant === 'secondary' ? 'copy' : undefined}
                disabled={state === 'disabled'}
                loading={state === 'loading'}
              >
                {variant === 'primary'
                  ? 'Show in list'
                  : variant === 'ghost'
                    ? 'Full key'
                    : 'Copy path'}
              </Button>
            </td>
          {/each}
        </tr>
      {/each}
      <tr>
        <th scope="row">Button / icon</th>
        {#each states as state (state)}
          <td>
            <Button
              variant="icon"
              icon="close"
              label="Close"
              disabled={state === 'disabled'}
              loading={state === 'loading'}
            />
          </td>
        {/each}
      </tr>
      <tr>
        <th scope="row">Segmented</th>
        <td><SegmentedControl label="View" options={view} bind:value={mode} /></td>
        <td><SegmentedControl label="View (disabled)" options={view} value="plot" disabled /></td>
        <td>
          <SegmentedControl label="View (loading)" options={view} value="plot" loading="list" />
        </td>
      </tr>
      <tr>
        <th scope="row">Search field</th>
        <td><SearchField label="Search modules" bind:value={query} shortcut /></td>
        <td><SearchField label="Search modules (disabled)" disabled /></td>
        <td><SearchField label="Search modules (loading)" loading /></td>
      </tr>
      <tr>
        <th scope="row">Checkbox</th>
        <td><Checkbox bind:checked={showTests}>Show tests</Checkbox></td>
        <td><Checkbox checked disabled>Show tests</Checkbox></td>
        <td><Checkbox checked loading>Show tests</Checkbox></td>
      </tr>
      <tr>
        <th scope="row">Switch</th>
        <td><Switch bind:checked={settings}>Tests</Switch></td>
        <td><Switch checked disabled>Tests</Switch></td>
        <td><Switch checked loading>Tests</Switch></td>
      </tr>
    </tbody>
  </table>

  <h3>Filter chips</h3>
  <p class="row">
    {#each BASES as basis (basis)}
      <FilterChip {basis} count={counts[basis]} bind:pressed={pressed[basis]} />
    {/each}
    <FilterChip basis="conditional" count={2} disabled />
    <FilterChip basis="conditional" count={2} loading />
  </p>

  <h3>Tabs</h3>
  <div class="tabs">
    <Tabs label="Dependents" {tabs} bind:value={tab}>
      {#snippet panel(current)}
        <p class="panel">{current.label}: {current.count} modules.</p>
      {/snippet}
    </Tabs>
  </div>
  <p class="state">
    View {mode} · tab {tab} · query “{query}” · show tests {showTests} · switch {settings}
  </p>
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

  h3 {
    margin: var(--space-24) 0 var(--space-12);
    font-size: var(--type-h3-size);
    line-height: var(--type-h3-line);
  }

  table {
    border-collapse: collapse;
  }

  th,
  td {
    padding: var(--space-12) var(--space-24) var(--space-12) 0;
    border-block-end: var(--border-hairline) solid var(--rule);
    text-align: start;
    vertical-align: middle;
  }

  thead th,
  tbody th {
    font-size: var(--type-micro-size);
    font-weight: var(--weight-medium);
    color: var(--text-secondary);
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-12);
  }

  .tabs {
    max-inline-size: calc(var(--space-96) * 5);
  }

  .panel,
  .state {
    font-size: var(--type-small-size);
    color: var(--text-secondary);
  }

  @media (max-width: 1023px) {
    table {
      display: block;
      overflow-x: auto;
    }
  }
</style>
