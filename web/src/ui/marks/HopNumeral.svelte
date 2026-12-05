<script lang="ts">
  import VisuallyHidden from '../VisuallyHidden.svelte';

  interface Props {
    /** Hops from the change. Zero stays visible ("3 hops 0" keeps its 0). */
    hops: number;
    /** badge: the 20 px outlined disc on a course leg; plain: the numeral in a table. */
    variant?: 'badge' | 'plain';
  }

  let { hops, variant = 'plain' }: Props = $props();

  const value = $derived.by(() => {
    if (!Number.isInteger(hops) || hops < 0) {
      throw new Error(`HopNumeral: hops must be a whole number of at least 0, got ${hops}`);
    }
    return hops;
  });
  const unit = $derived(value === 1 ? 'hop' : 'hops');
</script>

<span class={['hop', variant]} data-hops={value}>
  {value}{#if variant === 'badge'}<VisuallyHidden>{` ${unit}`}</VisuallyHidden>{/if}
</span>

<style>
  .hop {
    font-family: var(--font-soundings);
    font-weight: var(--weight-soundings);
    font-variant-numeric: var(--numeric-soundings);
    color: var(--text);
  }

  .plain {
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
  }

  /* Outlined, so a hop badge never reads as a changed (filled) mark (CD1.4). */
  .badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: none;
    min-inline-size: var(--hop-badge-size);
    block-size: var(--hop-badge-size);
    /* A disc for one digit; two or more digits stretch it into a pill, never past its ring. */
    padding-inline: var(--space-4);
    border-radius: calc(var(--hop-badge-size) / 2);
    background: var(--surface);
    box-shadow: inset 0 0 0 var(--hop-badge-ring) var(--mark);
    font-size: var(--type-micro-size);
    line-height: 1;
  }
</style>
