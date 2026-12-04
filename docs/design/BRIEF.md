# PRScope design brief

Status: **reconstructed** on 2026-12-04 (C9.1). The CD1.1 brief was given to Claude Design as a prompt. Its text is not in this repository, its git history, the local session transcripts or the CD1.1 canvas (checked on 2026-12-04). The C9.1 instruction names its first line as "# PRScope — design brief" and its last as "References teach principles only".

This file restates what the record attributes to the brief, each item with its source, and quotes no brief wording beyond those two markers. If the original turns up, it goes verbatim into an appendix at the end of this file; the Handoff section stays above it, because the brief came before the handoff.

## Handoff

**design/HANDOFF_SUMMARY.md takes precedence.** The authority order for the whole project is written once, in [DESIGN.md](../../DESIGN.md).

- The prototype in `design/handoff/prototype/` and the screens in `design/screens/` are references for values, structure and states.
- They are never code to paste: the stack is Svelte 5 and Astro (ADR-0013).

Design context for the skills: [PRODUCT.md](../../PRODUCT.md) (product truth) and [DESIGN.md](../../DESIGN.md) (the visual system and the taste dials per surface).

## What the product is

- A GitHub Action and Python CLI that reports a pull request's **potential** blast radius: direct and transitive dependents, related tests and an explainable 0–100 score. It never reports breakage or bug probability (SPEC §1, CLAUDE.md HC3).
- **Three surfaces:**
  - the pull-request comment (Markdown, in GitHub's own styles);
  - the explorer (one offline HTML file, uploaded as an artifact);
  - the static site (SPEC §5, ADR-0013).

## Attributed to the brief by the record

| Requirement | Source |
|---|---|
| One idea: the plotting sheet with the change at the centre | DIRECTION.md "The choice and why" |
| No radar, sonar or nautical look | ADR-0034 option B ("the brief forbids that look"); CRITIQUE-0.md ("the sonar and nautical costume the brief forbids") |
| Upright lettering for source modules, slanted for tests | DIRECTION.md "Lettering and principle 5"; ADR-0034 ("The brief requires slanted lettering for tests") |
| A first-paint "sounding": the brief's one exception to 300 ms motion | PROGRESS CD1.3 |
| A selected module three hops from the change | design/handoff/README.md (CD1.2 data) |

## Decided later, from the brief's direction

| Rule | Decided in |
|---|---|
| The mark grammar: solid = confirmed, dashed = conditional, dotted = heuristic, hatched = not analysed, magenta = this pull request; never decorative | CLAUDE.md, design-review skill, REFERENCES.md principles 1–2 |
| Slant always paired with the test mark shape and the word "test" | ADR-0034 (its justification for keeping the brief's rule) |
| The sounding retired as decoration; first paint is a 200 ms fade | ADR-0036 |
| No red, amber or green for impact; no alarm framing, fake progress, false precision or single accent word | REFERENCES.md (CD1.0), ADR-0035 |
| Limitations printed at every width | CLAUDE.md HC3, ADR-0036 |
| A senior product designer's bar: every edge, radius, focus ring and state deliberate | the C9 chunk instruction |

## Constraints the design must hold

- **From CLAUDE.md:**
  - fonts and icons are local;
  - the explorer makes no network request (HC6) and runs under a strict CSP (ADR-0013);
  - every report string is text, never markup.
- **From the design-review skill (items 4–7):**
  - tokens only: no hard-coded colour, radius, size or duration in components;
  - every interactive element has default, hover, active, focus-visible, disabled and loading states;
  - keyboard paths;
  - reduced motion as a complete design.
- **From the handoff and the C9 instruction:**
  - focus rings solid ink, never dashed and never magenta;
  - disabled never hatched;
  - WCAG AA in both themes.

References teach principles only: [REFERENCES.md](REFERENCES.md).
