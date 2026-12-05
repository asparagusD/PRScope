<script lang="ts">
  // The Key as a page (handoff E08b): every mark, what it means and what it does not, the
  // levels, and this report's limitations beside them. Built from the same mark components
  // the plot and the list draw, so it cannot drift from them.
  import Button from '$web/ui/Button.svelte';
  import CautionsBox from '$web/ui/CautionsBox.svelte';
  import { BASES, BASIS_KEY_PHRASE, LEVELS, type Basis } from '$web/ui/marks/basis';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import LevelMark from '$web/ui/marks/LevelMark.svelte';
  import LineStyle from '$web/ui/marks/LineStyle.svelte';
  import NodeMark from '$web/ui/marks/NodeMark.svelte';
  import { LEVEL_FROM } from './score';

  interface Props {
    /** The report's limitations, in its own words (words.ts). */
    limitations: string[];
    onback: () => void;
  }

  let { limitations, onback }: Props = $props();

  const LINE_MEANS: Readonly<Record<Basis, string>> = {
    confirmed: 'The import was found and resolved to a file in this repository.',
    conditional:
      'Found, but it runs only sometimes: inside a function, a try block, TYPE_CHECKING or a lazy import.',
    heuristic: 'Not an import. A test whose file name matches a changed module.',
    'not-analysed':
      'A file PRScope could not read or parse. It has no hop distance, so it sits in its own hatched place.',
  };
  const LEVEL_MEANS = {
    low: `below ${LEVEL_FROM.medium}`,
    medium: `from ${LEVEL_FROM.medium}`,
    high: `from ${LEVEL_FROM.high}. A level is a count of filled cells and a word, never a colour.`,
  } as const;
</script>

<article class="page" aria-labelledby="key-page-title">
  <div class="main">
    <h2 id="key-page-title">Key</h2>
    <p class="lede">
      Every mark on the plot, what it means and what it does not. Line patterns are reserved for
      basis; nothing else is dashed or dotted.
    </p>

    <h3>Lines: why an edge is believed</h3>
    <dl class="rows">
      {#each BASES as basis (basis)}
        <div class="row" data-basis={basis}>
          <dt>
            <span class="swatch"><LineStyle {basis} width={44} /></span>
            <span class="name">{BASIS_KEY_PHRASE[basis]}</span>
          </dt>
          <dd>{LINE_MEANS[basis]}</dd>
        </div>
      {/each}
    </dl>

    <h3>Marks</h3>
    <dl class="rows">
      <div class="row">
        <dt>
          <span class="swatch"><NodeMark kind="source" basis={null} changed box={16} /></span>
          <span class="name">Changed</span>
        </dt>
        <dd>
          Changed in this pull request. Always filled magenta, always at the centre, and named in
          the list.
        </dd>
      </div>
      <div class="row">
        <dt>
          <span class="swatch"><NodeMark kind="source" basis="confirmed" box={16} /></span>
          <span class="name">Source module</span>
        </dt>
        <dd>Upright lettering. The outline carries the basis of its path.</dd>
      </div>
      <div class="row">
        <dt>
          <span class="swatch"><NodeMark kind="test" basis="confirmed" box={16} /></span>
          <span class="name">Test module</span>
        </dt>
        <dd>
          A square, its name set slanted. The word test also appears in the list and the inspector.
        </dd>
      </div>
      <div class="row">
        <dt>
          <span class="swatch"><NodeMark kind="source" basis="confirmed" selected box={24} /></span>
          <span class="name">Selected</span>
        </dt>
        <dd>Its import path to the change is drawn; everything else dims but stays readable.</dd>
      </div>
      <div class="row">
        <dt>
          <span class="swatch"><HopNumeral hops={2} /></span>
          <span class="name">Ring</span>
        </dt>
        <dd>
          The tinted ring of modules two imports away. Ring widths are compressed so deep rings fit;
          counts are not.
        </dd>
      </div>
      <div class="row">
        <dt>
          <span class="swatch bars" aria-hidden="true"><span></span><span></span></span>
          <span class="name">Aggregate count</span>
        </dt>
        <dd>
          In large reports a sector shows a bar per ring. Its length is the number of modules,
          linear.
        </dd>
      </div>
    </dl>
  </div>

  <aside class="side" aria-label="Limits and levels">
    <CautionsBox items={limitations} level={3} />
    <section class="levels" aria-labelledby="key-levels">
      <h3 id="key-levels">Levels</h3>
      <dl>
        {#each LEVELS as level (level)}
          <div>
            <dt><LevelMark {level} /></dt>
            <dd>{LEVEL_MEANS[level]}</dd>
          </div>
        {/each}
      </dl>
    </section>
    <Button variant="secondary" onclick={onback}>Back to the explorer</Button>
  </aside>
</article>

<style>
  .page {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-48);
    min-inline-size: 0;
  }

  @media (min-width: 1024px) {
    .page {
      grid-template-columns: minmax(0, calc(var(--space-96) * 8)) calc(var(--space-96) * 4.5);
    }
  }

  h2 {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
    font-weight: var(--weight-semibold);
  }

  h3 {
    margin: var(--space-24) 0 var(--space-8);
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .lede {
    max-inline-size: 60ch;
    margin: var(--space-8) 0 0;
    font-size: var(--type-read-size);
    line-height: var(--type-read-line);
    color: var(--text-body);
  }

  .rows {
    margin: 0;
  }

  .row {
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
    gap: var(--space-16);
    padding-block: var(--space-12);
    border-block-end: var(--border-hairline) solid var(--rule);
  }

  dt {
    display: flex;
    align-items: center;
    gap: var(--space-16);
    min-inline-size: 0;
  }

  .swatch {
    display: inline-flex;
    align-items: center;
    flex: none;
    inline-size: var(--space-64);
  }

  .bars {
    gap: var(--space-2);
    align-items: end;
  }

  .bars span {
    inline-size: var(--space-4);
    block-size: var(--space-12);
    background: var(--mark);
  }

  .bars span + span {
    block-size: var(--space-8);
  }

  .name {
    font-weight: var(--weight-semibold);
  }

  dd {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  .side {
    display: grid;
    align-content: start;
    justify-items: start;
    gap: var(--space-24);
    min-inline-size: 0;
  }

  .levels {
    inline-size: 100%;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .levels h3 {
    margin-block-start: 0;
  }

  .levels dl {
    display: grid;
    gap: var(--space-8);
    margin: 0;
  }

  .levels dd {
    margin-block-start: var(--space-4);
  }

  @media (forced-colors: active) {
    .bars span {
      forced-color-adjust: none;
      background: CanvasText;
    }
  }
</style>
