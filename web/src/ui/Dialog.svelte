<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { Attachment } from 'svelte/attachments';

  interface Props {
    open?: boolean;
    title: string;
    /** One or two sentences under the title. */
    description?: string;
    children?: Snippet;
    /** The buttons, last one the main action (C01 "Dialog"). */
    actions: Snippet;
    onclose?: () => void;
  }

  let { open = $bindable(false), title, description, children, actions, onclose }: Props = $props();

  const id = $props.id();

  /** Native modal: focus moves in and returns, Escape closes, the page behind is inert. */
  const modal: Attachment<HTMLDialogElement> = (node) => {
    if (open && !node.open) node.showModal?.();
    if (!open && node.open) node.close();
  };

  function closed() {
    if (!open) return;
    open = false;
    onclose?.();
  }
</script>

<dialog
  class="dialog"
  aria-labelledby="{id}-title"
  aria-describedby={description ? `${id}-description` : undefined}
  onclose={closed}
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
  }

  .dialog::backdrop {
    background: var(--scrim);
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
</style>
