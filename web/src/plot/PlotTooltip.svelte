<script lang="ts">
  // One tooltip for the whole plot (C10.3b): the full path, its hops and its basis, beside the
  // hovered or keyboard-focused stop. The same surface as ui/Tooltip.svelte, but anchored to
  // whichever SVG element is current, so 300 marks do not mean 300 popovers.
  import type { Attachment } from 'svelte/attachments';
  import { edgeGap, place, type Side } from '$web/ui/position';
  import { visible } from '$web/ui/text';

  interface Props {
    /** The element to point at; null hides the tooltip. */
    anchor: Element | null;
    /** Plain text lines from the report and the UI; never markup. */
    lines: readonly string[];
    /** Show with no motion: keyboard focus, or a neighbour of a tooltip that just closed. */
    instant: boolean;
  }

  let { anchor, lines, instant }: Props = $props();

  const id = $props.id();
  let side = $state<Side>('top');

  const follow: Attachment<HTMLElement> = (tip) => {
    if (!anchor || lines.length === 0) {
      if (tip.matches(':popover-open')) tip.hidePopover?.();
      return;
    }
    if (!tip.matches(':popover-open')) tip.showPopover?.();
    const box = anchor.getBoundingClientRect();
    const spot = place(
      box,
      { width: tip.offsetWidth, height: tip.offsetHeight },
      { width: innerWidth, height: innerHeight },
      'top',
      'center',
      edgeGap(),
    );
    side = spot.side;
    // In the page's coordinates (the popover is absolute in the top layer), so the tooltip
    // stays beside a focused stop when the page scrolls, with no listener.
    tip.style.top = `${spot.top + scrollY}px`;
    tip.style.left = `${spot.left + scrollX}px`;
    tip.style.setProperty('--aim', `${box.left + box.width / 2 - spot.left}px`);
  };
</script>

<div
  {id}
  class="tooltip"
  role="tooltip"
  popover="manual"
  data-side={side}
  data-motion="fade"
  data-instant={instant || undefined}
  {@attach follow}
>
  {#each lines as line, i (i)}
    <span class={['line', { first: i === 0 }]}>{visible(line)}</span>
  {/each}
</div>

<style>
  .tooltip {
    position: absolute;
    inset: auto;
    margin: 0;
    overflow: visible;
    max-inline-size: min(calc(100vw - 2 * var(--space-8)), calc(var(--space-96) * 4));
    padding: var(--tooltip-pad-block) var(--space-8);
    border: 0;
    border-radius: var(--radius-control);
    background: var(--control-on-fill);
    color: var(--control-on-text);
    font-family: var(--font-lettering);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    overflow-wrap: anywhere;
    pointer-events: none;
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

  .line {
    display: block;
  }

  .first {
    font-family: var(--font-data);
  }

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
