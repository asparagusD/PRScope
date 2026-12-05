# web/src/plot

The Soundings plot: rings, sectors, nodes, edges and labels drawn as SVG from report data (ADR-0014). C10.2 and C10.3 build it.

- Imports only `$web/styles`, `$web/ui` and `$web/motion`; never `$web/explorer` or the site (repo-graph rule).
- Layout is pure and deterministic: integer coordinates, sorted input, no clock or randomness.
- No GSAP (ADR-0013); motion comes from Svelte and CSS.
