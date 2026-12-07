<script lang="ts">
  // The floating surfaces open (C01 "Floating surfaces"), so shots can show them: the popover
  // is opened through its own trigger, the tooltip through its trigger's focus, and the toast
  // holds a message. `dialog` renders the modal alone, since it makes the page behind it inert.
  import type { Attachment } from 'svelte/attachments';
  import Button from '$web/ui/Button.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import Dialog from '$web/ui/Dialog.svelte';
  import { BASES } from '$web/ui/marks/basis';
  import Popover from '$web/ui/Popover.svelte';
  import Toast from '$web/ui/Toast.svelte';
  import Tooltip from '$web/ui/Tooltip.svelte';

  let { dialog = false }: { dialog?: boolean } = $props();

  // svelte-ignore state_referenced_locally
  let dialogOpen = $state(dialog);
  let toast = $state('Path copied');

  /** Opens the popover, then focuses the tooltip's trigger, once both are in the page. */
  const openAll: Attachment<HTMLElement> = (node) => {
    queueMicrotask(() => {
      node.querySelector<HTMLElement>('[popovertarget]')?.click();
      node.querySelector<HTMLElement>('[data-tooltip-trigger]')?.focus();
    });
  };
</script>

<section aria-labelledby="sheet-overlays">
  <h2 id="sheet-overlays">{dialog ? 'Dialog' : 'Floating surfaces, open'}</h2>
  {#if dialog}
    <Dialog
      bind:open={dialogOpen}
      title="Keyboard shortcuts"
      description="/ moves to the search field. Escape closes what it opened. Arrow keys move along a list."
    >
      {#snippet actions()}
        <Button variant="primary" onclick={() => (dialogOpen = false)}>Close</Button>
      {/snippet}
    </Dialog>
  {:else}
    <div class="stage" {@attach openAll}>
      <div class="slot tooltip">
        <Tooltip text="reporting/graph.py · 3 hops">
          {#snippet children(trigger)}
            <!-- A plain button: the system Button takes named attributes only (no spread). -->
            <button type="button" class="lab-trigger" {...trigger} data-tooltip-trigger>
              Tooltip trigger
            </button>
          {/snippet}
        </Tooltip>
      </div>
      <div class="slot">
        <Popover label="Filter" title="Filter by basis">
          {#each BASES as basis (basis)}
            <div><Checkbox checked={basis !== 'heuristic'}>{basis}</Checkbox></div>
          {/each}
        </Popover>
      </div>
    </div>
    <Toast bind:message={toast} detail="reporting/graph.py" />
  {/if}
</section>

<style>
  section {
    margin-block-end: var(--space-48);
  }

  h2 {
    margin: 0 0 var(--space-16);
    padding-block-start: var(--space-8);
    border-block-start: var(--border-strong) solid var(--border-strong-color);
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
  }

  .lab-trigger {
    block-size: var(--control-height);
    padding: 0 var(--space-12);
    border: var(--border-hairline) solid var(--border-strong-color);
    border-radius: var(--radius-control);
    background: var(--surface);
    color: var(--text);
    font: inherit;
  }

  /* Room above the tooltip's trigger and below the popover's, so neither has to flip. */
  .stage {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-48);
    padding-block: var(--space-64) calc(var(--space-96) * 3);
  }
</style>
