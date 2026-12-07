<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import { byPointer, watchIntent } from '$web/motion/intent';

  interface Props {
    open?: boolean;
    title: string;
    /** One or two sentences under the title. */
    description?: string;
    children?: Snippet;
    /** The buttons, last one the main action (C01 "Dialog"). */
    actions: Snippet;
    onclose?: () => void;
    /** A dialog to read, such as the score explained: wide enough for a four-column table, and
     *  focus starts at its title so it opens at the top, not at the buttons (CRITIQUE-2 #6). */
    reading?: boolean;
  }

  let {
    open = $bindable(false),
    title,
    description,
    children,
    actions,
    onclose,
    reading = false,
  }: Props = $props();

  const id = $props.id();

  /** Native modal: focus moves in and returns, Escape closes, the page behind is inert. */
  const modal: Attachment<HTMLDialogElement> = (node) => {
    if (open && !node.open) {
      node.toggleAttribute('data-instant', !byPointer(document.body));
      node.showModal?.();
      const heading = reading ? node.querySelector<HTMLElement>('.title') : null;
      if (heading) {
        // Focusable by script only, never a tab stop.
        heading.tabIndex = -1;
        heading.focus();
        node.scrollTop = 0;
      }
    }
    if (!open && node.open) {
      node.toggleAttribute('data-instant', !byPointer(document.body));
      node.close();
    }
  };

  /** Only a pointer animates (ADR-0048): opened or closed by a key, or closed by Escape (the
   *  native cancel), the dialog changes at once (C12.7). */
  const intent: Attachment<HTMLDialogElement> = (node) => {
    const unwatch = watchIntent();
    const cancel = () => node.setAttribute('data-instant', '');
    node.addEventListener('cancel', cancel);
    return () => {
      unwatch();
      node.removeEventListener('cancel', cancel);
    };
  };

  function closed() {
    if (!open) return;
    open = false;
    onclose?.();
  }
</script>

<dialog
  class={['dialog', { reading }]}
  data-motion="fade"
  aria-labelledby="{id}-title"
  aria-describedby={description ? `${id}-description` : undefined}
  onclose={closed}
  {@attach intent}
  {@attach modal}
>
  <h2 class="title" id="{id}-title">{title}</h2>
  {#if description}<p class="description" id="{id}-description">{description}</p>{/if}
  {@render children?.()}
  <div class="actions">{@render actions()}</div>
</dialog>

<style>
  .dialog {
    inline-size: min(var(--dialog-width), calc(100vw - 2 * var(--space-16)));
    padding: var(--space-16);
    border: var(--border-hairline) solid var(--border-strong-color);
    border-radius: var(--radius-surface);
    background: var(--surface-raised);
    box-shadow: var(--shadow), var(--edge);
    color: var(--text);
    /* Centred, so it grows from its centre; leaves faster than it came (handoff §1). */
    opacity: 0;
    transform: scale(var(--press-scale));
    transition:
      opacity var(--duration-exit) var(--ease-out),
      transform var(--duration-exit) var(--ease-out),
      overlay var(--duration-exit) allow-discrete,
      display var(--duration-exit) allow-discrete;
  }

  .reading {
    inline-size: min(calc(var(--space-96) * 6), calc(100vw - 2 * var(--space-16)));
  }

  .dialog[open] {
    opacity: 1;
    transform: none;
    transition-duration: var(--duration-dialog);
  }

  .dialog::backdrop {
    background: var(--scrim);
    opacity: 0;
    transition:
      opacity var(--duration-exit) var(--ease-out),
      overlay var(--duration-exit) allow-discrete,
      display var(--duration-exit) allow-discrete;
  }

  .dialog[open]::backdrop {
    opacity: 1;
    transition-duration: var(--duration-dialog);
  }

  @starting-style {
    .dialog[open] {
      opacity: 0;
      transform: scale(var(--press-scale));
    }

    .dialog[open]::backdrop {
      opacity: 0;
    }
  }

  /* Opened or closed by a key: the end state at once (the reduced-motion fade still applies). */
  /* data-instant is set by the script, so Svelte cannot see it in the markup. */
  .dialog:global([data-instant]),
  .dialog:global([data-instant][open]),
  .dialog:global([data-instant])::backdrop,
  .dialog:global([data-instant][open])::backdrop {
    transition-duration: var(--duration-none);
  }

  /* Focused only to start the reading there: it is not a control, so it draws no ring. */
  .title:focus {
    outline: none;
  }

  .title {
    margin: 0 0 var(--control-gap);
    font-size: var(--type-h3-size);
    line-height: var(--type-h3-line);
    font-weight: var(--weight-semibold);
  }

  .description {
    margin: 0 0 var(--space-12);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: var(--space-8);
    margin-block-start: var(--space-12);
  }

  /* A reading dialog (E06) closes from the top: its buttons sit in the title's row, at the end,
     and everything else spans the width below. */
  .reading[open] {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: start;
    column-gap: var(--space-16);
  }

  .reading > :global(*) {
    grid-column: 1 / -1;
  }

  /* E06: the reading dialog's title at the h2 size, beside its close button. */
  .reading .title {
    grid-column: 1;
    font-size: var(--type-h2-size);
    line-height: var(--type-h2-line);
  }

  .reading .actions {
    grid-row: 1;
    grid-column: 2;
    margin-block-start: 0;
  }
</style>
