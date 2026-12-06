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

  /** The width the label may take: its own, or in a flex row the row's free space added to
   *  it, since a label sized to its text would otherwise only ever shrink. */
  function available(node: HTMLElement): number {
    const own = node.getBoundingClientRect().width;
    const row = node.parentElement;
    if (!row) return own;
    const style = getComputedStyle(row);
    if (!style.display.includes('flex') || style.flexDirection.startsWith('column')) return own;
    const gap = parseFloat(style.columnGap) || 0;
    const others = [...row.children].filter(
      (child) => child !== node && getComputedStyle(child).display !== 'none',
    );
    const used = others.reduce((sum, child) => sum + child.getBoundingClientRect().width, 0);
    const inner =
      row.getBoundingClientRect().width -
      (parseFloat(style.paddingInlineStart) || 0) -
      (parseFloat(style.paddingInlineEnd) || 0) -
      (parseFloat(style.borderInlineStartWidth) || 0) -
      (parseFloat(style.borderInlineEndWidth) || 0);
    return Math.max(own, inner - used - gap * others.length);
  }

  /** Mono type: every character has one advance, so the width gives the character budget. */
  const fitToWidth: Attachment<HTMLElement> = (node) => {
    if (typeof ResizeObserver === 'undefined') return;
    const context = document.createElement('canvas').getContext('2d');
    if (!context) return;
    const measure = () => {
      // The label's own face, read again after the webfont arrives.
      context.font = getComputedStyle(node).font;
      const advance = context.measureText('0000000000').width / 10;
      if (advance <= 0) return;
      // clientWidth rounds down to whole pixels, which would cut a path that just fits.
      const chars = Math.floor((available(node) + 1) / advance);
      const total = graphemes(shown).length;
      measured = chars >= total ? undefined : Math.max(MIN_PATH_CHARS, chars);
    };
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    // In a row sized to its content the label's own box shrinks with its text, so the row is
    // watched too: a wider row lets a cut path grow back (G7, the phone list).
    if (node.parentElement) observer.observe(node.parentElement);
    document.fonts?.addEventListener('loadingdone', measure);
    return () => {
      observer.disconnect();
      document.fonts?.removeEventListener('loadingdone', measure);
    };
  };
</script>

<span
  class={['path-label', { test, strong, fit }]}
  title={shown}
  dir="ltr"
  {@attach fit && fitToWidth}
>
  <span class="shown" aria-hidden={parts.truncated ? 'true' : undefined}>
    {#each segments as segment, i (i)}<span class="dir">
        <bdi dir="ltr">{segment}</bdi>/
      </span>{/each}<span class="base">
      <bdi dir="ltr">{parts.base}</bdi>
    </span>
  </span>{#if parts.truncated}<VisuallyHidden>{shown}</VisuallyHidden>{/if}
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
</style>
