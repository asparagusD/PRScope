<script lang="ts">
  // Potential change impact on a real sample (handoff E06): the side-column summary and the
  // full explanation. ?sample=<name> picks the sample; ?floor=1 shows a constructed floor
  // case (labelled), built from deleted-module with its factors scaled down to 12 points.
  import { checkReport } from '$web/explorer/data/read';
  import type { Report } from '$web/explorer/data/report.gen';
  import { scoreModel } from '$web/explorer/score';
  import ScorePanel from '$web/explorer/ScorePanel.svelte';

  const SAMPLES = import.meta.glob<unknown>('../samples/*.json', {
    eager: true,
    import: 'default',
  });
  const params = new URLSearchParams(location.search);
  const wanted = params.get('sample') ?? 'prscope-c8';
  const floor = params.get('floor') === '1';
  const sample = floor
    ? 'deleted-module'
    : `../samples/${wanted}.json` in SAMPLES
      ? wanted
      : 'prscope-c8';
  const read = checkReport(SAMPLES[`../samples/${sample}.json`]);

  /** The floor case: real factors and floor from deleted-module, points scaled to 12. */
  function lifted(report: Report): Report {
    const risk = report.risk;
    if (!risk) return report;
    const points: Record<string, number> = { direct_reach: 8, change_breadth: 4 };
    return {
      ...report,
      risk: {
        ...risk,
        factors: risk.factors.map((f) => ({ ...f, points: points[f.id] ?? 0 })),
        pre_floor: 12,
        score: 30,
        level: 'medium',
      },
    };
  }
  const model = read.ok ? scoreModel(floor ? lifted(read.report) : read.report) : null;
</script>

<section aria-labelledby="sheet-score" class="sheet">
  <h2 id="sheet-score">
    Score: {floor ? 'constructed floor case (demo, from deleted-module)' : sample}
  </h2>
  {#if read.ok}
    <div class="grid">
      <div class="side"><ScorePanel {model} level={3} /></div>
      <div class="full"><ScorePanel {model} full level={3} /></div>
    </div>
  {:else}
    <p>The sample did not pass the contract.</p>
  {/if}
</section>

<style>
  .grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-48);
  }

  @media (min-width: 1024px) {
    .grid {
      grid-template-columns: calc(var(--space-96) * 3.5) minmax(0, calc(var(--space-96) * 6.5));
    }
  }
</style>
