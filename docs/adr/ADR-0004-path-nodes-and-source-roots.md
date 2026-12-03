# ADR-0004 Path-keyed nodes, per-root module index, explicit projects

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D4 asks how modules are identified and where import names resolve. SPEC §5 F2 keys nodes by path. SPEC §6 and §9 auto-detect `src` or `.`. Monorepos defeat auto-detection (SPEC §9). IMPORT_RESOLUTION §2–3 and A29 propose roots and projects.

## Options and tradeoffs
- **(a) Repo-relative path nodes, a module index per root, auto-detected roots overridable from config, optional projects.** Gain: one node per file even when it has two dotted names (`app.x` under `src`, `src.app.x` under `.`). Pay: roots must match how the code is really imported.
- **(b) Dotted-name nodes.** Pay: duplicates and collisions across roots, and ghosts become awkward.
- **(c) Infer roots from packaging metadata** (setuptools `package-dir`, hatch or poetry `packages`). Gain: fewer configured monorepos. Pay: many formats, `setup.py` cannot be read statically (HC1), and more ways to be silently wrong.

Facts: none external; IMPORT_RESOLUTION's PEP 420 quotes were checked in C1.2.

## Decision
(a), with these refinements:
- `src` is auto-added as a root only if it has `.py` files **and no `src/__init__.py`**. When `src` is itself a package, `.` is its root, and relative imports in `src/` keep working.
- Roots are validated **per snapshot**. A root is valid if it exists in either snapshot, and each snapshot's index uses the roots present there. Deleted roots still produce ghosts.
- The diagnostic `roots-suspect` is always shown in Limitations. It fires when the repository has at least 20 source modules and 0 internal edges, or when `.py` files sit under nested `src/` directories that are not roots. It never changes resolution.
- Packaging metadata is a later **hint-only** diagnostic, not a resolution input.

## Because
1. Honest results: an unconfigured monorepo must say "roots look wrong" rather than score a reassuring 0.
2. Determinism: roots come only from merge-base configuration and trees.
3. Simplicity: (c) is deferred until a diagnostic shows it is needed.

## Second opinion
The reviewer agreed with changes, and all of them are adopted: the `src/__init__.py` exception, per-snapshot roots, `roots-suspect`, and an amendment for the default-roots change (A32). (c) is kept as a later hint.

## Consequences
- C5.1 implements the roots and the index.
- IMPORT_RESOLUTION §2 is updated.
- New diagnostic `roots-suspect`; policy value `roots_suspect_min_modules = 20`.
- The README tells monorepos to configure roots or projects.

## Revisit when
`roots-suspect` fires on more than one sandbox or dogfood repository that has a standard packaging layout.
