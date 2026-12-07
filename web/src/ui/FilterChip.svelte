<script lang="ts">
  import { BASIS_WORD, requireBasis, type Basis } from './marks/basis';
  import LineStyle from './marks/LineStyle.svelte';
  import Spinner from './Spinner.svelte';

  interface Props {
    basis: Basis;
    /** How many items carry this basis; zero stays visible. */
    count: number;
    /** Shown: pressed. Hiding a basis is a filter, never a claim about it. */
    pressed?: boolean;
    disabled?: boolean;
    loading?: boolean;
    onchange?: (pressed: boolean) => void;
  }

  let {
    basis,
    count,
    pressed = $bindable(true),
    disabled = false,
    loading = false,
    onchange,
  }: Props = $props();

  const checked = $derived(requireBasis(basis, 'FilterChip'));

  function toggle() {
    if (loading) return;
    pressed = !pressed;
    onchange?.(pressed);
  }
</script>

<button
  type="button"
  class="chip"
  data-basis={checked}
  aria-pressed={pressed}
  aria-busy={loading || undefined}
  {disabled}
  onclick={toggle}
>
  {#if loading}<Spinner />{/if}
  <LineStyle basis={checked} width={20} />
  <span class="word">{BASIS_WORD[checked]}</span>
  <span class="count">{count}</span>
</button>

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--control-gap);
    block-size: var(--chip-height);
    padding: 0 var(--space-8);
    border: var(--border-hairline) solid var(--border-strong-color);
    border-radius: var(--radius-control);
    background: var(--control-chip-fill);
    color: var(--text);
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    white-space: nowrap;
    cursor: pointer;
    transition:
      transform var(--duration-press-release) var(--easing-press),
      background-color var(--duration-hover) var(--easing-hover),
      border-color var(--duration-hover) var(--easing-hover);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  /* Not drawn in the handoff (§8): a hidden basis keeps its pattern and word, quieter, and
     its word is struck through, so hiding reads as a choice, never as "not available"
     (CRITIQUE-1 finding 4). The border stays at 3:1; only disabled drops to the rule. */
  .chip[aria-pressed='false'] {
    border-color: var(--chip-border);
    background: transparent;
    color: var(--text-secondary);
  }

  /* The word, not the count: a struck 0 reads as the empty-set sign. */
  .chip[aria-pressed='false'] .word {
    text-decoration: line-through;
  }

  @media (hover: hover) and (pointer: fine) {
    .chip:hover:enabled:not([aria-busy]) {
      border-color: var(--control-hover-border);
      background: var(--control-hover-fill);
    }
  }

  .chip:active:enabled:not([aria-busy], :focus-visible) {
    transition-duration: var(--duration-press), var(--duration-hover), var(--duration-hover);
    transform: scale(var(--press-scale));
  }

  .chip:disabled {
    border-color: var(--control-disabled-border);
    background: transparent;
    color: var(--text-disabled);
    cursor: not-allowed;
  }

  .chip:disabled .word {
    text-decoration: none;
  }

  .chip[aria-busy='true'] {
    cursor: progress;
  }

  @media (pointer: coarse) {
    .chip {
      min-block-size: var(--control-height-touch);
    }
  }
</style>
