# ADR-0007 Deleted, renamed and type-changed modules

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D7 asks how dependents of modules that no longer exist at head are found, and how an import that no longer resolves is reported. SPEC §9 uses ghost nodes and admits the head-only gap. A6 proposed building a full merge-base graph.

## Options and tradeoffs
- **(a) Full graphs at both commits**, cached by blob id. Gain: everything is comparable. Pay: a second resolution pass and a second graph type in tests. It also does not enlarge the affected set. An unchanged importer of a deleted module still imports it, so the ghost already finds it. An importer that stopped importing must have been edited, so it is a changed file, and changed files are never "affected" (SPEC §5 F3).
- **(b) Head graph, ghosts, a names-only merge-base index, and merge-base parses of changed files only.** Gain: the same affected set and the same findings at a fraction of the work. Pay: an unchanged importer that is not-analysed at head but parsed at the merge-base is missed; the limit policy covers that case (ADR-0009).
- **(c) SPEC §9 as written (ghosts from deletions only).** Pay: misses type changes and other "stopped resolving" cases.

Facts: none external.

## Decision
(b). **This changes the starting position (full base graph).** Specifically:
- The merge-base index is built from `ls-tree` names, and only changed Python files are parsed at the merge-base.
- **Ghosts** come from deleted, renamed **and type-changed** `.py` files (A30).
- **`import-no-longer-resolves`** is defined generically: an import that resolved internally at the merge-base and does not resolve internally at head, whatever the cause (deletion, type change, a root move, shadowing).
- For a changed file, comparing its merge-base and head imports gives the info finding `import-dropped-in-change` ("X stopped importing D in this PR").
- **Roots caveat.** If the PR changes `source_roots`, `projects` or `exclude`, these findings carry "roots changed in this PR; computed with merge-base roots", and the score floor does not apply to them.
- **Parse budget.** The budget is counted per snapshot. Order: changed files, then files that exist at the merge-base, then files added in the PR, each by path. The blob cache is keyed by oid only, so results do not depend on order.

## Because
1. Honest results: the generic definition catches type changes, which the ghost-only rule missed. The roots caveat stops a self-consistent migration from looking alarming.
2. Robustness: a PR cannot push real importers out of the parse budget with added bulk files.
3. Simplicity: one graph, not two.

## Second opinion
The reviewer agreed with changes. Adopted: the honest restatement (we switched to (b)), the generic finding, ghosts for type changes, the roots caveat with no floor, and per-snapshot budgets with a fixed order.

## Consequences
- A6 is changed.
- DATA_MODEL gains finding `import-dropped-in-change`, and `import-no-longer-resolves` is redefined.
- C6.3 implements; fixtures cover symlink replacement, layout migration and bulk added files.

## Revisit when
A real case shows an unchanged importer missed because it is not-analysed at head only.
