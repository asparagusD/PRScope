<script lang="ts">
  import type { Attachment } from 'svelte/attachments';
  import Icon from './Icon.svelte';
  import Spinner from './Spinner.svelte';
  import VisuallyHidden from './VisuallyHidden.svelte';

  interface Props {
    /** The field's name, read by assistive technology; also its placeholder. */
    label: string;
    value?: string;
    disabled?: boolean;
    /** Results are being computed; the arc replaces the "/" hint. */
    loading?: boolean;
    /** "/" anywhere outside a text field focuses this one (the explorer's one shortcut). */
    shortcut?: boolean;
    oninput?: (value: string) => void;
  }

  let {
    label,
    value = $bindable(''),
    disabled = false,
    loading = false,
    shortcut = false,
    oninput,
  }: Props = $props();

  function editable(target: EventTarget | null): boolean {
    if (!(target instanceof HTMLElement)) return false;
    return target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);
  }

  /** "/" outside any text field focuses this one; listens only while the shortcut is on. */
  const slashFocuses: Attachment<HTMLInputElement> = (input) => {
    const onkeydown = (event: KeyboardEvent) => {
      if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey) return;
      if (input.disabled || editable(event.target)) return;
      event.preventDefault();
      input.focus();
    };
    window.addEventListener('keydown', onkeydown);
    return () => window.removeEventListener('keydown', onkeydown);
  };

  /** Escape clears the query; a second Escape leaves the field. */
  function onkeydown(event: KeyboardEvent & { currentTarget: EventTarget & HTMLInputElement }) {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    if (value === '') {
      event.currentTarget.blur();
      return;
    }
    value = '';
    oninput?.(value);
  }
</script>

<label class={['search', { disabled }]} aria-busy={loading || undefined}>
  <Icon name="search" size={14} />
  <VisuallyHidden>{label}</VisuallyHidden>
  <input
    bind:value
    type="search"
    placeholder={label}
    autocomplete="off"
    spellcheck="false"
    {disabled}
    aria-keyshortcuts={shortcut ? '/' : undefined}
    oninput={() => oninput?.(value)}
    {onkeydown}
    {@attach shortcut && slashFocuses}
  />
  {#if loading}
    <Spinner />
  {:else if shortcut}
    <kbd aria-hidden="true">/</kbd>
  {/if}
</label>

<style>
  .search {
    display: inline-flex;
    align-items: center;
    gap: var(--space-8);
    block-size: var(--control-height);
    min-inline-size: var(--search-min-width);
    max-inline-size: 100%;
    padding: 0 var(--space-8);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
    background: var(--control-fill);
    color: var(--text-secondary);
    cursor: text;
    transition: border-color var(--duration-hover) var(--easing-hover);
  }

  input {
    flex: 1;
    min-inline-size: 0;
    border: 0;
    padding: 0;
    background: transparent;
    color: var(--text);
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    outline: none;
    /* A long label or query ends in an ellipsis, never mid-glyph (CRITIQUE-1 finding 11). */
    text-overflow: ellipsis;
  }

  input::placeholder {
    color: var(--text-secondary);
    opacity: 1;
  }

  input::-webkit-search-cancel-button {
    appearance: none;
  }

  kbd {
    padding: 0 var(--kbd-pad);
    border: var(--border-hairline) solid var(--control-hint-border);
    border-radius: var(--radius-control);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
  }

  @media (hover: hover) and (pointer: fine) {
    .search:hover:not(.disabled) {
      border-color: var(--control-hover-border);
    }
  }

  /* Active: typing in the field keeps the strong border. */
  .search:focus-within {
    border-color: var(--control-hover-border);
  }

  .search:has(input:focus-visible) {
    outline: var(--focus-width) var(--focus-style) var(--focus);
    outline-offset: var(--focus-offset);
  }

  .disabled {
    border-color: var(--control-disabled-border);
    background: var(--control-disabled-fill);
    cursor: not-allowed;
  }

  .disabled input {
    color: var(--control-disabled-text);
    cursor: not-allowed;
  }

  .search[aria-busy='true'] {
    cursor: progress;
  }

  @media (pointer: coarse) {
    .search {
      block-size: var(--control-height-touch);
    }
  }

  @media (forced-colors: active) {
    input {
      outline: revert;
    }
  }
</style>
