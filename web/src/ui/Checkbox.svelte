<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon from './Icon.svelte';
  import Spinner from './Spinner.svelte';

  interface Props {
    checked?: boolean;
    disabled?: boolean;
    /** The change is being applied: the arc follows the label, and the tick stays, so the
     *  box still says whether it is checked (CRITIQUE-1 finding 9). */
    loading?: boolean;
    onchange?: (checked: boolean) => void;
    children: Snippet;
  }

  let {
    checked = $bindable(false),
    disabled = false,
    loading = false,
    onchange,
    children,
  }: Props = $props();
</script>

<!-- A native checkbox, drawn to the handoff (C01 "Checkbox"); "Show tests" is one. -->
<label class={['checkbox', { disabled }]}>
  <span class="box">
    <input
      type="checkbox"
      bind:checked
      {disabled}
      aria-busy={loading || undefined}
      onchange={() => onchange?.(checked)}
    />
    <span class="mark" aria-hidden="true">
      {#if checked}<Icon name="check" size={12} />{/if}
    </span>
  </span>
  <span class="text">{@render children()}</span>
  {#if loading}<Spinner />{/if}
</label>

<style>
  .checkbox {
    display: inline-flex;
    align-items: center;
    gap: var(--space-8);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text);
    cursor: pointer;
    /* WCAG 2.5.8: the label is the target, at least 24 px tall on every pointer. */
    min-block-size: var(--hit-target);
  }

  .box {
    position: relative;
    display: inline-grid;
    flex: none;
    inline-size: var(--checkbox-size);
    block-size: var(--checkbox-size);
    transition: transform var(--duration-press-release) var(--easing-press);
  }

  input {
    appearance: none;
    margin: 0;
    inline-size: 100%;
    block-size: 100%;
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
    background: var(--control-fill);
    cursor: inherit;
    transition:
      background-color var(--duration-hover) var(--easing-hover),
      border-color var(--duration-hover) var(--easing-hover);
  }

  input:checked {
    background: var(--control-on-fill);
  }

  .mark {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    color: var(--control-on-text);
    pointer-events: none;
  }

  .mark :global(.icon) {
    stroke-width: var(--border-strong);
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  @media (hover: hover) and (pointer: fine) {
    .checkbox:not(.disabled):hover input {
      border-color: var(--control-hover-border);
    }

    .checkbox:not(.disabled):hover input:not(:checked) {
      background: var(--control-hover-fill);
    }

    /* A checked box answers the pointer too, like a primary button (CRITIQUE-1 finding 8). */
    .checkbox:not(.disabled):hover input:checked {
      border-color: var(--control-on-hover-fill);
      background: var(--control-on-hover-fill);
    }
  }

  .checkbox:not(.disabled, :has(:focus-visible)):active .box {
    transition-duration: var(--duration-press);
    transform: scale(var(--press-scale));
  }

  .disabled {
    color: var(--control-disabled-text);
    cursor: not-allowed;
  }

  .disabled input {
    border-color: var(--control-disabled-border);
  }

  .disabled input:checked {
    background: var(--control-disabled-text);
  }

  input[aria-busy='true'] {
    cursor: progress;
  }

  @media (pointer: coarse) {
    .checkbox {
      min-block-size: var(--control-height-touch);
    }
  }

  @media (forced-colors: active) {
    input {
      appearance: auto;
    }

    .mark {
      display: none;
    }
  }
</style>
