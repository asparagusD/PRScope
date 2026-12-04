<script lang="ts" module>
  // Once one tooltip has shown, its neighbours show at once (handoff motion: "instant for
  // neighbours"). Shared by every tooltip on the page.
  let lastHidden = Number.NEGATIVE_INFINITY;
</script>

<script lang="ts">
  import type { Snippet } from 'svelte';
  import { createAttachmentKey, type Attachment } from 'svelte/attachments';
  import { visible } from './text';
  import { cssPx, edgeGap, place, type Side } from './position';

  interface Props {
    /** Plain text from the report or the UI; never markup. */
    text: string;
    side?: Side;
    /** The trigger: spread `trigger` onto one focusable element. */
    children: Snippet<[Record<string | symbol, unknown>]>;
  }

  let { text, side = 'top', children }: Props = $props();

  const id = $props.id();
  let open = $state(false);
  let placed = $state<Side>('top');
  let instant = $state(false);
  let tip: HTMLElement | undefined;
  let anchor: HTMLElement | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;

  /** `neighbour`: a neighbour of a tooltip that just closed shows with no motion (storyboard 7). */
  function show(neighbour = false) {
    clearTimeout(timer);
    if (!tip || !anchor || open) return;
    instant = neighbour;
    tip.showPopover?.();
    open = true;
    // Layout size, not the bounding box: the entry scale would shrink the box by 3 %.
    const spot = place(
      anchor.getBoundingClientRect(),
      { width: tip.offsetWidth, height: tip.offsetHeight },
      { width: innerWidth, height: innerHeight },
      side,
      'center',
      edgeGap(),
    );
    placed = spot.side;
    tip.style.top = `${spot.top}px`;
    tip.style.left = `${spot.left}px`;
    // When the box is clamped to the viewport, its pointer still aims at the trigger.
    const centre = anchor.getBoundingClientRect();
    tip.style.setProperty('--aim', `${centre.left + centre.width / 2 - spot.left}px`);
  }

  function hide() {
    clearTimeout(timer);
    if (!open) return;
    tip?.hidePopover?.();
    open = false;
    lastHidden = performance.now();
  }

  function later() {
    clearTimeout(timer);
    const delay = cssPx('--duration-tooltip-delay', 400);
    const neighbour = performance.now() - lastHidden < delay;
    if (neighbour) show(true);
    else timer = setTimeout(show, delay);
  }

  const wire: Attachment<HTMLElement> = (node) => {
    anchor = node;
    const leave = (event: PointerEvent) => {
      if (!(event.relatedTarget instanceof Node && tip?.contains(event.relatedTarget))) hide();
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && open) {
        event.stopPropagation();
        hide();
      }
    };
    node.addEventListener('pointerenter', later);
    node.addEventListener('pointerleave', leave);
    const focus = () => show();
    node.addEventListener('focus', focus);
    node.addEventListener('blur', hide);
    node.addEventListener('keydown', key);
    return () => {
      clearTimeout(timer);
      node.removeEventListener('pointerenter', later);
      node.removeEventListener('pointerleave', leave);
      node.removeEventListener('focus', focus);
      node.removeEventListener('blur', hide);
      node.removeEventListener('keydown', key);
    };
  };

  const surface: Attachment<HTMLElement> = (node) => {
    tip = node;
    node.addEventListener('pointerleave', hide);
    return () => node.removeEventListener('pointerleave', hide);
  };

  const trigger = { 'aria-describedby': id, [createAttachmentKey()]: wire };
</script>

{@render children(trigger)}
<div
  {id}
  class="tooltip"
  role="tooltip"
  popover="manual"
  data-side={placed}
  data-motion="fade"
  data-instant={instant || undefined}
  {@attach surface}
>
  {visible(text)}
</div>

<style>
  .tooltip {
    position: fixed;
    inset: auto;
    margin: 0;
    overflow: visible;
    max-inline-size: min(calc(100vw - 2 * var(--space-8)), calc(var(--space-96) * 4));
    padding: var(--tooltip-pad-block) var(--space-8);
    border: 0;
    border-radius: var(--radius-control);
    background: var(--control-on-fill);
    color: var(--control-on-text);
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    overflow-wrap: anywhere;
    /* Grows from the side that faces the trigger; leaves faster than it came (storyboard 7). */
    opacity: 0;
    transform: scale(var(--press-scale));
    transform-origin: 50% 100%;
    transition:
      opacity var(--duration-tooltip-exit) var(--ease-out),
      transform var(--duration-tooltip-exit) var(--ease-out),
      overlay var(--duration-tooltip-exit) allow-discrete,
      display var(--duration-tooltip-exit) allow-discrete;
  }

  .tooltip:popover-open {
    opacity: 1;
    transform: none;
    transition-duration: var(--duration-tooltip);
  }

  @starting-style {
    .tooltip:popover-open {
      opacity: 0;
      transform: scale(var(--press-scale));
    }
  }

  .tooltip[data-side='bottom'] {
    transform-origin: 50% 0;
  }

  .tooltip[data-instant] {
    transition-duration: var(--duration-none);
  }

  /* The pointer: a square turned 45°, half of it outside the box, toward the trigger. */
  .tooltip::after {
    content: '';
    position: absolute;
    inset-inline-start: calc(var(--aim, 50%) - var(--tooltip-arrow) / 2);
    inline-size: var(--tooltip-arrow);
    block-size: var(--tooltip-arrow);
    background: inherit;
    rotate: 45deg;
  }

  .tooltip[data-side='top']::after {
    inset-block-end: calc(var(--tooltip-arrow) / -2);
  }

  .tooltip[data-side='bottom']::after {
    inset-block-start: calc(var(--tooltip-arrow) / -2);
  }

  @media (forced-colors: active) {
    .tooltip {
      border: var(--border-hairline) solid CanvasText;
    }
  }
</style>
