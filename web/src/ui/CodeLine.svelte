<script lang="ts">
  import { visible } from './text';

  interface Props {
    /** The 1-based line number in the file. */
    line: number;
    /** The source line from the report; text only, never highlighted as code. */
    code: string;
    /** The import line the inspector points at. */
    highlighted?: boolean;
  }

  let { line, code, highlighted = false }: Props = $props();
</script>

<div class={['code-line', { highlighted }]} data-line={line}>
  <span class="number">{line}</span>
  <code>{visible(code)}</code>
</div>

<style>
  .code-line {
    display: flex;
    inline-size: 100%;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-body-line);
  }

  .highlighted {
    background: var(--code-highlight-fill);
  }

  .number {
    flex: 0 0 var(--code-gutter);
    padding-inline-end: var(--space-12);
    border-inline-end: var(--border-hairline) solid var(--rule);
    text-align: end;
    font-variant-numeric: var(--numeric-data);
    color: var(--text-secondary);
    user-select: none;
  }

  code {
    padding-inline-start: var(--space-12);
    white-space: pre;
    color: var(--text);
  }

  @media (forced-colors: active) {
    .highlighted code {
      text-decoration: underline;
    }
  }
</style>
