<script lang="ts">
  import type { Snippet } from 'svelte';
  import Spinner from './Spinner.svelte';

  interface Props {
    checked?: boolean;
    disabled?: boolean;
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

  const id = $props.id();

  function toggle() {
    if (loading) return;
    checked = !checked;
    onchange?.(checked);
  }
</script>

<!-- Settings only: the toolbar's "Show tests" is a Checkbox since CD1.4 (C03). -->
<span class={['switch', { disabled }]}>
  <button
    type="button"
    role="switch"
    class="track"
    aria-checked={checked}
    aria-labelledby={id}
    aria-busy={loading || undefined}
    {disabled}
    onclick={toggle}
  >
    <span class="thumb">
      {#if loading}<Spinner />{/if}
    </span>
  </button>
  <span class="text" {id}>{@render children()}</span>
</span>

<style>
  .switch {
    display: inline-flex;
    align-items: center;
    gap: var(--space-8);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text);
  }

  .track {
    position: relative;
    flex: none;
    inline-size: var(--switch-width);
    block-size: var(--switch-height);
    padding: 0;
    border: var(--border-hairline) solid var(--border-strong-color);
    border-radius: calc(var(--switch-height) / 2);
    background: var(--control-fill);
    cursor: pointer;
    transition:
      transform var(--duration-press-release) var(--easing-press),
      background-color var(--duration-hover) var(--easing-hover);
  }

  /* The button is the only target (the text is a label by id, not a <label>): its hit area
     reaches 24 px on every pointer and 44 px on a coarse one (WCAG 2.5.8). It is placed from
     the padding box, inside the 1 px border, hence the extra hairline. */
  .track::before {
    content: '';
    position: absolute;
    inset-inline: 0;
    inset-block: calc((var(--switch-height) - var(--hit-target)) / 2 - var(--border-hairline));
  }

  .thumb {
    position: absolute;
    inset-block-start: var(--switch-inset);
    inset-inline-start: var(--switch-inset);
    display: grid;
    place-items: center;
    inline-size: var(--switch-thumb);
    block-size: var(--switch-thumb);
    border-radius: var(--radius-disc);
    background: var(--border-control);
    color: var(--text);
  }

  /* The thumb slides when a pointer flips the switch; a key flips it at once (ADR-0048). */
  .track:not(:focus-visible) .thumb {
    transition: translate var(--duration-press) var(--easing-press);
  }

  .track[aria-checked='true'] {
    background: var(--control-on-fill);
  }

  .track[aria-checked='true'] .thumb {
    translate: var(--switch-travel) 0;
    background: var(--control-on-text);
  }

  @media (hover: hover) and (pointer: fine) {
    .track[aria-checked='false']:hover:enabled {
      background: var(--control-hover-fill);
    }

    /* An on switch answers the pointer too, like a primary button (CRITIQUE-1 finding 8). */
    .track[aria-checked='true']:hover:enabled:not([aria-busy]) {
      background: var(--control-on-hover-fill);
    }
  }

  .track:active:enabled:not([aria-busy], :focus-visible) {
    transition-duration: var(--duration-press), var(--duration-hover);
    transform: scale(var(--press-scale));
  }

  .disabled {
    color: var(--control-disabled-text);
  }

  .track:disabled {
    border-color: var(--control-disabled-border);
    cursor: not-allowed;
  }

  .track:disabled[aria-checked='true'] {
    background: var(--control-disabled-text);
  }

  .track[aria-busy='true'] {
    cursor: progress;
  }

  @media (pointer: coarse) {
    .switch {
      min-block-size: var(--control-height-touch);
    }

    .track::before {
      inset-block: calc(
        (var(--switch-height) - var(--hit-target-touch)) / 2 - var(--border-hairline)
      );
    }
  }

  @media (forced-colors: active) {
    .thumb {
      forced-color-adjust: none;
      background: ButtonText;
    }
  }
</style>
