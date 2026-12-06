<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import Icon, { type IconName } from './Icon.svelte';
  import Spinner from './Spinner.svelte';

  /** The button attributes callers pass, by name: no spread, so the bundle carries no spread
   *  helper (it brings `<select>` handling along; 600 B gzip on the demo pages, G7). */
  interface Props extends Pick<
    HTMLButtonAttributes,
    'type' | 'disabled' | 'onclick' | 'popovertarget' | 'aria-expanded'
  > {
    /** primary: one per view; secondary: bordered; ghost: borderless; icon: 32 px square. */
    variant?: 'primary' | 'secondary' | 'ghost' | 'icon';
    icon?: IconName;
    /** The accessible name; required for an icon button, which shows no words. */
    label?: string;
    /** Working: the arc shows, aria-busy is set and presses are ignored until it ends. The arc
     *  covers the content, which stays in place, so the button keeps its width (C12.4b). */
    loading?: boolean;
    /** A confirmation's words ("Copied"): stacked under the label so the width holds, shown with
     *  a check while `confirmed`, by a crossfade (storyboard 7). */
    confirmLabel?: string;
    confirmed?: boolean;
    /** A ghost button at a column's start edge: its padding hangs outside the column, so its
     *  words line up with the text above (C12.8, CRITIQUE-2 #14). */
    hang?: boolean;
    children?: Snippet;
  }

  let {
    variant = 'secondary',
    icon,
    label,
    loading = false,
    disabled = false,
    type = 'button',
    onclick,
    confirmLabel,
    confirmed = false,
    hang = false,
    children,
    popovertarget,
    'aria-expanded': expanded,
  }: Props = $props();

  const swapped = $derived(confirmed && confirmLabel !== undefined);

  const name = $derived.by(() => {
    if (variant === 'icon' && !label) throw new Error('Button: an icon button needs a label');
    return variant === 'icon' ? label : undefined;
  });

  function press(event: MouseEvent & { currentTarget: EventTarget & HTMLButtonElement }) {
    if (loading) {
      event.preventDefault();
      return;
    }
    onclick?.(event);
  }
</script>

<button
  {type}
  {popovertarget}
  aria-expanded={expanded}
  class={['button', variant, { hang: hang && variant === 'ghost' }]}
  {disabled}
  aria-label={name}
  aria-busy={loading || undefined}
  onclick={press}
>
  <!-- The arc covers the content, which keeps its place: in an icon button it stands in for the
       icon, in any other it holds the button's width. -->
  {#if loading}<span class="busy"><Spinner /></span>{/if}
  <span class={['content', { swapped }]}>
    <span class="layer" aria-hidden={swapped || undefined}>
      {#if icon}<Icon name={icon} />{/if}
      {#if variant !== 'icon'}<span class="text">{@render children?.()}</span>{/if}
    </span>
    {#if confirmLabel !== undefined}
      <span class="layer confirm" aria-hidden={!swapped || undefined}>
        <Icon name="check" />
        {#if variant !== 'icon'}<span class="text">{confirmLabel}</span>{/if}
      </span>
    {/if}
  </span>
</button>

<style>
  .button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--control-gap);
    block-size: var(--control-height);
    padding: 0 var(--space-12);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
    background: var(--control-fill);
    color: var(--text);
    box-shadow: var(--edge);
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    font-weight: var(--weight-medium);
    line-height: 1;
    white-space: nowrap;
    cursor: pointer;
    transition:
      transform var(--duration-press-release) var(--easing-press),
      background-color var(--duration-hover) var(--easing-hover),
      border-color var(--duration-hover) var(--easing-hover);
  }

  .text {
    min-inline-size: 0;
  }

  .button {
    position: relative;
  }

  /* Both layers share one cell, so the button is as wide as the wider of the two. */
  .content {
    display: grid;
    min-inline-size: 0;
    transition: opacity var(--duration-busy) var(--easing-hover);
  }

  .layer {
    grid-area: 1 / 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--control-gap);
    min-inline-size: 0;
  }

  /* The confirmation cross-fades for a pointer's press; Enter or Space swap it at once (C12.7). */
  .button:not(:focus-visible) .layer {
    transition: opacity var(--duration-copy) var(--easing-hover);
  }

  .confirm,
  .swapped .layer:not(.confirm) {
    opacity: 0;
  }

  .swapped .confirm {
    opacity: 1;
  }

  .busy {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
  }

  .button[aria-busy] .content {
    opacity: 0;
  }

  .primary {
    border-color: var(--control-on-fill);
    background: var(--control-on-fill);
    color: var(--control-on-text);
  }

  /* No box, so no edge: Night's raised highlight would float over the label alone (C12.8). */
  .ghost {
    border-color: transparent;
    background: transparent;
    box-shadow: none;
  }

  /* The padding and the transparent hairline border, so the words sit on the column's edge. */
  .hang {
    margin-inline-start: calc((var(--space-12) + var(--border-hairline)) * -1);
  }

  .icon {
    inline-size: var(--control-height);
    padding: 0;
  }

  @media (hover: hover) and (pointer: fine) {
    .button:hover:enabled:not([aria-busy]) {
      border-color: var(--control-hover-border);
      background: var(--control-hover-fill);
    }

    .ghost:hover:enabled:not([aria-busy]) {
      border-color: transparent;
    }

    .primary:hover:enabled:not([aria-busy]) {
      border-color: var(--control-on-fill);
      background: var(--control-on-hover-fill);
    }
  }

  /* A pointer's press: a key press makes the button :active too, and keys never move anything. */
  .button:active:enabled:not([aria-busy], :focus-visible) {
    transform: scale(var(--press-scale));
    transition-duration: var(--duration-press), var(--duration-hover), var(--duration-hover);
  }

  .secondary:active:enabled:not([aria-busy]),
  .ghost:active:enabled:not([aria-busy]),
  .icon:active:enabled:not([aria-busy]) {
    background: var(--control-press-fill);
  }

  .button:disabled {
    border-color: var(--control-disabled-border);
    background: var(--control-disabled-fill);
    color: var(--control-disabled-text);
    cursor: not-allowed;
  }

  .ghost:disabled {
    border-color: transparent;
    background: transparent;
  }

  .button[aria-busy='true'] {
    cursor: progress;
  }

  /* Forced colours: keep the system pair as given, or the text lands on its own backplate. */
  @media (forced-colors: active) {
    .primary:enabled {
      forced-color-adjust: none;
    }
  }

  @media (pointer: coarse) {
    .button {
      min-block-size: var(--control-height-touch);
    }

    .icon {
      min-inline-size: var(--control-height-touch);
    }
  }
</style>
