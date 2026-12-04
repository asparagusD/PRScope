<script lang="ts">
  import type { Attachment } from 'svelte/attachments';
  import VisuallyHidden from '../VisuallyHidden.svelte';
  import { fitPath, graphemes, MIN_PATH_CHARS, visible } from '../text';

  interface Props {
    /** A path from the report: untrusted, rendered as text only. */
    path: string;
    /** Test modules are set slanted; italic means nothing else (DESIGN.md Typography). */
    test?: boolean;
    /** Fit into this many characters by cutting the middle. Printed as is on the server. */
    max?: number;
    /** In the browser, also fit to the width the label is given. */
    fit?: boolean;
    /** The file name at 500, as in table rows (C01 "Table row"). */
    strong?: boolean;
  }

  let { path, test = false, max, fit = false, strong = false }: Props = $props();

  // Measured in the browser only; the server and the first paint use `max`.
  let measured = $state<number | undefined>(undefined);

  // An empty path still prints something visible: the empty string, quoted.
  const shown = $derived(path === '' ? '""' : visible(path));
  const limit = $derived(
    measured === undefined ? max : max === undefined ? measured : Math.min(max, measured),
  );
  const parts = $derived(fitPath(shown, limit));
  // Each directory name is isolated, so right-to-left names never reorder the path.
  const segments = $derived(parts.dir === '' ? [] : parts.dir.slice(0, -1).split('/'));

  /** Mono type: every character has one advance, so the width gives the character budget. */
  const fitToWidth: Attachment<HTMLElement> = (node) => {
    if (typeof ResizeObserver === 'undefined') return;
    const probe = node.querySelector<HTMLElement>('[data-probe]');
    if (!probe) return;
    const observer = new ResizeObserver(() => {
      const advance = probe.getBoundingClientRect().width / 10;
      if (advance <= 0) return;
      const chars = Math.floor(node.clientWidth / advance);
      const total = graphemes(shown).length;
      measured = chars >= total ? undefined : Math.max(MIN_PATH_CHARS, chars);
    });
    // The probe changes size when the webfont arrives, so the budget is measured again then.
    observer.observe(node);
    observer.observe(probe);
    return () => observer.disconnect();
  };
</script>

<span
  class={['path-label', { test, strong, fit }]}
  title={shown}
  dir="ltr"
  {@attach fit && fitToWidth}
>
  <span class="shown" aria-hidden={parts.truncated ? 'true' : undefined}>
    {#each segments as segment, i (i)}<span class="dir"><bdi>{segment}</bdi>/</span>{/each}<span
      class="base"
    >
      <bdi>{parts.base}</bdi>
    </span>
  </span>{#if parts.truncated}<VisuallyHidden>{shown}</VisuallyHidden>{/if}{#if fit}<span
      class="probe"
      data-probe
      aria-hidden="true"
    >
      0000000000
    </span>{/if}
</span>

<style>
  .path-label {
    display: inline-block;
    max-inline-size: 100%;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    white-space: pre;
    overflow: hidden;
    direction: ltr;
    unicode-bidi: isolate;
    vertical-align: bottom;
  }

  .fit {
    display: block;
    position: relative;
  }

  .test {
    font-style: italic;
  }

  .dir {
    color: var(--text-secondary);
  }

  .base {
    color: var(--text);
    font-weight: var(--weight-regular);
  }

  .strong .base {
    font-weight: var(--weight-medium);
  }

  /* Measures one character advance in the label's own face; never visible. */
  .probe {
    position: absolute;
    visibility: hidden;
    white-space: pre;
    inset-inline-start: 0;
  }
</style>
