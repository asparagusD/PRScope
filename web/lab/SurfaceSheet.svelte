<script lang="ts">
  // Surfaces and feedback (C01 "Floating surfaces", "Rows, panels and blocks"). With `worst`,
  // the table rows and title blocks take break-ui's worst cases from fixtures.ts.
  import Banner from '$web/ui/Banner.svelte';
  import Button from '$web/ui/Button.svelte';
  import CautionsBox from '$web/ui/CautionsBox.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import CodeLine from '$web/ui/CodeLine.svelte';
  import Dialog from '$web/ui/Dialog.svelte';
  import EmptyState from '$web/ui/EmptyState.svelte';
  import Popover from '$web/ui/Popover.svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import TableRow from '$web/ui/TableRow.svelte';
  import TitleBlock from '$web/ui/TitleBlock.svelte';
  import Toast from '$web/ui/Toast.svelte';
  import Tooltip from '$web/ui/Tooltip.svelte';
  import TreeRow from '$web/ui/TreeRow.svelte';
  import { code as worstCode, paths, titles } from './fixtures';

  let { worst = false }: { worst?: boolean } = $props();

  let dialogOpen = $state(false);
  let toast = $state('');
  let selectedRow = $state('graph');
  let expanded = $state(true);
  let treeSelected = $state(false);
  let theme = $state('day');

  const rows = $derived(
    worst
      ? paths.worst.map((item, i) => ({
          id: item.id,
          path: item.path,
          test: item.test,
          hops: [1, 12, 3, 0, 2, 1, 4][i] ?? 1,
          via: i === 0 ? { path: item.path, line: 99999 } : { path: 'model/report.py', line: 21 },
          changed: i === 2,
        }))
      : [
          {
            id: 'graph',
            path: 'reporting/graph.py',
            test: false,
            hops: 3,
            via: { path: 'model/report.py', line: 21 },
            changed: false,
          },
          {
            id: 'ctx',
            path: 'tests/unit/analysis/test_context.py',
            test: true,
            hops: 1,
            via: { path: 'analysis/context.py', line: 8 },
            changed: false,
          },
          {
            id: 'report',
            path: 'model/report.py',
            test: false,
            hops: 0,
            via: undefined,
            changed: true,
          },
        ],
  );
  const blocks = $derived(worst ? titles.worst : [titles.demo]);
  const bases = ['confirmed', 'conditional', 'heuristic', 'not-analysed'] as const;
</script>

<section aria-labelledby="sheet-surfaces">
  <h2 id="sheet-surfaces">Surfaces and feedback</h2>

  <h3>Title block {worst ? '(worst case)' : ''}</h3>
  <div class="stack">
    {#each blocks as block, i (i)}
      <div class="frame">
        <TitleBlock title={block.title} meta={block.meta} level={4}>
          {#snippet actions()}
            <SegmentedControl
              label="Theme"
              options={[
                { value: 'day', label: 'Day' },
                { value: 'night', label: 'Night' },
              ]}
              bind:value={theme}
            />
          {/snippet}
        </TitleBlock>
      </div>
    {/each}
  </div>

  <h3>Table rows {worst ? '(worst case)' : ''}</h3>
  <div class="frame table">
    <table role="grid" aria-label="Dependents">
      <tbody>
        {#each rows as row, i (row.id)}
          <TableRow
            path={row.path}
            test={row.test}
            hops={row.hops}
            basis={bases[i % 4] ?? 'confirmed'}
            via={row.via}
            changed={row.changed}
            selected={selectedRow === row.id}
            onselect={() => (selectedRow = row.id)}
            tabindex={selectedRow === row.id ? 0 : -1}
          />
        {/each}
      </tbody>
    </table>
  </div>

  <h3>Tree rows</h3>
  <div class="frame tree" role="tree" aria-label="Modules">
    <TreeRow
      label="prscope/reporting/"
      level={1}
      count={4}
      changed={1}
      {expanded}
      selected={treeSelected}
      tabindex={0}
      ontoggle={(next) => (expanded = next)}
      onselect={() => (treeSelected = !treeSelected)}
    />
    {#if expanded}
      <TreeRow label="prscope/reporting/graph.py" level={2} />
      <TreeRow label="tests/unit/reporting/test_graph.py" level={2} test />
    {/if}
    <TreeRow label="prscope/model/" level={1} count={0} expanded={false} />
  </div>

  <h3>Code lines</h3>
  <div class="frame code">
    <CodeLine line={20} code="from prscope.model.policy import ReportPolicy" />
    <CodeLine line={21} code="from prscope.model.report import Report" highlighted />
    <CodeLine line={22} code={worst ? worstCode : 'from prscope.reporting.escape import md_text'} />
  </div>

  <h3>Floating surfaces</h3>
  <p class="row">
    <Tooltip text="reporting/graph.py · 3 hops">
      {#snippet children(trigger)}
        <Button {...trigger}>Hover or focus me</Button>
      {/snippet}
    </Tooltip>
    <Popover label="Filter" title="Filter by basis">
      {#each bases as basis (basis)}
        <div><Checkbox checked={basis !== 'heuristic'}>{basis}</Checkbox></div>
      {/each}
    </Popover>
    <Button onclick={() => (dialogOpen = true)}>Keyboard shortcuts</Button>
    <Button onclick={() => (toast = 'Path copied')} icon="copy">Copy path</Button>
  </p>
  <Dialog
    bind:open={dialogOpen}
    title="Keyboard shortcuts"
    description="/ moves to the search field. Escape closes what it opened. Arrow keys move along a list."
  >
    {#snippet actions()}
      <Button variant="primary" onclick={() => (dialogOpen = false)}>Close</Button>
    {/snippet}
  </Dialog>
  <Toast bind:message={toast} detail="reporting/graph.py" />

  <h3>Banners</h3>
  <div class="stack banners">
    <Banner>This report was made for head 3541022. Later commits are not in it.</Banner>
    <Banner tone="warning">
      src/hub.py could not be parsed. Its dependents are still found from their own imports.
    </Banner>
  </div>

  <h3>Cautions box and empty state</h3>
  <div class="row top">
    <div class="cautions">
      <CautionsBox
        items={[
          'Dynamic imports, plugins and framework registration are not traced.',
          'Static analysis only. No code was executed.',
        ]}
      />
    </div>
    <EmptyState
      title="No Python source changed"
      body="PRScope reads Python imports only. 1 other file changed."
    />
  </div>

  <h3>Scrollbar</h3>
  <div class="frame scroller" role="region" aria-label="Scrolling example">
    {#each Array.from({ length: 20 }, (_, n) => n + 1) as n (n)}
      <CodeLine line={n} code="import prscope.analysis.graph as graph" />
    {/each}
  </div>
</section>

<style>
  section {
    margin-block-end: var(--space-96);
  }

  h2 {
    margin: 0 0 var(--space-16);
    padding-block-start: var(--space-8);
    border-block-start: var(--border-strong) solid var(--border-strong-color);
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
  }

  h3 {
    margin: var(--space-32) 0 var(--space-12);
    font-size: var(--type-h3-size);
    line-height: var(--type-h3-line);
  }

  .stack {
    display: grid;
    gap: var(--space-12);
  }

  .frame {
    border: var(--border-hairline) solid var(--rule);
    max-inline-size: calc(var(--space-96) * 11 + var(--space-48));
  }

  table {
    inline-size: 100%;
    border-collapse: collapse;
  }

  /* Banners span the explorer's main column, not the whole lab sheet (CRITIQUE-1 finding 24). */
  .banners {
    max-inline-size: calc(var(--space-96) * 11 + var(--space-48));
  }

  .tree {
    max-inline-size: calc(var(--space-96) * 4);
  }

  .code {
    max-inline-size: calc(var(--space-96) * 6);
    overflow-x: auto;
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-12);
  }

  .top {
    align-items: flex-start;
    gap: var(--space-48);
  }

  .cautions {
    inline-size: min(100%, calc(var(--space-96) * 4));
  }

  .scroller {
    max-inline-size: calc(var(--space-96) * 4);
    block-size: calc(var(--space-96) * 2);
    overflow: auto;
  }
</style>
