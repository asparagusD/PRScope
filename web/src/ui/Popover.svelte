<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import { byPointer, watchIntent } from '$web/motion/intent';
  import Button from './Button.svelte';
  import type { IconName } from './Icon.svelte';
  import { edgeGap, place } from './position';

  interface Props {
    /** The trigger's words; with `variant="icon"` its accessible name. */
    label: string;
    variant?: 'secondary' | 'ghost' | 'icon';
    icon?: IconName;
    /** The surface's heading, e.g. "Filter by basis". */
    title: string;
    open?: boolean;
    /** The Key's popover: wide enough for its two columns (E08a, 380 px). */
    wide?: boolean;
    children: Snippet;
  }

  let {
    label,
    variant = 'secondary',
    icon,
    title,
    open = $bindable(false),
    wide = false,
    children,
  }: Props = $props();

  const id = $props.id();
  let invoker: HTMLElement | null = null;

  /** Native auto popover: Escape and a click outside close it, focus returns to the trigger. */
  const surface: Attachment<HTMLElement> = (node) => {
    invoker = document.querySelector<HTMLElement>(`[popovertarget="${CSS.escape(id)}"]`);
    const ontoggle = (event: Event) => {
      open = (event as ToggleEvent).newState === 'open';
      if (!open || !invoker) return;
      const spot = place(
        invoker.getBoundingClientRect(),
        { width: node.offsetWidth, height: node.offsetHeight }, // unscaled by the entry
        { width: innerWidth, height: innerHeight },
        'bottom',
        // E08a: the Key's wide popover shares the Key button's right edge.
        wide ? 'end' : 'start',
        edgeGap(),
      );
      node.style.top = `${spot.top}px`;
      node.style.left = `${spot.left}px`;
      node.dataset['side'] = spot.side;
    };
    // Only a pointer animates (ADR-0048): the trigger by Enter or Space, and Escape, open and
    // close it at once; a pointer on the trigger or outside it lets it grow and fade (C12.7).
    const onbeforetoggle = () => node.toggleAttribute('data-instant', !byPointer(document.body));
    // Tab past its last control closes it, so it never covers the control that takes focus
    // (WCAG 2.4.11); back to its trigger, or out of the window, it stays.
    const onfocusout = ({ relatedTarget: to }: FocusEvent) => {
      if (to instanceof Node && to !== invoker && !node.contains(to)) node.hidePopover?.();
    };
    const unwatch = watchIntent();
    node.addEventListener('beforetoggle', onbeforetoggle);
    node.addEventListener('toggle', ontoggle);
    node.addEventListener('focusout', onfocusout);
    return () => {
      unwatch();
      node.removeEventListener('beforetoggle', onbeforetoggle);
      node.removeEventListener('toggle', ontoggle);
      node.removeEventListener('focusout', onfocusout);
    };
  };
</script>

<!-- popovertarget works without JavaScript; the script only places the surface. -->
<Button
  {variant}
  {icon}
  label={variant === 'icon' ? label : undefined}
  popovertarget={id}
  aria-expanded={open}
>
  {label}
</Button>
<div
  {id}
  class={['popover', { wide }]}
  popover="auto"
  role="dialog"
  data-motion="fade"
  aria-labelledby="{id}-title"
  {@attach surface}
>
  <h2 class="title" id="{id}-title">{title}</h2>
  {@render children()}
</div>

<style>
  .popover {
    position: fixed;
    inset: auto;
    margin: 0;
    inline-size: min(var(--popover-width), calc(100vw - 2 * var(--space-8)));
    max-block-size: calc(100vh - 2 * var(--space-8));
    overflow: auto;
    padding: var(--space-12) var(--popover-pad-inline);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-surface);
    background: var(--surface-raised);
    box-shadow: var(--shadow), var(--edge);
    color: var(--text);
    /* Grows from its trigger's corner; leaves faster than it came (handoff §1). */
    opacity: 0;
    transform: scale(var(--press-scale));
    transform-origin: 0 0;
    transition:
      opacity var(--duration-exit) var(--ease-out),
      transform var(--duration-exit) var(--ease-out),
      overlay var(--duration-exit) allow-discrete,
      display var(--duration-exit) allow-discrete;
  }

  .popover:popover-open {
    opacity: 1;
    transform: none;
    transition-duration: var(--duration-popover);
  }

  @starting-style {
    .popover:popover-open {
      opacity: 0;
      transform: scale(var(--press-scale));
    }
  }

  /* Opened or closed by a key: the end state at once (the reduced-motion fade still applies). */
  .popover:global([data-instant]),
  .popover:global([data-instant]):popover-open {
    transition-duration: var(--duration-none);
  }

  /* data-side is set by the placement script, so Svelte cannot see it in the markup. */
  .popover:global([data-side='top']) {
    transform-origin: 0 100%;
  }

  .title {
    margin: 0 0 var(--control-gap);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  @media (forced-colors: active) {
    .popover {
      border-color: CanvasText;
    }
  }

  /* E08a: the Key's popover pads 14 by 16 and rules its title, as the Key block does. */
  .popover.wide {
    inline-size: min(var(--popover-wide-width), calc(100vw - 2 * var(--space-8)));
    padding: var(--popover-pad-inline) var(--space-16);
    /* It grows from the Key button's corner, its right edge (E08a). */
    transform-origin: 100% 0;
  }

  .popover.wide:global([data-side='top']) {
    transform-origin: 100% 100%;
  }

  .wide .title {
    padding-block-start: var(--control-gap);
    border-block-start: var(--border-ink) solid var(--border-strong-color);
  }
</style>
