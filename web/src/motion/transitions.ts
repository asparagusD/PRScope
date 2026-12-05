// Svelte transition functions on our tokens, for elements entering and leaving the page
// (docs/design/MOTION.md). Use `in:` and `out:` with the entry and exit token of the surface:
//   <div in:rise={{ duration: 'toast' }} out:rise={{ duration: 'toast-exit' }}>
// Every one is ease-out, moves only transform, opacity or stroke-dashoffset, and under reduced
// motion becomes an opacity fade of --duration-reduced-fade with no movement.
import type { TransitionConfig } from 'svelte/transition';
import { strokeLength } from './sequencer';
import { isReduced } from './reduced';
import { duration as ms, easing, type DurationName } from './tokens';

export interface MotionParams {
  duration: DurationName;
  delay?: DurationName;
}

// Tokens are read from the document element: a node being added may not be styled yet.
function base({ duration, delay }: MotionParams): TransitionConfig {
  const reduced = isReduced();
  return {
    delay: delay && !reduced ? ms(delay) : 0,
    duration: ms(reduced ? 'reduced-fade' : duration),
    easing: easing('out').fn,
  };
}

function rest(node: Element): number {
  return Number.parseFloat(getComputedStyle(node).opacity) || 1;
}

/** Opacity only: counts, labels, anything that must not move. */
export function fade(node: Element, params: MotionParams): TransitionConfig {
  const o = rest(node);
  return { ...base(params), css: (t) => `opacity: ${t * o}` };
}

/** Up from its own bottom edge by its own height and back out the same way (toasts). */
export function rise(node: Element, params: MotionParams): TransitionConfig {
  const o = rest(node);
  if (isReduced()) return fade(node, params);
  return {
    ...base(params),
    css: (t, u) => `opacity: ${t * o}; transform: translateY(${u * 100}%)`,
  };
}

/** From --press-scale to full size at the origin the stylesheet sets (popovers, dialogs). */
export function grow(node: Element, params: MotionParams): TransitionConfig {
  const o = rest(node);
  if (isReduced()) return fade(node, params);
  const root = document.documentElement;
  const start = Number.parseFloat(getComputedStyle(root).getPropertyValue('--press-scale')) || 1;
  return {
    ...base(params),
    css: (t) => `opacity: ${t * o}; transform: scale(${start + (1 - start) * t})`,
  };
}

/**
 * Draws a stroke from its start (stroke-dashoffset). A dashed or dotted line keeps its pattern:
 * draw a solid copy inside a <mask> and let the mask reveal the patterned line (MOTION.md).
 */
export function drawStroke(node: SVGGeometryElement, params: MotionParams): TransitionConfig {
  if (isReduced()) return fade(node, params);
  const length = strokeLength(node);
  return {
    ...base(params),
    css: (_t, u) => `stroke-dasharray: ${length} ${length}; stroke-dashoffset: ${u * length}`,
  };
}
