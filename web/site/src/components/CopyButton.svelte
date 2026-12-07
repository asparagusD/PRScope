<script lang="ts">
  // Copy for a code snippet: an island because writing to the clipboard needs JavaScript.
  // client:visible, the laziest directive that works: nothing loads until the snippet is on
  // screen. Without JavaScript the button is not shown (site.css) and the code stays
  // selectable text. It copies `text` (a whole workflow file), which may be longer than the
  // snippet shown. Storyboard 7: the icon turns to a check for --duration-copy-hold, then
  // back; opacity only, so reduced motion loses nothing.
  // States: default, hover, active and focus-visible are drawn; there is no disabled state
  // (the text is always there to copy) and no loading state (writing to the clipboard is
  // immediate), so neither is drawn (C03).
  import { onDestroy } from 'svelte';
  import Icon from '$web/ui/Icon.svelte';

  interface Props {
    /** What is copied. */
    text: string;
    /** What the button copies, for its name: "prscope.yml". */
    what: string;
  }

  let { text, what }: Props = $props();

  let status = $state<'idle' | 'copied' | 'failed'>('idle');
  let timer: ReturnType<typeof setTimeout> | undefined;

  function holdMs(): number {
    const value = getComputedStyle(document.documentElement).getPropertyValue(
      '--duration-copy-hold',
    );
    const ms = Number.parseFloat(value);
    return Number.isFinite(ms) ? (value.trim().endsWith('ms') ? ms : ms * 1000) : 0;
  }

  async function copy() {
    clearTimeout(timer);
    try {
      await navigator.clipboard.writeText(text);
      status = 'copied';
    } catch {
      status = 'failed';
    }
    timer = setTimeout(() => (status = 'idle'), holdMs());
  }

  onDestroy(() => clearTimeout(timer));
</script>

<span class="copy">
  <button
    type="button"
    class="copy-button"
    aria-label="Copy {what}"
    data-status={status}
    onclick={copy}
  >
    <span class="icons" aria-hidden="true">
      <span class="icon copy-icon"><Icon name="copy" /></span>
      <span class="icon check-icon"><Icon name="check" /></span>
    </span>
    <span>Copy</span>
  </button>
  <span class="status" role="status">
    {#if status === 'copied'}Copied {what}.{:else if status === 'failed'}Copy failed: select the
      text instead.{/if}
  </span>
</span>

<style>
  .copy {
    display: inline-flex;
    align-items: center;
    gap: var(--space-8);
  }

  .copy-button {
    display: inline-flex;
    align-items: center;
    gap: var(--space-8);
    min-block-size: var(--control-height);
    padding-inline: var(--space-8);
    border: var(--border-hairline) solid transparent;
    border-radius: var(--radius-control);
    background: transparent;
    color: var(--text);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    font-weight: var(--weight-medium);
    cursor: pointer;
    transition:
      background-color var(--duration-hover) var(--easing-hover),
      border-color var(--duration-hover) var(--easing-hover),
      transform var(--duration-press-release) var(--easing-press);
  }

  .copy-button:active:not(:focus-visible) {
    background: var(--control-press-fill);
    transform: scale(var(--press-scale));
    transition-duration: var(--duration-press);
  }

  .icons {
    display: grid;
    inline-size: var(--control-icon);
    block-size: var(--control-icon);
  }

  .icon {
    grid-area: 1 / 1;
    display: grid;
  }

  /* The check cross-fades for a pointer's press; Enter or Space swap it at once (C12.7). */
  .copy-button:not(:focus-visible) .icon {
    transition: opacity var(--duration-copy) var(--easing-hover);
  }

  .check-icon,
  [data-status='copied'] .copy-icon {
    opacity: 0;
  }

  [data-status='copied'] .check-icon {
    opacity: 1;
  }

  .status {
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-secondary);
  }

  @media (hover: hover) and (pointer: fine) {
    .copy-button:hover {
      border-color: var(--control-hover-border);
      background: var(--control-hover-fill);
    }
  }

  @media (pointer: coarse) {
    .copy-button {
      min-block-size: var(--control-height-touch);
    }
  }
</style>
