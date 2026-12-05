<script lang="ts">
  // The mark grammar in every state (C01 "Data marks", D01 "Line styles"). `worst` swaps the
  // demo paths for break-ui's worst cases at the data boundary, never in the components.
  import { BASES, LEVELS } from '$web/ui/marks/basis';
  import BasisChip from '$web/ui/marks/BasisChip.svelte';
  import Hatch from '$web/ui/marks/Hatch.svelte';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import Key from '$web/ui/marks/Key.svelte';
  import LevelMark from '$web/ui/marks/LevelMark.svelte';
  import LineStyle from '$web/ui/marks/LineStyle.svelte';
  import NodeMark from '$web/ui/marks/NodeMark.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { paths } from './fixtures';

  let { worst = false }: { worst?: boolean } = $props();

  const states = [
    { name: 'plain' },
    { name: 'changed', changed: true },
    { name: 'selected', selected: true },
    { name: 'focused', focused: true },
    { name: 'dimmed', dimmed: true },
  ] as const;
  const kinds = ['source', 'test'] as const;
  const shown = $derived(worst ? paths.worst : paths.demo);
</script>

<section aria-labelledby="sheet-lines">
  <h2 id="sheet-lines">Line styles at 1x and 2x</h2>
  <table>
    <thead>
      <tr><th>Basis</th><th>Edge 1x</th><th>Edge 2x</th><th>Underline</th><th>Chip border</th></tr>
    </thead>
    <tbody>
      {#each BASES as basis (basis)}
        <tr>
          <th scope="row"><BasisChip {basis} /></th>
          <td><LineStyle {basis} width={120} height={14} /></td>
          <td><span class="zoom"><LineStyle {basis} width={60} height={14} /></span></td>
          <td><LineStyle {basis} role="underline" width={96} height={20} /></td>
          <td><LineStyle {basis} role="chip" width={98} height={24} /></td>
        </tr>
      {/each}
    </tbody>
  </table>
  <p class="row">
    <Hatch width={48} height={24} />
    <Hatch width={48} height={24} kind="node" />
    <span class="zoom"><Hatch width={24} height={12} /></span>
  </p>
</section>

<section aria-labelledby="sheet-nodes">
  <h2 id="sheet-nodes">Node marks</h2>
  <table>
    <thead>
      <tr>
        <th>Kind / basis</th>
        {#each states as state (state.name)}<th>{state.name}</th>{/each}
        <th>10 px</th>
        <th>12 px</th>
      </tr>
    </thead>
    <tbody>
      {#each kinds as kind (kind)}
        {#each BASES as basis (basis)}
          <tr>
            <th scope="row">{kind} / {basis}</th>
            {#each states as state (state.name)}
              <td><NodeMark {kind} {basis} {...state} /></td>
            {/each}
            <td><NodeMark {kind} {basis} size={10} /></td>
            <td><NodeMark {kind} {basis} size={12} /></td>
          </tr>
        {/each}
      {/each}
    </tbody>
  </table>
</section>

<section aria-labelledby="sheet-words">
  <h2 id="sheet-words">Chips, numerals and levels</h2>
  <p class="row">
    {#each BASES as basis (basis)}<BasisChip {basis} /><BasisChip {basis} compact />{/each}
  </p>
  <p class="row">
    <HopNumeral hops={0} variant="badge" /><HopNumeral hops={1} variant="badge" /><HopNumeral
      hops={3}
      variant="badge"
    /><HopNumeral hops={3} /><HopNumeral hops={12} variant="badge" />
    {#each LEVELS as level (level)}<LevelMark {level} />{/each}
  </p>
</section>

<section aria-labelledby="sheet-paths">
  <h2 id="sheet-paths">Path labels {worst ? '(worst case)' : ''}</h2>
  <ul class="paths">
    {#each shown as item (item.id)}
      <li>
        <span class="note">{item.note}</span>
        <span class="cell"><PathLabel path={item.path} test={item.test} fit /></span>
        <span class="cell narrow">
          <PathLabel path={item.path} test={item.test} max={24} fit />
        </span>
      </li>
    {/each}
  </ul>
</section>

<section aria-labelledby="sheet-key" class="key">
  <h2 id="sheet-key">The Key</h2>
  <Key level={3} />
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

  table {
    border-collapse: collapse;
  }

  th,
  td {
    padding: var(--space-8) var(--space-16) var(--space-8) 0;
    border-block-end: var(--border-hairline) solid var(--rule);
    text-align: start;
    font-size: var(--type-micro-size);
    font-weight: var(--weight-medium);
    color: var(--text-secondary);
    vertical-align: middle;
  }

  .zoom {
    display: inline-block;
    zoom: 2;
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-16);
  }

  .paths {
    display: grid;
    gap: var(--space-8);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .paths li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 2fr) minmax(0, 1fr);
    gap: var(--space-16);
    align-items: baseline;
  }

  .note {
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .cell {
    min-inline-size: 0;
    padding: var(--space-4) var(--space-8);
    border: var(--border-hairline) solid var(--rule);
  }

  .key {
    max-inline-size: calc(var(--space-96) * 4 + var(--space-16));
  }

  @media (max-width: 767px) {
    .paths li {
      grid-template-columns: minmax(0, 1fr);
    }

    table {
      display: block;
      overflow-x: auto;
    }
  }
</style>
