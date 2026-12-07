<script lang="ts">
  // An opened sector (handoff E09): a group on a plot drawn in groups names its modules here,
  // nearest first. The first few are listed; the rest are one step away in the list.
  import Button from '$web/ui/Button.svelte';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { visible } from '$web/ui/text';
  import type { OpenSector } from './states';

  interface Props {
    sector: OpenSector;
    /** Show the rest in the list, searched by the sector's path. */
    onlist: () => void;
    onclose: () => void;
  }

  let { sector, onlist, onclose }: Props = $props();

  /** E09 lists eight, then how many more the list holds. */
  const FIRST = 8;
  const shown = $derived(sector.modules.slice(0, FIRST));
  const more = $derived(sector.modules.length - shown.length);
</script>

<section class="sector" aria-labelledby="sector-title">
  <h2 id="sector-title" class="title">
    Sector {visible(sector.name || 'top level')}
    <span class="count">{sector.modules.length} modules</span>
  </h2>
  <table>
    <thead>
      <tr><th scope="col">Module</th><th scope="col" class="hops">Hops</th></tr>
    </thead>
    <tbody>
      {#each shown as m (m.path)}
        <tr>
          <td><PathLabel path={m.path} fit /></td>
          <td class="hops"><HopNumeral hops={m.hops} /></td>
        </tr>
      {/each}
    </tbody>
  </table>
  <div class="actions">
    {#if more > 0}
      <Button variant="ghost" hang onclick={onlist}>and {more} more in the list</Button>
    {/if}
    <Button variant="secondary" icon="close" onclick={onclose}>Close sector</Button>
  </div>
</section>

<style>
  .sector {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .title {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-8);
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  table {
    inline-size: 100%;
    border-collapse: collapse;
    table-layout: fixed;
  }

  th {
    padding: var(--space-4) 0;
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
    text-align: start;
  }

  td {
    padding: var(--space-4) 0;
    border-block-end: var(--border-hairline) solid var(--rule);
    overflow: hidden;
  }

  .hops {
    inline-size: var(--table-hops-width);
    text-align: end;
  }

  /* E09: the rest of the list, then Close sector on its own row. */
  .actions {
    display: grid;
    justify-items: start;
    gap: var(--space-8);
  }
</style>
