# ADR-0037 Native UI primitives; no headless component library

Status: accepted · Date: 2026-12-04 · Chunk: C9.1

## Context
Which accessible, unstyled primitives do the explorer and the site use for dialog, popover, tooltip and tabs? The explorer is one offline file with a strict CSP and a JS budget of 150 KB minified (ADR-0013). The handoff (design/HANDOFF_SUMMARY.md §3, §5) fixes every state and the motion of each primitive, so a library's own styling and timing would be replaced anyway. HC6 (no network) and HC8 (dependencies maintained, at least two weeks old, licence recorded) apply. ADR-0013 also asked C9.1 to spike vite-plugin-singlefile on Vite 8.

## Options and tradeoffs
- **(A) bits-ui 2.21.0.** Gain: maintained, complete keyboard and focus handling, Svelte 5 native. Pay: dialog, popover, tooltip and tabs add about 144 KB to the explorer (measured below), close to the whole budget; a required peer, @internationalized/date. Reverse: replace each wrapper.
- **(B) melt 0.44.0.** Gain: builder classes, smaller than A. Pay: about 86 KB for the same four; no release since 2026-01-04; jest-axe and focus-trap as runtime dependencies. Reverse: as A.
- **(C) Native elements in our own Svelte components.** `<dialog>` with `showModal()` (top layer, inert page, Esc), the Popover API for popover and tooltip, the WAI-ARIA APG tabs pattern, and a small positioning helper. Gain: no dependency and almost no bytes; the browser owns focus trapping and the top layer. Pay: we write and test the keyboard behaviour ourselves. Reverse: swap a wrapper's internals; call sites keep our props.
- **(D) A on the site, C in the explorer.** Gain: less code on the site. Pay: two implementations of the same primitives, so states and motion can drift between surfaces.

Facts:
- **Measured (checked, 2026-12-04, Vite 8.3.8 with vite-plugin-singlefile 2.3.4, production build):** the explorer stub (Svelte 5.58.0 runtime plus one component) is 24,478 B of JS; with bits-ui's Dialog, Popover, Tooltip and Tabs it is 168,811 B (50,199 B gzip); with melt's builders 110,644 B.
- **npm registry (checked):** both MIT; melt's last publish was 2026-01-04. **Svelte MCP (checked):** the official docs name no headless library.
- **Spike (checked):** vite-plugin-singlefile 2.3.4 works on Vite 8 (Rolldown) despite its `rollup ^4.59` peer: one 25,086 B explorer.html, all JS and CSS inlined, `removeViteModuleLoader` on. The fallback inliner is not needed.
- **Not checked:** Popover API and `<dialog>` behaviour in each browser the site supports (C9.3 tests them with Playwright); whether deep imports shrink bits-ui.

## Decision
C: native `<dialog>`, the Popover API and the APG tabs pattern, wrapped in our own Svelte 5 components in `web/src/ui/`, used by both the explorer and the site.

## Because
1. Robustness and simplicity: the browser provides focus trapping, the top layer and Esc; there is no dependency to audit or update.
2. Polish within budget: the four primitives fit in the explorer's 150 KB with room for the plot. A or B would spend most of it.
3. One implementation on both surfaces keeps the handoff's states and motion identical.

## Second opinion
Verdict: agree with changes. Strongest alternative: D, because the site has no JS budget.
- Rejected: D. Two implementations of the same primitives let the handoff's states and motion drift. The site's tooltips and dialogs are the explorer's (S03 embeds the explorer).
- Adopted: tooltips use `popover="manual"`, so hovering one never light-dismisses an open `auto` popover such as the key (E08a). Tooltips carry their own Esc, hover persistence and neighbour timer (WCAG 1.4.13). Only popovers use `auto`.
- Adopted: a browser floor, recorded in C9.3 from the compat data (not checked here), with feature detection for `showPopover`. Below the floor, the key and tooltips degrade to inline text that is still readable.
- Adopted: positioning writes only through `element.style.setProperty`, never a `style` attribute, so the strict CSP holds. Playwright fails on any `securitypolicyviolation` for every primitive.
- Adopted: Playwright keyboard checks on Chromium, Firefox and WebKit. These cover focus return after a dialog closes and background scroll lock, which `<dialog>` does not give.
- Deferred to C9.3: measure `@floating-ui/dom` alone. Use it if it fits the budget (MIT, maintained); otherwise test our helper inside nested scrollers (the 1024 side column).

## Consequences
- C9.3 writes Dialog, Popover, Tooltip and Tabs with keyboard and focus tests (Vitest) and browser checks (Playwright) for top-layer, Esc and focus return.
- No headless library is installed. Adding one later needs a new ADR with a size measurement.
- The singlefile plugin stays; ADR-0013's fallback inliner is not built.

## Revisit when
A browser the site supports lacks the Popover API, or our wrappers grow past about 10 KB, or a maintained library measures under 20 KB for these four.
