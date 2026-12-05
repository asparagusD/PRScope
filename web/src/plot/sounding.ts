// The sounding (C12.2, ADR-0048, docs/design/MOTION_PLAN.md row 1): on the explorer's first
// paint the plot appears ring by ring, from the change outward, in hop order. Hop order is the
// order the engine found the modules in (breadth-first from the changed files), so the motion
// shows a real order. Inside a ring nothing is ordered: the report has no order there, so a
// ring's marks, rule, label and count all appear together. The plot marks each layer of ring k
// with data-sound="k"; this file only reads the layout and builds the one step.
import type { Step } from '$web/motion/sequencer';
import type { Layout } from './layout';

/** The rings in the order they appear: 0 (the change), then every ring band outward. */
export function soundingOrder(layout: Layout): number[] {
  return [0, ...layout.rings.map((band) => band.ring)];
}

/** One step: each ring's layers as a group, their starts spread over a fixed span. */
export function soundingSteps(root: ParentNode, order: readonly number[]): Step[] {
  const groups = order.map((ring) => [...root.querySelectorAll(`[data-sound="${ring}"]`)]);
  return [
    {
      targets: groups.filter((group) => group.length > 0),
      from: { opacity: 0 },
      to: { opacity: 1 },
      duration: 'sounding-ring',
      easing: 'out',
      spread: 'sounding-spread',
    },
  ];
}
