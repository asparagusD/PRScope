<script lang="ts">
  import type { Attachment } from 'svelte/attachments';
  import { rise } from '../motion/transitions';
  import Icon from './Icon.svelte';
  import { cssPx } from './position';
  import { visible } from './text';

  interface Props {
    /** What happened, in a few words: "Path copied". Empty: nothing is shown. */
    message?: string;
    /** The thing it happened to, set in data type: a path, a commit. */
    detail?: string;
  }

  let { message = $bindable(''), detail }: Props = $props();

  /**
   * Leaves after --duration-toast-hold, counted only while the page is visible and the toast
   * is neither hovered nor focused, so nobody loses a message they are reading.
   */
  const hold: Attachment<HTMLElement> = (node) => {
    if (!message) return;
    let left = cssPx('--duration-toast-hold', 4000);
    let started = performance.now();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const run = () => {
      started = performance.now();
      timer = setTimeout(() => (message = ''), left);
    };
    const pause = () => {
      clearTimeout(timer);
      left -= performance.now() - started;
    };
    const visibility = () => (document.hidden ? pause() : run());
    node.addEventListener('pointerenter', pause);
    node.addEventListener('pointerleave', run);
    node.addEventListener('focusin', pause);
    node.addEventListener('focusout', run);
    document.addEventListener('visibilitychange', visibility);
    run();
    return () => {
      clearTimeout(timer);
      node.removeEventListener('pointerenter', pause);
      node.removeEventListener('pointerleave', run);
      node.removeEventListener('focusin', pause);
      node.removeEventListener('focusout', run);
      document.removeEventListener('visibilitychange', visibility);
    };
  };
</script>

<!-- The live region is always present, so the message is announced when it arrives. -->
<div class="region" role="status" aria-live="polite">
  {#if message}
    <!-- In and out at the same edge (storyboard 7); a fade only under reduced motion. -->
    <div
      class="toast"
      in:rise={{ duration: 'toast' }}
      out:rise={{ duration: 'toast-exit' }}
      {@attach hold}
    >
      <Icon name="check" size={14} />
      <span>{visible(message)}</span>
      {#if detail}<code>{visible(detail)}</code>{/if}
    </div>
  {/if}
</div>

<style>
  .region {
    position: fixed;
    inset-block-end: var(--space-16);
    inset-inline: var(--space-16);
    display: flex;
    justify-content: center;
    pointer-events: none;
    z-index: 1;
  }

  .toast {
    display: inline-flex;
    align-items: center;
    gap: var(--toast-gap);
    max-inline-size: 100%;
    padding: var(--toast-gap) var(--toast-pad-inline);
    border: var(--border-hairline) solid var(--border-strong-color);
    border-radius: var(--radius-surface);
    background: var(--surface-raised);
    box-shadow: var(--shadow), var(--edge);
    color: var(--text);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    pointer-events: auto;
  }

  code {
    min-inline-size: 0;
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
    overflow-wrap: anywhere;
  }
</style>
