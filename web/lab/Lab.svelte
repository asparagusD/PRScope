<script lang="ts">
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import TokenSheet from './TokenSheet.svelte';

  type Theme = 'system' | 'day' | 'night';
  let { initialTheme = 'system' }: { initialTheme?: Theme } = $props();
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

  legend {
    float: left;
    margin-inline-end: var(--space-8);
    color: var(--text-secondary);
  }
</style>
