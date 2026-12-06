<script lang="ts">
  // Related tests (handoff E01 left column, E07): three groups, as the comment has them. By
  // import: test files that import a changed or affected module. By heuristic: file names
  // that match, ambiguous matches and changed conftest.py files, never traversed. And the
  // changed modules no test file imports. Each entry carries its relation and its basis;
  // an empty group shows only its designed line. "Related" never means "exercised".
  import Button from '$web/ui/Button.svelte';
  import BasisChip from '$web/ui/marks/BasisChip.svelte';
  import NodeMark from '$web/ui/marks/NodeMark.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { visible } from '$web/ui/text';
  import type { View } from './data/view';
  import { heuristicLines, RELATED_MEANS, relationSentence } from './words';

  interface Props {
    view: View;
    /** The heading level of the panel's title. */
    level?: 2 | 3;
  }

  let { view, level = 2 }: Props = $props();

  /** Entries shown before "Show all": enough to read the pattern, never a cut of the data. */
  const FIRST = 8;
  const report = $derived(view.report);
  const byImport = $derived(report.tests.filter((t) => t.relation !== 'name-match'));
  const byName = $derived(report.tests.filter((t) => t.relation === 'name-match'));
  const others = $derived(heuristicLines(report));
  const untested = $derived(report.no_importing_test);
  const heuristicCount = $derived(byName.length + others.length);
  let open = $state<Record<string, boolean>>({});
  const heading = $derived(`h${level}`);
  const sub = $derived(`h${level + 1}`);

  /** The relation without the test's own path: "imports src/a.py". */
  const relation = (t: (typeof report.tests)[number]) =>
    relationSentence(t)
      .slice(t.path.length)
      .replace(/^:?\s*/, '');
</script>

<section class="tests" aria-label="Related tests">
  <svelte:element this={heading} class="title">
    Related tests <span class="count">{view.counts.relatedTests} tests</span>
  </svelte:element>

  <div class="group" data-group="import">
    <svelte:element this={sub} class="group-title">
      By import <span class="count">{byImport.length}</span>
    </svelte:element>
    {#if byImport.length === 0}
      <p class="empty">No test file imports a changed or affected module.</p>
    {:else}
      <ul>
        {#each open['import'] ? byImport : byImport.slice(0, FIRST) as t, i (i)}
          <li class="entry">
            <span class="who">
              <NodeMark kind="test" basis={t.basis} size={8} box={12} />
              <PathLabel path={t.path} test fit />
              <span class="word">test</span>
            </span>
            <span class="how">
              <span class="relation">{visible(relation(t))}</span>
              <BasisChip basis={t.basis} compact />
            </span>
          </li>
        {/each}
      </ul>
      {#if byImport.length > FIRST}
        <Button variant="ghost" onclick={() => (open['import'] = !open['import'])}>
          {open['import'] ? 'Show fewer' : `Show all ${byImport.length}`}
        </Button>
      {/if}
    {/if}
  </div>

  <div class="group" data-group="heuristic">
    <svelte:element this={sub} class="group-title">
      By heuristic <span class="count">{heuristicCount}</span>
    </svelte:element>
    {#if heuristicCount === 0}
      <p class="empty">No test is related by its file name or directory alone.</p>
    {:else}
      <ul>
        {#each byName as t, i (i)}
          <li class="entry">
            <span class="who">
              <NodeMark kind="test" basis={t.basis} size={8} box={12} />
              <PathLabel path={t.path} test fit />
              <span class="word">a test by its file name only</span>
            </span>
            <span class="how">
              <span class="relation">{visible(relation(t))}</span>
              <BasisChip basis={t.basis} compact />
            </span>
          </li>
        {/each}
        {#each others as line, i (i)}
          <li class="entry">
            <span class="how">
              <span class="relation">{visible(line.text)}</span>
              <BasisChip basis="heuristic" compact />
            </span>
            <span class="word">by {line.on}</span>
          </li>
        {/each}
      </ul>
    {/if}
  </div>

  <div class="group" data-group="untested">
    <svelte:element this={sub} class="group-title">
      Changed modules that no test imports <span class="count">{untested.length}</span>
    </svelte:element>
    {#if untested.length === 0}
      <!-- Said only when there is a changed module to say it of (G7: E10a printed it with no
           Python changed). -->
      <p class="empty">
        {view.counts.changedPython > 0
          ? 'Every changed module has a test that imports it.'
          : 'No Python module changed.'}
      </p>
    {:else}
      <ul>
        {#each open['untested'] ? untested : untested.slice(0, FIRST) as entry (entry.path)}
          <li class="entry">
            <PathLabel path={entry.path} fit />
            {#if entry.name_matches.length > 0}
              <span class="relation">
                {visible(`file name matches ${entry.name_matches.join(', ')}`)}
              </span>
            {/if}
          </li>
        {/each}
      </ul>
      {#if untested.length > FIRST}
        <Button variant="ghost" onclick={() => (open['untested'] = !open['untested'])}>
          {open['untested'] ? 'Show fewer' : `Show all ${untested.length}`}
        </Button>
      {/if}
    {/if}
  </div>

  <p class="means">{RELATED_MEANS}</p>
</section>

<style>
  .tests {
    display: grid;
    gap: var(--space-12);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .title,
  .group-title {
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

  .group-title {
    font-size: var(--type-small-size);
    font-weight: var(--weight-medium);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  .group {
    display: grid;
    gap: var(--space-4);
    min-inline-size: 0;
  }

  ul {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .entry {
    display: grid;
    gap: var(--space-2);
    min-inline-size: 0;
    padding-block: var(--space-4);
    border-block-end: var(--border-hairline) solid var(--rule);
  }

  .who,
  .how {
    display: flex;
    align-items: baseline;
    gap: var(--space-4);
    min-inline-size: 0;
  }

  .how {
    justify-content: space-between;
    align-items: center;
  }

  .who :global(.path-label) {
    flex: 0 1 auto;
    min-inline-size: 0;
  }

  .word {
    flex: none;
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .relation {
    min-inline-size: 0;
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-body);
    overflow-wrap: anywhere;
  }

  .empty,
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
