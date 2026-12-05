# Product

<!-- impeccable:product-schema 1 -->

Written in C9.1 (2026-12-04) by `/impeccable init`, with the interview replaced by the record. The authority order for design is in DESIGN.md. CLAUDE.md forbids stopping to ask the maintainer, so every fact below comes from docs/SPEC.md, CLAUDE.md, the ADRs or design/HANDOFF_SUMMARY.md, and names its source.

## Platform

web

## Stack

Svelte 5 (runes) and Vite for the one-file explorer; Astro (static output) with Svelte islands for the site; TypeScript 6 strict; no React outside `web/site/src/demos/`; GSAP on the site only (ADR-0013, web/package.json).

## Users

From SPEC §3:
- **Pull-request reviewers.** They want to see, before approving, which modules sit downstream of the change.
- **Pull-request authors.** They check the reach of their change and its related tests before asking for review.
- **Maintainers of small and mid-sized Python repositories**, open source included. They want impact context without paying for a service or running infrastructure.
- **Teams with growing Python codebases** where nobody holds the whole import structure in their head any more.

The situation is a code review in progress. The reader is on GitHub's pull-request page, or has opened the explorer artifact from the run, and decides how carefully to review.

## Product Purpose

Understand the potential impact of a pull request before merging it (SPEC §1). PRScope reads the repository statically and builds the internal import graph. It finds direct and transitive dependents and related tests, and keeps one comment up to date with an explainable 0–100 score. Success: a reviewer sees, in seconds, what the change sits underneath and how sure PRScope is of each link.

## Positioning

A static, explainable, free map of a change's reach. Every edge and test link carries its basis: confirmed, conditional, heuristic or not analysed. Nothing ever upgrades a basis, and the limitations are always printed (CLAUDE.md HC3). It is not an AI reviewer, a test runner or a bug predictor (SPEC §12, ARCHITECTURE §10).

## Operating Context

- The comment renders in GitHub's light and dark themes with no CSS of its own.
- The explorer is one HTML file downloaded from the Actions run and opened from disk, offline, under a strict CSP.
- The site is static and served by GitHub Pages; its demo embeds a real report labelled as a demo (ARCHITECTURE.md §8).

## Capabilities and Constraints

- Static only: no execution of analysed code (HC1).
- Deterministic output (HC4).
- No backend, account, telemetry or network request from the explorer or the site (HC6).
- Reports cap the graph at 2,000 nodes; the explorer aggregates above 300 (ADR-0014).
- Python only in the MVP (SPEC §3).

## Brand Commitments

- The name PRScope.
- The design language "Soundings" and its mark grammar: solid = confirmed, dashed = conditional, dotted = heuristic, hatched = not analysed, magenta = this pull request. The grammar is never decorative (CLAUDE.md).
- Words: "potential impact", never "breakage"; levels Low, Medium and High, with no hue (ADR-0035).

## Evidence on Hand

- Real reports: PRScope's own commits (for example 3541022 against 50edf97, which CD1.2 drew).
- The fixture catalogue in `tests/support/`.

No users, testimonials, benchmarks or adoption figures exist; none may be invented (honest-impact).

## Product Principles

1. Potential impact, said plainly, with every claim's basis beside it.
2. Show what was not analysed. A blank never reads as safe.
3. The same commits give the same picture.
4. The comment is the product. The explorer and site explain it, and never contradict it. Until C13.5 aligns the comment with the handoff (§7), the explorer follows the handoff: 55 related tests, the level word in sentence case.

## Accessibility & Inclusion

WCAG 2 AA in both themes. Full keyboard paths, with a sortable table twin for every picture. Reduced motion is a complete design. Forced-colours mode keeps every meaning through pattern, shape and words. Nothing is told by colour alone (REFERENCES.md principles 1, 8, 9, 10).
