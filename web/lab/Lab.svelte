<script lang="ts">
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import ControlSheet from './ControlSheet.svelte';
  import MarkSheet from './MarkSheet.svelte';
  import MotionSheet from './MotionSheet.svelte';
  import SurfaceSheet from './SurfaceSheet.svelte';
  import TokenSheet from './TokenSheet.svelte';

  type Theme = 'system' | 'day' | 'night';
  let { initialTheme = 'system', worst = false }: { initialTheme?: Theme; worst?: boolean } =
    $props();
  const dataHref = (value: 'demo' | 'worst') => {
    const current = Object.fromEntries(new URLSearchParams(location.search));
    return `?${new URLSearchParams({ ...current, data: value }).toString()}`;
  };
  let chosen = $state<Theme | undefined>(undefined);
  const current = $derived(chosen ?? initialTheme);

  $effect(() => {
    const root = document.documentElement;
    if (current === 'system') delete root.dataset['theme'];
    else root.dataset['theme'] = current;
  });

  const themes: Theme[] = ['system', 'day', 'night'];
</script>

<main>
  <header>
    <h1>Soundings lab</h1>
    <fieldset>
      <legend>Theme</legend>
      {#each themes as option (option)}
        <label>
          <input
            type="radio"
            name="theme"
            value={option}
            checked={current === option}
            onchange={() => (chosen = option)}
          />
          {option}
        </label>
      {/each}
    </fieldset>
  </header>
  <TokenSheet />
  <MarkSheet {worst} />
  <ControlSheet />
  <SurfaceSheet {worst} />
  <MotionSheet />
  <nav class="data" aria-label="Lab data">
    <a href={dataHref('demo')} aria-current={worst ? undefined : 'page'}>Demo data</a>
    <a href={dataHref('worst')} aria-current={worst ? 'page' : undefined}>Worst case</a>
  </nav>
  <VisuallyHidden>The lab is a development page and never ships.</VisuallyHidden>
</main>

<style>
  main {
    padding: var(--space-32);
    max-inline-size: calc(var(--space-96) * 12);
  }

  header {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-16);
    margin-block-end: var(--space-32);
  }

  h1 {
    font-size: var(--type-h1-size);
    line-height: var(--type-h1-line);
    font-weight: var(--weight-semibold);
    margin: 0;
  }

  fieldset {
    display: flex;
    gap: var(--space-12);
    border: 0;
    margin: 0;
    padding: 0;
  }

  /* break-ui's data toggle: plain lab chrome, fixed at the bottom centre. */
  .data {
    position: fixed;
    inset-block-end: var(--space-16);
    inset-inline-start: 50%;
    translate: -50% 0;
    display: flex;
    gap: var(--space-2);
    padding: var(--space-2);
    border: var(--border-hairline) solid var(--border-control);
    border-radius: var(--radius-control);
    background: var(--surface-raised);
    box-shadow: var(--shadow);
    z-index: 10;
  }

  .data a {
    padding: var(--space-4) var(--space-12);
    color: var(--text);
    text-decoration: none;
    font-size: var(--type-small-size);
  }

  .data a[aria-current='page'] {
    background: var(--control-on-fill);
    color: var(--control-on-text);
  }

  legend {
    float: left;
    margin-inline-end: var(--space-8);
    color: var(--text-secondary);
  }
</style>
