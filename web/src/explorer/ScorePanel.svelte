<script lang="ts">
  // Potential change impact (handoff E01 side column, E06 in full): the number out of 100,
  // the level as cells and a word, the ruled scale, and what the score is not, always in
  // view. In full it adds the factor table with every factor (zero points included), the
  // floors, the configuration and how each factor grows. Words come from score.ts, which
  // keeps them equal to the Python reporter's.
  import Button from '$web/ui/Button.svelte';
  import Dialog from '$web/ui/Dialog.svelte';
  import { LEVEL_WORD } from '$web/ui/marks/basis';
  import LevelMark from '$web/ui/marks/LevelMark.svelte';
  import ScoreScale from '$web/ui/ScoreScale.svelte';
  import { visible } from '$web/ui/text';
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import ScorePanel from './ScorePanel.svelte';
  import { METHOD_NOTE, NO_SOURCE_CHANGE, SCORE_STATEMENT, type ScoreModel } from './score';

  interface Props {
    model: ScoreModel | null;
    /** The full explanation (E06) instead of the side-column summary. */
    full?: boolean;
    /** The heading level the surrounding page needs. */
    level?: 2 | 3;
    /** The summary's scale assembles on first sight (C12.4a); passed to ScoreScale. */
    assemble?: boolean;
    go?: boolean;
    onassembled?: () => void;
  }

  let {
    model,
    full = false,
    level = 2,
    assemble = false,
    go = false,
    onassembled,
  }: Props = $props();

  let explaining = $state(false);
  const heading = $derived(`h${level}`);

  /** The short form of RISK_MODEL §1 that stays beside the number in the summary. */
  const IS_NOT =
    'How far this change reaches through imports. It is not the chance that the change contains a defect.';

  const scaleLabel = $derived.by(() => {
    if (!model) return '';
    const parts = model.segments.map((s) => `${s.title} ${s.points}`);
    if (model.lift) parts.push(`floor ${model.lift.to - model.lift.from}`);
    return `Score ${model.score} of 100, level ${LEVEL_WORD[model.level]}: ${parts.join(', ') || 'no factor scored'}.`;
  });
  const bands = $derived(
    model
      ? model.bands.map((b) => ({
          label: LEVEL_WORD[b.level],
          from: b.from,
          to: b.to,
          current: b.level === model.level,
        }))
      : [],
  );
  const segments = $derived(
    model
      ? model.segments.map((s) => ({
          key: s.id,
          // Beside the factor table (the full panel) a segment carries its factor's number, as
          // E06; in the side column nothing in view decodes a number, so it carries its points,
          // which add up to the score (C12.8, CRITIQUE-2 #4).
          label: full ? String(s.index) : String(s.points),
          name: s.title,
          points: s.points,
          start: s.start,
        }))
      : [],
  );
  const scored = $derived(model !== null && !model.unscored);
</script>

<section class={['score', { full }]} aria-label="Potential change impact">
  <svelte:element this={heading} class="title">Potential change impact</svelte:element>
  {#if model === null}
    <p class="note">This report has no score.</p>
  {:else}
    <p class="figure">
      {#if model.lowerBound}<span class="bound">at least</span>{/if}
      <span class="number">{model.score}</span>
      <span class="out-of">/ 100</span>
      <LevelMark level={model.level} />
    </p>
    {#if !full}<p class="note">{IS_NOT}</p>{/if}
    <!-- Unscored, the note says why the scale is empty (E10a draws the scale empty). -->
    {#if !scored}<p class="note">{NO_SOURCE_CHANGE}</p>{/if}
    <ScoreScale
      {segments}
      lift={model.lift}
      score={model.score}
      {bands}
      label={scaleLabel}
      assemble={assemble && !full && scored}
      {go}
      {onassembled}
    />

    {#if full}
      <p class="statement">{SCORE_STATEMENT}</p>
      <p class="config">
        Configuration: {model.configuration}.{#if model.customWeights}
          These weights come from the repository's configuration, not PRScope's defaults.{/if}
      </p>
      {#if scored}
        <table class="factors">
          <caption><VisuallyHidden>Factors of the score</VisuallyHidden></caption>
          <thead>
            <tr>
              <th scope="col" class="num"><VisuallyHidden>Number</VisuallyHidden></th>
              <th scope="col" class="name">Factor</th>
              <th scope="col" class="value">Raw value</th>
              <th scope="col" class="value">Full at</th>
              <th scope="col" class="value">Weight</th>
              <th scope="col" class="value">Points</th>
            </tr>
          </thead>
          <tbody>
            {#each model.rows as row (row.id)}
              <tr data-factor={row.id} data-points={row.points}>
                <td class="num">{row.index}</td>
                <th scope="row" class="name">
                  <span class="factor">{row.title}</span>
                  <span class="reason">{visible(row.reason)}</span>
                  {#if row.inputs.length > 0}
                    <span class="inputs">Inputs: {visible(row.inputs.join(', '))}</span>
                  {/if}
                </th>
                <td class="value">{row.raw}</td>
                <td class="value">{row.saturation}</td>
                <td class="value">{row.weight}</td>
                <td class="value points">{row.points}</td>
              </tr>
            {/each}
          </tbody>
          <tfoot>
            <tr>
              <td></td>
              <th scope="row" class="name">{model.lift ? 'Sum of factors' : 'Total'}</th>
              <td></td>
              <td></td>
              <td class="value">{model.rows.reduce((t, r) => t + r.weight, 0)}</td>
              <td class="value points">{model.preFloor}</td>
            </tr>
            {#if model.lift}
              <tr>
                <td></td>
                <th scope="row" class="name">Floor lift</th>
                <td></td>
                <td></td>
                <td></td>
                <td class="value points">{model.lift.to - model.lift.from}</td>
              </tr>
              <tr>
                <td></td>
                <th scope="row" class="name">Score</th>
                <td></td>
                <td></td>
                <td></td>
                <td class="value points">{model.score}</td>
              </tr>
            {/if}
          </tfoot>
        </table>
        <p class="method">
          {model.floors.length > 0 ? model.floors.join(' ') : 'No floor applied.'}
          {METHOD_NOTE}
        </p>
      {/if}
    {:else if scored}
      <div class="more">
        <!-- E01: a 13 px underlined link that opens the score dialog. -->
        <button type="button" class="explain" onclick={() => (explaining = true)}>
          Explain the score
        </button>
        <span class="count">{model.rows.length} factors</span>
      </div>
      {#if model.floors.length > 0}<p class="note">{model.floors.join(' ')}</p>{/if}
    {/if}
  {/if}
</section>

{#if model && !full}
  <Dialog bind:open={explaining} title="Potential change impact" reading>
    {#if explaining}<ScorePanel {model} full level={3} />{/if}
    {#snippet actions()}
      <!-- E06: an icon button, named Close. -->
      <Button variant="icon" icon="close" label="Close" onclick={() => (explaining = false)} />
    {/snippet}
  </Dialog>
{/if}

<style>
  .score {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .full {
    border-block-start: 0;
    padding-block-start: 0;
  }

  .title {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  /* In the dialog its title is the dialog's (E06), so the panel's own is not repeated. */
  .full .title {
    display: none;
  }

  .figure {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--space-8);
    margin: 0;
  }

  .number {
    font-family: var(--font-soundings);
    font-size: var(--type-score-size);
    line-height: var(--type-score-line);
    font-weight: var(--weight-soundings);
    font-variant-numeric: tabular-nums lining-nums;
  }

  /* E06's numeral: the display size, beside a 20 px title. */
  .full .number {
    font-size: var(--type-display-size);
    line-height: var(--type-display-line);
  }

  .out-of,
  .count {
    font-family: var(--font-data);
    font-size: var(--type-small-size);
    color: var(--text-secondary);
  }

  .bound {
    font-size: var(--type-small-size);
    color: var(--text-secondary);
  }

  .note,
  .statement,
  .config,
  .method {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  .statement {
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    color: var(--text);
  }

  .config,
  .method {
    color: var(--text-secondary);
  }

  .more {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-8);
  }

  .explain {
    padding: 0;
    border: 0;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: var(--type-small-size);
    text-decoration: underline;
    cursor: pointer;
  }

  .explain:focus-visible {
    outline: var(--focus-width) solid var(--focus);
    outline-offset: var(--focus-offset);
  }

  /* C03 "Text link": hover is a 2 px underline, active the body ink (G7 round 17). */
  @media (hover: hover) and (pointer: fine) {
    .explain:hover {
      text-decoration-thickness: var(--space-2);
    }
  }

  .explain:active {
    color: var(--text-body);
  }

  .factors {
    inline-size: 100%;
    border-collapse: collapse;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
  }

  .factors th,
  .factors td {
    padding: var(--space-8) var(--space-4);
    border-block-end: var(--border-hairline) solid var(--rule);
    vertical-align: top;
    text-align: start;
    font-weight: var(--weight-regular);
  }

  .factors thead th {
    border-block-end-color: var(--border-strong-color);
    color: var(--text-secondary);
    font-size: var(--type-micro-size);
    white-space: nowrap;
  }

  /* On a phone the headers may take two lines ("Raw / value"), so the four number columns fit
     the dialog without a sideways scroll (C12.8, CRITIQUE-2 #6). */
  @media (max-width: 599px) {
    .factors thead th,
    .factors thead .value {
      white-space: normal;
    }
  }

  .factors .value {
    text-align: end;
    font-family: var(--font-data);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .factors thead .value {
    font-family: var(--font-lettering);
  }

  .factors .points {
    font-family: var(--font-soundings);
    font-weight: var(--weight-semibold);
    color: var(--text);
  }

  .factors .num {
    inline-size: var(--space-16);
    color: var(--text-secondary);
  }

  .factor {
    display: block;
    font-weight: var(--weight-semibold);
    color: var(--text);
  }

  /* A path or an input list may break anywhere, so it never sets the table's width: the four
     number columns stay in the dialog on a phone (C12.8, CRITIQUE-2 #6). */
  .reason,
  .inputs {
    display: block;
    color: var(--text-body);
    overflow-wrap: anywhere;
  }

  .inputs {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
    overflow-wrap: anywhere;
  }

  .factors tfoot th {
    font-weight: var(--weight-semibold);
  }

  .factors tfoot th,
  .factors tfoot td {
    border-block-end: 0;
  }
</style>
