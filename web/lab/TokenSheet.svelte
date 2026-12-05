<script lang="ts">
  // The token sheet: every semantic colour, the four basis patterns, the type scale and the
  // spacing scale, drawn from tokens only. C9.5 grows the lab around it.
  import { BASES, BASIS_WORD } from '$web/ui/marks/basis';
  import LineStyle from '$web/ui/marks/LineStyle.svelte';

  const colours = [
    ['--surface', 'Sheet and page ground'],
    ['--surface-raised', 'Popover, dialog, inspector'],
    ['--text', 'Text, neatline, confirmed edges'],
    ['--text-secondary', 'Secondary text'],
    ['--text-disabled', 'Disabled text only'],
    ['--border-control', 'Control borders'],
    ['--rule', 'Hairline dividers'],
    ['--mark-dimmed', 'Dimmed marks'],
    ['--ring-1', 'Ring tint, 1 hop'],
    ['--ring-2', 'Ring tint, 2 hops'],
    ['--ring-3', 'Ring tint, 3 hops'],
    ['--ring-4', 'Ring tint, 4+ hops'],
    ['--pull-request', 'This pull request'],
    ['--pull-request-wash', 'Changed-row wash'],
  ] as const;

  const scale = [
    'micro',
    'small',
    'body',
    'h3',
    'h2',
    'h1',
    'read',
    'score',
    'display-s',
    'display',
  ] as const;

  // Each role in the weight it ships in (CRITIQUE-1 finding 14): headings at 600 (base.css),
  // the score in the soundings weight, display sizes at 600 (T01 "h3 and above").
  const SEMIBOLD = new Set<string>(['h3', 'h2', 'h1', 'score', 'display-s', 'display']);
  const space = [2, 4, 8, 12, 16, 24, 32, 48, 64, 96] as const;
</script>

<section aria-labelledby="sheet-colours">
  <h2 id="sheet-colours">Colour</h2>
  <ul class="swatches">
    {#each colours as [token, job] (token)}
      <li>
        <span class="chip" style:background={`var(${token})`}></span>
        <code>{token}</code>
        <span class="job">{job}</span>
      </li>
    {/each}
  </ul>
</section>

<section aria-labelledby="sheet-basis">
  <h2 id="sheet-basis">Basis</h2>
  <ul class="bases">
    <!-- The real marks (CRITIQUE-1 finding 26): the edge and the underline as LineStyle draws
         them, on whole pixels, not lines restyled from the tokens. -->
    {#each BASES as basis (basis)}
      <li>
        <LineStyle {basis} role="edge" width={120} height={12} />
        <LineStyle {basis} role="underline" width={120} height={4} />
        <span>{BASIS_WORD[basis]}</span>
      </li>
    {/each}
  </ul>
</section>

<section aria-labelledby="sheet-type">
  <h2 id="sheet-type">Type</h2>
  <ul class="scale">
    {#each scale as role (role)}
      <li
        style:font-size={`var(--type-${role}-size)`}
        style:line-height={`var(--type-${role}-line)`}
        style:font-weight={SEMIBOLD.has(role) ? 'var(--weight-semibold)' : 'var(--weight-regular)'}
      >
        <code>{role}</code> analysis/graph.py imports model/policy.py
      </li>
    {/each}
    <li class="data">src/prscope/reporting/graph.py:21 · 0123456789</li>
    <li class="data test">tests/test_graph.py</li>
    <li class="soundings">68 · 3 hops 5</li>
  </ul>
</section>

<section aria-labelledby="sheet-space">
  <h2 id="sheet-space">Space</h2>
  <ul class="space">
    {#each space as px (px)}
      <li><span class="bar" style:inline-size={`var(--space-${px})`}></span><code>{px}</code></li>
    {/each}
  </ul>
</section>

<style>
  section {
    margin-block-end: var(--space-48);
  }

  h2 {
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
    font-weight: var(--weight-semibold);
    margin-block: 0 var(--space-16);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .swatches {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(var(--space-96), 1fr));
    gap: var(--space-16);
  }

  .swatches li {
    display: grid;
    gap: var(--space-4);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
  }

  .chip {
    block-size: var(--space-48);
    border: var(--border-hairline) solid var(--rule);
    border-radius: var(--radius-control);
  }

  .job {
    color: var(--text-secondary);
  }

  code {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
  }

  .bases {
    display: grid;
    gap: var(--space-12);
  }

  .bases li {
    display: flex;
    align-items: center;
    gap: var(--space-16);
  }

  /* Drawn at their own size: a swatch squeezed into a narrower box scaled its pattern and drew
     the heuristic dots thin and faint (finding 26). */
  .bases :global(.line-style) {
    flex: none;
  }

  .scale {
    display: grid;
    gap: var(--space-8);
  }

  /* A path is one word: at the large sizes it breaks rather than widen the page (C9.2 note). */
  .scale li {
    overflow-wrap: anywhere;
  }

  .data {
    font-family: var(--font-data);
    font-variant-numeric: var(--numeric-data);
  }

  .test {
    font-style: italic;
  }

  .soundings {
    font-family: var(--font-soundings);
    font-weight: var(--weight-soundings);
    font-variant-numeric: var(--numeric-soundings);
    font-size: var(--type-score-size);
    line-height: var(--type-score-line);
  }

  .space {
    display: grid;
    gap: var(--space-4);
  }

  .space li {
    display: flex;
    align-items: center;
    gap: var(--space-8);
  }

  .bar {
    block-size: var(--space-8);
    background: var(--mark);
  }
</style>
