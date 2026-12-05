<script lang="ts">
  // The site's Day · Night switch: the only island in the shell. It needs JavaScript because a
  // choice must be applied to the page and remembered. client:load, not idle or visible: it
  // sits in the first screen, and its pressed state must match the theme the head script
  // already applied; a later hydration would show the wrong segment pressed for a moment.
  // Without JavaScript it is not shown (site.css), and the system preference applies.
  import { onMount } from 'svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import { chooseTheme, currentTheme, parseTheme, type Theme } from '../lib/theme';

  let theme = $state<Theme>('day');

  onMount(() => {
    const dark = window.matchMedia('(prefers-color-scheme: dark)');
    theme = currentTheme(document.documentElement, dark.matches);
    // Follow the system while no choice is stored, so the pressed segment stays true.
    const follow = (event: MediaQueryListEvent) => {
      if (parseTheme(document.documentElement.dataset['theme']) === null)
        theme = event.matches ? 'night' : 'day';
    };
    dark.addEventListener('change', follow);
    return () => dark.removeEventListener('change', follow);
  });

  /** localStorage, or null where reading it throws (storage blocked by the browser). */
  function localStorageOrNull(): Storage | null {
    try {
      return window.localStorage;
    } catch {
      return null;
    }
  }

  function onchange(next: string) {
    const chosen = parseTheme(next);
    if (chosen === null) return;
    chooseTheme(document.documentElement, chosen, localStorageOrNull());
  }
</script>

<div class="theme-switch">
  <SegmentedControl
    label="Theme"
    options={[
      { value: 'day', label: 'Day' },
      { value: 'night', label: 'Night' },
    ]}
    bind:value={theme}
    {onchange}
  />
</div>
