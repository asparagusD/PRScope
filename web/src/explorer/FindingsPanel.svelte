<script lang="ts">
  // Findings (handoff E01, E07): one reportable fact each about the change, in the report's
  // own words, with its evidence and, when the subject is on the plot, a jump to it. None is
  // a designed line that says what findings are.
  import Button from '$web/ui/Button.svelte';
  import Icon from '$web/ui/Icon.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { visible } from '$web/ui/text';
  import type { View } from './data/view';
  import { FINDING_SEVERITY, findingSentence } from './words';

  interface Props {
    view: View;
    /** Select a module on the plot, in the list and in the inspector (m:path). */
    onselect: (target: string) => void;
    level?: 2 | 3;
  }

  let { view, onselect, level = 2 }: Props = $props();

  const findings = $derived(view.report.findings);
  /** Findings shown before "Show all": a long list (fifty dropped imports) stays readable. */
  const FIRST = 10;
  let all = $state(false);
  const shown = $derived(all ? findings : findings.slice(0, FIRST));
  const heading = $derived(`h${level}`);
  /** Evidence keys as words; values are report text, shown as text. */
  const EVIDENCE: Readonly<Record<string, string>> = {
    dependents: 'dependents',
    diagnostic: 'diagnostic',
    file: 'file',
    keys: 'keys',
    line: 'line',
    module: 'module',
    package: 'package',
    package_init_only: 'through package init only',
    roots_changed: 'roots changed',
    sites: 'dynamic import calls',
    target: 'reached',
  };
</script>

<section class="findings" aria-label="Findings" id="explorer-findings" tabindex="-1">
  <svelte:element this={heading} class="title">
    Findings <span class="count">{findings.length}</span>
  </svelte:element>
  {#if findings.length === 0}
    <p class="empty">
      None. Findings flag unusual things, such as an import that no longer resolves; this change has
      none.
    </p>
  {:else}
    <ol>
      {#each shown as finding, i (i)}
        {@const target = view.byPath.has(finding.subject) ? `m:${finding.subject}` : null}
        <li class="finding" data-code={finding.code}>
          <p class="head">
            <Icon name="info" size={14} />
            <span class="severity">{FINDING_SEVERITY[finding.severity]}</span>
            <span class="code">{finding.code}</span>
          </p>
          <p class="sentence">{visible(findingSentence(finding))}</p>
          {#if finding.evidence.length > 0}
            <dl class="evidence">
              {#each finding.evidence as [key, value], j (j)}
                <div>
                  <dt>{EVIDENCE[key] ?? key}</dt>
                  <dd>{visible(value)}</dd>
                </div>
              {/each}
            </dl>
          {/if}
          {#if target}
            <Button variant="ghost" hang onclick={() => onselect(target)}>
              Show <PathLabel path={finding.subject} max={32} />
            </Button>
          {/if}
        </li>
      {/each}
    </ol>
    {#if findings.length > FIRST}
      <Button variant="secondary" onclick={() => (all = !all)}>
        {all ? 'Show fewer' : `Show all ${findings.length} findings`}
      </Button>
    {/if}
  {/if}
</section>

<style>
  .findings {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .findings:focus-visible {
    outline-offset: var(--focus-offset);
  }

  .title {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .count,
  .code {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  ol {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .finding {
    display: grid;
    gap: var(--space-4);
    justify-items: start;
    min-inline-size: 0;
    padding-block: var(--space-12);
    border-block-end: var(--border-hairline) solid var(--rule);
  }

  .head {
    display: flex;
    align-items: center;
    gap: var(--space-8);
    margin: 0;
    color: var(--text-secondary);
  }

  .severity {
    font-size: var(--type-small-size);
    font-weight: var(--weight-semibold);
    color: var(--text);
  }

  .sentence,
  .empty {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
    overflow-wrap: anywhere;
  }

  .evidence {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  .evidence div {
    display: flex;
    gap: var(--space-8);
    min-inline-size: 0;
  }

  dt {
    flex: none;
    color: var(--text-secondary);
  }

  dd {
    margin: 0;
    min-inline-size: 0;
    font-family: var(--font-data);
    color: var(--text);
    overflow-wrap: anywhere;
  }
</style>
