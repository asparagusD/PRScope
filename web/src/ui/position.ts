// Places a floating surface beside its trigger, inside the viewport. Shared by Tooltip and
// Popover; the browser's top layer holds them, so `fixed` coordinates are viewport ones.

export type Side = 'top' | 'bottom';

export interface Placement {
  top: number;
  left: number;
  side: Side;
}

/** Margin kept between a surface and the viewport edge, and between it and its trigger. */
export function edgeGap(): number {
  return cssPx('--space-8', 8);
}

/** A length token read from the root, so JS geometry follows tokens.css. */
export function cssPx(token: string, fallback: number): number {
  if (typeof getComputedStyle === 'undefined') return fallback;
  const raw = getComputedStyle(document.documentElement).getPropertyValue(token).trim();
  const value = Number.parseFloat(raw);
  if (!Number.isFinite(value)) return fallback;
  return raw.endsWith('s') && !raw.endsWith('ms') ? value * 1000 : value;
}

/**
 * Prefers `side`; flips when that side has no room. `align: 'center'` centres on the trigger
 * (tooltips); 'start' lines up the leading edges (popovers). Always clamped to the viewport.
 */
export function place(
  trigger: DOMRect,
  surface: { width: number; height: number },
  viewport: { width: number; height: number },
  side: Side,
  align: 'center' | 'start' | 'end',
  gap: number,
): Placement {
  const above = trigger.top - gap - surface.height;
  const below = trigger.bottom + gap;
  const fitsAbove = above >= gap;
  const fitsBelow = below + surface.height <= viewport.height - gap;
  const chosen: Side =
    side === 'top'
      ? fitsAbove || !fitsBelow
        ? 'top'
        : 'bottom'
      : fitsBelow || !fitsAbove
        ? 'bottom'
        : 'top';
  const wanted =
    align === 'center'
      ? trigger.left + trigger.width / 2 - surface.width / 2
      : align === 'end'
        ? trigger.right - surface.width
        : trigger.left;
  const left = Math.min(Math.max(gap, wanted), Math.max(gap, viewport.width - gap - surface.width));
  return { top: chosen === 'top' ? Math.max(gap, above) : below, left, side: chosen };
}
