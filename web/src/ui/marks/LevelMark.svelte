<script lang="ts">
  import { LEVELS, LEVEL_WORD, type Level } from './basis';

  let { level }: { level: Level } = $props();

  const filled = $derived.by(() => {
    const index = LEVELS.indexOf(level);
    if (index < 0) throw new Error(`LevelMark: unknown level ${String(level)}`);
    return index + 1;
  });
</script>

<!-- Levels carry no hue: three cells filled 1, 2 or 3, plus the word (ADR-0035). -->
<span
  class="level"
  data-level={level}
  role="img"
  aria-label="Level {LEVEL_WORD[level]}, {filled} of {LEVELS.length}"
>
  <span class="cells" aria-hidden="true">
    {#each LEVELS as cell, i (cell)}
      <span class={['cell', { on: i < filled }]}></span>
    {/each}
  </span>
  <span class="word" aria-hidden="true">{LEVEL_WORD[level]}</span>
</span>

<style>
  .level {
    display: inline-flex;
    align-items: center;
    gap: var(--level-label-gap);
  }

  .cells {
    display: inline-flex;
    gap: var(--level-cell-gap);
  }

  .cell {
    inline-size: var(--level-cell);
    block-size: var(--level-cell);
    border: var(--level-cell-border) solid var(--level-filled);
    background: var(--level-empty);
  }

  .cell.on {
    background: var(--level-filled);
  }

  .word {
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
    color: var(--text);
  }

  @media (forced-colors: active) {
    .cell.on {
      forced-color-adjust: none;
      background: CanvasText;
    }
  }
</style>
