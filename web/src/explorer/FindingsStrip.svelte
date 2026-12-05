<script lang="ts">
  // The findings strip above the plot and the list: how many findings, by severity, and the
  // way to read them. Not drawn when there are none; the findings panel says so instead.
  import Button from '$web/ui/Button.svelte';
  import Icon from '$web/ui/Icon.svelte';
  import type { View } from './data/view';
  import { FINDING_TITLE } from './list';

  interface Props {
    view: View;
    /** Bring the findings panel into view and focus it. */
    onshow: () => void;
  }

  let { view, onshow }: Props = $props();

  const findings = $derived(view.report.findings);
  const notices = $derived(findings.filter((f) => f.severity === 'notice').length);
  /** Each kind once, in report order, with how many: "An import was removed (2)". */
  const kinds = $derived.by(() => {
    const titles = findings.map((f) => FINDING_TITLE[f.code]);
    return [...new Set(titles)].map((title) => {
      const n = titles.filter((t) => t === title).length;
      return n > 1 ? `${title} (${n})` : title;
    });
  });
</script>

{#if findings.length > 0}
  <div class="strip" role="region" aria-label="Findings summary">
    <Icon name="info" size={14} />
    <p>
      <strong>
        {findings.length}
        {findings.length === 1 ? 'finding' : 'findings'}
      </strong>
      <span class="split">
        · {notices}
        {notices === 1 ? 'notice' : 'notices'}, {findings.length - notices} info
      </span>
      <span class="kinds">{kinds.join(' · ')}</span>
    </p>
    <Button variant="ghost" onclick={onshow}>Read the findings</Button>
  </div>
{/if}

<style>
  .strip {
    display: flex;
    align-items: center;
    gap: var(--space-8);
    min-inline-size: 0;
    padding: var(--space-4) var(--space-8);
    border: var(--border-hairline) solid var(--rule);
    border-radius: var(--radius-control);
    color: var(--text-secondary);
  }

  p {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 var(--space-8);
    min-inline-size: 0;
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  strong {
    font-weight: var(--weight-semibold);
    color: var(--text);
  }

  .split,
  .kinds {
    color: var(--text-secondary);
  }
</style>
