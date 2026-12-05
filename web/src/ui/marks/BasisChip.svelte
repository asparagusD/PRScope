<script lang="ts">
  import { BASIS_WORD, requireBasis, type Basis } from './basis';
  import LineStyle from './LineStyle.svelte';

  interface Props {
    basis: Basis;
    /** 20 px tall inside a table row, 22 px elsewhere (C01). */
    compact?: boolean;
  }

  let { basis, compact = false }: Props = $props();
  const checked = $derived(requireBasis(basis, 'BasisChip'));
</script>

<!-- A basis always travels with its word (C01 "Data marks"). Static: not a control. -->
<span class={['basis-chip', { compact }]} data-basis={checked}>
  <LineStyle basis={checked} />{BASIS_WORD[checked]}
</span>

<style>
  .basis-chip {
    display: inline-flex;
    align-items: center;
    gap: var(--control-gap);
    block-size: var(--basis-chip-height);
    padding-inline: var(--control-gap);
    border: var(--border-hairline) solid var(--chip-border);
    border-radius: var(--radius-control);
    font-family: var(--font-lettering);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text);
    white-space: nowrap;
    flex-shrink: 0;
  }

  .compact {
    block-size: var(--basis-chip-height-compact);
  }
</style>
