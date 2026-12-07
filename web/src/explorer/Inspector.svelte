<script lang="ts">
  // The inspector (handoff E02): why the selected file is on the plot, step by step, in the
  // report's own words and numbers. Every string from the report is text (visible(), PathLabel);
  // the one link is the validated GitHub link (ADR-0044).
  import Button from '$web/ui/Button.svelte';
  import BasisChip from '$web/ui/marks/BasisChip.svelte';
  import HopNumeral from '$web/ui/marks/HopNumeral.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { cssPx } from '$web/ui/position';
  import { plural, visible } from '$web/ui/text';
  import type { Inspection } from './inspect';

  interface Props {
    inspection: Inspection | null;
    /** Clears the selection (the plot's Escape does the same); gets the close button's click,
     *  so the explorer can tell a pointer from a key (motion/intent.ts). */
    onclose: (event?: MouseEvent) => void;
    /** Shows "Each leg is one import." over the steps: the first course line of a load only. */
    hint?: boolean;
    /** Opens the list on the table that holds this module (E02 "Show in list"). */
    onlist?: () => void;
  }

  let { inspection, onclose, hint = false, onlist }: Props = $props();

  const id = $props.id();
  let copied = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  const signed = (added: number | null, removed: number | null) =>
    added === null || removed === null ? 'line counts unknown' : `+${added} −${removed}`;

  async function copy(path: string) {
    try {
      await navigator.clipboard?.writeText(path);
      copied = true;
      clearTimeout(timer);
      timer = setTimeout(() => (copied = false), cssPx('--duration-copy-hold', 1600));
    } catch {
      copied = false;
    }
  }
</script>

<section class="inspector" aria-labelledby="{id}-title">
  {#if inspection}
    <header>
      <h2 id="{id}-title">{inspection.kind === 'changed' ? 'Changed file' : 'Selected module'}</h2>
      <Button variant="icon" icon="close" label="Clear the selection" onclick={onclose} />
    </header>
    <p class="path">
      <PathLabel path={inspection.path} test={inspection.role === 'test'} strong />
    </p>

    <p class="facts">
      {#if inspection.kind === 'changed'}
        <span class="changed">Changed in this pull request</span>
        {#if inspection.origin}<span>
            ({inspection.origin.kind}, {signed(inspection.origin.added, inspection.origin.removed)})
          </span>{/if}
      {:else}
        {#if inspection.basis}<BasisChip basis={inspection.basis} />{/if}
        <span>{inspection.role === 'test' ? 'Test module' : 'Source module'}</span>
        <span class="hops">
          <HopNumeral hops={inspection.hops} variant="badge" />
          <!-- The badge already says its unit to a screen reader; once is enough. -->
          <span aria-hidden="true">{inspection.hops === 1 ? 'hop' : 'hops'}</span> from the change
        </span>
      {/if}
    </p>

    {#if inspection.legs.length}
      <h3>Why it is here</h3>
      {#if hint}<p class="leg-hint">Each leg is one import.</p>{/if}
      <ol class="legs">
        {#each inspection.legs as leg, i (i)}
          <li
            class={{ elided: leg.elided > 0 }}
            data-leg-row={leg.elided > 0 ? undefined : leg.importer}
          >
            {#if leg.elided > 0}
              <span class="gap">
                {plural(leg.elided, 'step', 'steps')} not listed in the report
              </span>
            {:else}
              {#if leg.hop !== null}<HopNumeral hops={leg.hop} variant="badge" />{/if}
              <span class="step">
                <span class="where">
                  <PathLabel path={leg.importer} fit />{#if leg.line !== null}<span class="line">
                      :{leg.line}
                    </span>{/if}
                </span>
                <span class="what">imports {visible(leg.module ?? leg.imported)}</span>
              </span>
              {#if leg.basis}
                <BasisChip basis={leg.basis} compact />
              {:else}
                <span class="missing">not in the report's graph</span>
              {/if}
            {/if}
          </li>
        {/each}
        {#if inspection.origin}
          <li class="origin">
            <span class="dot" aria-hidden="true"></span>
            <PathLabel path={inspection.origin.path} fit />
            <span class="changed">changed</span>
            <span class="kind">
              {inspection.origin.kind}
              {signed(inspection.origin.added, inspection.origin.removed)}
            </span>
          </li>
        {/if}
      </ol>
    {/if}

    <p class="reason">{inspection.reason}</p>
    {#if inspection.kind !== 'changed'}
      <p>Reaches {plural(inspection.reaches, 'changed file', 'changed files')}.</p>
    {/if}
    {#if inspection.strongest}
      <p>
        A {inspection.strongest.basis} path also exists at {plural(
          inspection.strongest.hops,
          'hop',
          'hops',
        )}:
        {inspection.strongest.path.map(visible).join(' → ')}.
      </p>
    {/if}
    {#if inspection.notScored === 'package-init'}
      <p>Every path runs through a package __init__, so this module is listed but not scored.</p>
    {:else if inspection.notScored === 'type-checking'}
      <p>
        Every path uses an import made only for type checking, so this module is listed but not
        scored.
      </p>
    {/if}
    <p>
      {plural(inspection.importers, 'file', 'files')} in the report's graph {inspection.importers ===
      1
        ? 'imports'
        : 'import'} this one directly.
    </p>

    {#if inspection.diagnostics.length}
      <h3>About the analysis of this file</h3>
      <ul class="diagnostics">
        {#each inspection.diagnostics as d, i (i)}
          <li>
            <code>{d.code}</code>{#if d.line !== null}&nbsp;at line {d.line}{/if}{#if d.detail}: {visible(
                d.detail,
              )}{/if}
          </li>
        {/each}
      </ul>
    {/if}

    {#each inspection.notices as notice, i (i)}
      <p class="notice">Note: {notice}</p>
    {/each}

    <div class="actions">
      {#if onlist}<Button icon="list" onclick={onlist}>Show in list</Button>{/if}
      <Button
        icon="copy"
        confirmLabel="Copied"
        confirmed={copied}
        onclick={() => copy(inspection.path)}
      >
        Copy path
      </Button>
      {#if inspection.link && inspection.repository}
        <a
          class="github"
          href={inspection.link}
          target="_blank"
          rel="noopener noreferrer"
          referrerpolicy="no-referrer"
        >
          View in {visible(inspection.repository)} on GitHub
        </a>
      {/if}
    </div>
  {:else}
    <h2 id="{id}-title" class="visually-hidden">Selected module</h2>
    <p class="hint">
      Select a module on the plot or in the list to see why it is here. Select a ring number to
      emphasise that ring.
    </p>
  {/if}
</section>

<style>
  .inspector {
    display: grid;
    gap: var(--space-8);
    color: var(--text-body);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-8);
    padding-block-start: var(--space-8);
    border-block-start: var(--border-ink) solid var(--border-strong-color);
  }

  h2 {
    margin: 0;
    color: var(--text);
    font-size: var(--type-h3-size);
    line-height: var(--type-h3-line);
    font-weight: var(--weight-semibold);
  }

  h3 {
    margin: var(--space-8) 0 0;
    color: var(--text);
    font-size: var(--type-body-size);
    font-weight: var(--weight-semibold);
  }

  p {
    margin: 0;
  }

  .path {
    color: var(--text);
    overflow-wrap: anywhere;
  }

  /* The selected path is the inspector's headline: PathLabel at h3 size (E02). */
  .path :global(.path-label) {
    font-size: var(--type-h3-size);
    line-height: var(--type-h3-line);
    white-space: pre-wrap;
  }

  .facts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8);
  }

  .hops {
    display: inline-flex;
    align-items: center;
    gap: var(--space-4);
  }

  .changed {
    color: var(--pull-request);
    font-weight: var(--weight-medium);
  }

  .legs {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .legs li {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: start;
    gap: var(--space-8);
    padding-block: var(--space-8);
    border-block-end: var(--border-hairline) solid var(--rule);
  }

  .legs li.elided,
  .legs li.origin {
    grid-template-columns: auto minmax(0, 1fr) auto auto;
    align-items: center;
  }

  .step {
    display: grid;
    min-inline-size: 0;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
  }

  .where {
    display: flex;
    min-inline-size: 0;
    color: var(--text);
  }

  /* The path gives way, middle first, and the line number stays whole (C12.8, CRITIQUE-2 #5). */
  .where :global(.path-label) {
    flex: 0 1 auto;
    min-inline-size: 0;
  }

  .line {
    flex: none;
  }

  .what,
  .kind,
  .gap,
  .missing {
    color: var(--text-secondary);
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    overflow-wrap: anywhere;
  }

  .dot {
    inline-size: var(--node-test-side);
    block-size: var(--node-test-side);
    border-radius: var(--radius-disc);
    background: var(--pull-request);
  }

  .reason {
    color: var(--text);
  }

  .leg-hint {
    color: var(--text-secondary);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
  }

  .diagnostics {
    margin: 0;
    padding-inline-start: var(--space-16);
  }

  code {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
  }

  .notice {
    color: var(--text-secondary);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-12);
  }

  .github {
    color: var(--text);
    text-decoration: underline;
    text-underline-offset: var(--space-4);
    overflow-wrap: anywhere;
  }

  .github:focus-visible {
    outline: var(--focus-width) var(--focus-style) var(--focus);
    outline-offset: var(--focus-offset);
  }

  /* C03 "Text link": hover is a 2 px underline, active the body ink (G7 round 17). */
  @media (hover: hover) and (pointer: fine) {
    .github:hover {
      text-decoration-thickness: var(--space-2);
    }
  }

  .github:active {
    color: var(--text-body);
  }

  .hint {
    padding: var(--space-12) var(--space-16);
    border: var(--border-hairline) solid var(--rule);
    color: var(--text-body);
  }

  .visually-hidden {
    position: absolute;
    inline-size: 1px;
    block-size: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
</style>
