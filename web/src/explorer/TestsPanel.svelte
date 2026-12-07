<script lang="ts">
  // Related tests, as E01's left column draws them: one row per relation with its line and its
  // count (import relations solid, a file-name match dotted), any other heuristic link in its
  // own words, then the changed modules no test file imports. Each test, with its subject and
  // basis, is listed in the List's Tests tab (E05, E07). "Related" never means "exercised".
  import LineStyle from '$web/ui/marks/LineStyle.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { plural, shortPath, visible } from '$web/ui/text';
  import type { View } from './data/view';
  import { heuristicLines, RELATED_MEANS } from './words';

  interface Props {
    view: View;
    /** The heading level of the panel's title. */
    level?: 2 | 3;
  }

  let { view, level = 2 }: Props = $props();

  /** Untested modules named before "and n more": the List's Changed tab names the rest. */
  const FIRST = 8;
  const RELATIONS = [
    ['imports-changed', 'Imports a changed module', 'confirmed'],
    ['imports-affected', 'Imports an affected module', 'confirmed'],
    ['name-match', 'File name matches, no import', 'heuristic'],
  ] as const;
  const report = $derived(view.report);
  /** Test files per relation: a file that imports both a changed and an affected module is
   *  counted on both rows, as E01 counts them. */
  const count = (relation: string) =>
    new Set(report.tests.filter((t) => t.relation === relation).map((t) => t.path)).size;
  const others = $derived(heuristicLines(report));
  const untested = $derived(report.no_importing_test);
  const heading = $derived(`h${level}`);
</script>

<section class="tests" aria-label="Related tests">
  <svelte:element this={heading} class="title">
    Related tests <span class="count">{view.counts.relatedTests} tests</span>
  </svelte:element>

  <ul>
    {#each RELATIONS as [relation, words, basis] (relation)}
      <li data-relation={relation}>
        <LineStyle {basis} />
        <span class="words">{words}</span>
        <span class="n">{count(relation)}</span>
      </li>
    {/each}
    {#each others as line, i (i)}
      <li data-relation="other">
        <LineStyle basis="heuristic" />
        <span class="words">{visible(line.text)}</span>
      </li>
    {/each}
  </ul>

  <p class="untested">
    {#if untested.length === 0}
      <!-- Said only when there is a changed module to say it of (G7: E10a printed it with no
           Python changed). -->
      {view.counts.changedPython > 0
        ? 'Every changed module has a test that imports it.'
        : 'No Python module changed.'}
    {:else}
      {plural(untested.length, 'changed module has', 'changed modules have')} no importing test:
      {#each untested.slice(0, FIRST) as entry, i (entry.path)}{i > 0 ? ', ' : ''}<PathLabel
          path={shortPath(entry.path)}
        />{/each}{#if untested.length > FIRST}, and {untested.length - FIRST} more{/if}
    {/if}
  </p>

  <p class="means">{RELATED_MEANS}</p>
</section>

<style>
  .tests {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--control-gap);
    border-block-start: var(--border-ink) solid var(--border-strong-color);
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

  .count,
  .n {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  ul {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: flex;
    align-items: center;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block: var(--space-4);
    border-block-end: var(--border-hairline) solid var(--rule);
    font-size: var(--type-small-size);
  }

  .words {
    min-inline-size: 0;
    overflow-wrap: anywhere;
  }

  .n {
    margin-inline-start: auto;
    color: var(--text);
  }

  .untested,
  .means {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  .means {
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
  }
</style>
