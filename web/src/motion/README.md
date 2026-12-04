# web/src/motion

The motion language shared by the explorer and the site: duration and easing tokens, reduced-motion handling, transition presets (C9.4).

- The explorer uses Svelte motion and CSS only. GSAP is a dependency of the workspace but may be imported only under `web/site/` (ADR-0013); the repo graph and ESLint both refuse it here.
- Only transform, opacity and clip-path move. Under `prefers-reduced-motion: reduce`, nothing carries information by motion alone.
