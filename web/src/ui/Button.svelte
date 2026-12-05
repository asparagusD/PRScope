<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import Icon, { type IconName } from './Icon.svelte';
  import Spinner from './Spinner.svelte';

  interface Props extends Omit<HTMLButtonAttributes, 'children'> {
    /** primary: one per view; secondary: bordered; ghost: borderless; icon: 32 px square. */
    variant?: 'primary' | 'secondary' | 'ghost' | 'icon';
    icon?: IconName;
    /** The accessible name; required for an icon button, which shows no words. */
    label?: string;
    /** Working: the arc shows, aria-busy is set and presses are ignored until it ends. */
    loading?: boolean;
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
    children,
    ...rest
  }: Props = $props();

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
  {...rest}
  {type}
  class={['button', variant]}
  {disabled}
  aria-label={name}
  aria-busy={loading || undefined}
  onclick={press}
>
  {#if loading}<Spinner />{/if}
  <!-- 32 px holds one glyph: in an icon button the arc stands in for the icon. -->
  {#if icon && !(loading && variant === 'icon')}<Icon name={icon} />{/if}
  {#if variant !== 'icon'}<span class="text">{@render children?.()}</span>{/if}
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
      transform var(--duration-press) var(--easing-press),
      background-color var(--duration-hover) var(--easing-hover),
      border-color var(--duration-hover) var(--easing-hover);
  }

  .text {
    min-inline-size: 0;
  }

  .primary {
    border-color: var(--control-on-fill);
    background: var(--control-on-fill);
    color: var(--control-on-text);
  }

  .ghost {
    border-color: transparent;
    background: transparent;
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

  .button:active:enabled:not([aria-busy]) {
    transform: scale(var(--press-scale));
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
