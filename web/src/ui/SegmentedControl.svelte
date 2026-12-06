<script lang="ts" module>
  import type { IconName } from './Icon.svelte';

  export interface Segment {
    value: string;
    label: string;
    icon?: IconName;
    disabled?: boolean;
  }
</script>

<script lang="ts">
  import Icon from './Icon.svelte';
  import Spinner from './Spinner.svelte';

  interface Props {
    /** The group's name, e.g. "View" for Plot · List, "Theme" for Day · Night. */
    label: string;
    options: Segment[];
    value: string;
    /** The segment whose view is still being prepared, if any. */
    loading?: string;
    disabled?: boolean;
    onchange?: (value: string) => void;
  }

  let {
    label,
    options,
    value = $bindable(),
    loading,
    disabled = false,
    onchange,
  }: Props = $props();

  function choose(next: string) {
    if (next === value) return;
    value = next;
    onchange?.(next);
  }
</script>

<!-- Pressed buttons in a group (C01 "Segmented"). The switch itself never animates (D02). -->
<div class={['segmented', { disabled }]} role="group" aria-label={label}>
  {#each options as option (option.value)}
    {@const busy = loading === option.value}
    <button
      type="button"
      class="segment"
      aria-pressed={option.value === value}
      aria-busy={busy || undefined}
      disabled={disabled || option.disabled}
      onclick={() => !busy && choose(option.value)}
    >
      {#if busy}<Spinner />{/if}
      {#if option.icon}<Icon name={option.icon} size={14} />{/if}
      {option.label}
    </button>
  {/each}
</div>

<style>
  .segmented {
    display: inline-flex;
    gap: var(--space-2);
    block-size: var(--control-height);
    padding: var(--space-2);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
  }

  .segmented.disabled {
    border-color: var(--control-disabled-border);
  }

  .segment {
    display: inline-flex;
    align-items: center;
    gap: var(--control-gap);
    padding: 0 var(--space-12);
    border: 0;
    border-radius: var(--radius-segment);
    background: transparent;
    color: var(--text);
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    font-weight: var(--weight-medium);
    white-space: nowrap;
    cursor: pointer;
    transition: transform var(--duration-press-release) var(--easing-press);
  }

  .segment[aria-pressed='true'] {
    background: var(--control-on-fill);
    color: var(--control-on-text);
  }

  @media (hover: hover) and (pointer: fine) {
    .segment[aria-pressed='false']:hover:enabled {
      background: var(--control-hover-fill);
    }
  }

  .segment:active:enabled:not([aria-busy], :focus-visible) {
    transition-duration: var(--duration-press);
    transform: scale(var(--press-scale));
  }

  /* The ring sits inside the segment, as on rows and tabs: at the usual 2 px outside it would
     lie on the group's own border and read as part of it; on the pressed (ink) segment it is
     drawn in the ground colour, so focus never looks like pressed (C12.8, CRITIQUE-2 #24). */
  .segment:focus-visible {
    outline-offset: calc(-1 * (var(--focus-width) + var(--space-2)));
  }

  .segment[aria-pressed='true']:focus-visible {
    outline-color: var(--control-on-text);
  }

  .segment:disabled {
    color: var(--control-disabled-text);
    cursor: not-allowed;
  }

  /* Still shows which view is chosen, without reading as enabled (CRITIQUE-1 finding 10). */
  .segment[aria-pressed='true']:disabled {
    background: var(--control-disabled-fill);
    color: var(--control-disabled-text);
  }

  .segment[aria-busy='true'] {
    cursor: progress;
  }

  @media (pointer: coarse) {
    .segmented {
      block-size: var(--control-height-touch);
    }
  }

  @media (forced-colors: active) {
    .segment[aria-pressed='true'] {
      forced-color-adjust: none;
    }

    .segment[aria-pressed='true']:focus-visible {
      outline-color: Highlight;
    }
  }
</style>
