---
name: design-review
description: "Use for every UI subchunk in the prscope repo."
---

# Design review

Run this before committing any change to the explorer, the site or another UI surface.

1. **Load the design skills:**
   - **impeccable** and **emil-design-eng**.
   - **design-taste-frontend:** it is `off` in `.claude/settings.json` until C9.1 decides its Stop hook. Until then, read its `SKILL.md` rules directly instead of invoking it, and apply them only to the landing page.
   - **design-language**, once C9.5 adds it.
2. **Follow `docs/design/`** and the Claude Design handoff (CD1.5). Where the code disagrees with the handoff, the handoff wins, unless an ADR says otherwise.
3. **Check the mark grammar.** It must be applied consistently and never used decoratively:
   - solid = confirmed;
   - dashed = conditional;
   - dotted = heuristic;
   - hatched = not analysed;
   - magenta = this pull request.
4. **Tokens only.** No hard-coded colours, radii, spacing, font sizes or durations in components; grep the diff for `#`, `rgb(`, `px` and `ms` literals outside the token files.
5. **Every interactive element has all of these states:** default, hover, active, focus-visible, disabled and loading.
6. **Keyboard.**
   - Every action is reachable and operable by keyboard, in a logical order.
   - Focus is always visible.
   - Escape closes what it opened.
7. **Reduced motion.** Under `prefers-reduced-motion: reduce`, motion is removed or replaced by an instant state change, and no information is carried by motion alone.
8. **Both themes, 360 px to 1440 px.** Check light and dark at 360, 768, 1024 and 1440 px wide: no horizontal scroll, no clipped text, no overlap.
9. **Every string from a report is rendered as text, never as markup.** In Svelte that means no `{@html}` on report data, and no `innerHTML`.
10. **Screenshots** with `python tools/dev.py shots` once it exists. Until then, use the playwright MCP server at the four widths in both themes.
11. **Run Impeccable's detector** on the changed files. In bash use `.claude/skills/impeccable/scripts/impeccable detect --json <files>`; on Windows use `impeccable.cmd`. Exit code 2 means findings.
12. **List the findings by severity** (blocker, major, minor) in the commit's "How verified", each with its fix or the reason it stays. Blockers are fixed before committing.
