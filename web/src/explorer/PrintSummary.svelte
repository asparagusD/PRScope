<script lang="ts">
  // The printed page: a one-page summary in the report's own words. The score with what it
  // is not, the counts, the factors, the findings and the limitations. Never shown on
  // screen; the interactive page is not printed (the plot and the list need a screen).
  import { LEVEL_WORD } from '$web/ui/marks/basis';
  import { visible } from '$web/ui/text';
  import type { View } from './data/view';
  import { SCORE_STATEMENT, type ScoreModel } from './score';
  import { findingSentence, limitationLines } from './words';

  interface Props {
    view: View;
    score: ScoreModel | null;
  }

  let { view, score }: Props = $props();

  /** Findings printed before "and n more": the page stays one page. */
  const FINDINGS = 8;
  const report = $derived(view.report);
  const findings = $derived(report.findings.slice(0, FINDINGS));
  const plural = (n: number, one: string, many: string) =>
    `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;
  const counts = $derived(
    [
      plural(view.counts.changedPython, 'Python file changed', 'Python files changed'),
      plural(view.counts.direct, 'direct dependent', 'direct dependents'),
      plural(view.counts.transitive, 'transitive dependent', 'transitive dependents'),
      plural(view.counts.relatedTests, 'related test', 'related tests'),
      plural(report.findings.length, 'finding', 'findings'),
    ].join(' · '),
  );
</script>

<section class="print-summary" aria-hidden="true">
  {#if score}
    <p class="score">
      <strong>{score.lowerBound ? 'at least ' : ''}{score.score} / 100</strong>
      {LEVEL_WORD[score.level]} potential change impact
    </p>
  {/if}
  <p>{counts}</p>
  {#if score && !score.unscored}
    <p class="factors">
      {score.rows.map((r) => `${r.title} ${r.points} of ${r.weight}`).join(' · ')}
    </p>
  {/if}
  <p class="statement">{SCORE_STATEMENT}</p>
  <h2>Findings</h2>
  {#if findings.length === 0}
    <p>None.</p>
  {:else}
    <ul>
      {#each findings as f, i (i)}<li>{visible(findingSentence(f))}</li>{/each}
    </ul>
    {#if report.findings.length > FINDINGS}
      <p>… and {report.findings.length - FINDINGS} more in the explorer.</p>
    {/if}
  {/if}
  <h2>Limits of this analysis</h2>
  <ul>
    {#each limitationLines(report) as line, i (i)}<li>{visible(line)}</li>{/each}
  </ul>
</section>

<style>
  .print-summary {
    display: none;
  }

  @media print {
    .print-summary {
      display: block;
      font-size: var(--type-small-size);
      line-height: var(--type-small-line);
      color: var(--text);
    }

    p {
      margin: 0 0 var(--space-8);
    }

    .score strong {
      font-family: var(--font-soundings);
      font-size: var(--type-h2-size);
    }

    .statement,
    .factors {
      color: var(--text-body);
    }

    h2 {
      margin: var(--space-12) 0 var(--space-4);
      font-size: var(--type-body-size);
      break-after: avoid;
    }

    ul {
      margin: 0;
      padding-inline-start: var(--space-16);
    }

    li {
      break-inside: avoid;
      overflow-wrap: anywhere;
    }
  }
</style>
