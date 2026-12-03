# ADR-0020 Import records and parse outcomes

Status: accepted; its `branch` context and tag lists are superseded by ADR-0021 · Date: 2026-12-03 · Chunk: C4.1 · Changes DATA_MODEL §4 (`ImportForm`, `ContextTag`, `Parsed | NotParsed`).

## Context
What does one file's parse hand to the resolver? The owner's C4.1 brief defines `ImportForm` (import, from, star, dynamic-literal), `ImportContext` (top-level, type-checking, guarded, function-local), `ImportRecord`, `FileFlags` and one `ParseOutcome { imports, flags, diagnostics }`, plus a mapping from (form, context) to basis "exactly as IMPORT_RESOLUTION.md says". IR §8 also has a `branch` context and keeps every tag that applies; E17 needs the `package=` literal; `dynamic-import` needs a line (IR §11). Outcomes are cached by blob id across snapshots (A6). HC1–HC4 and honest-impact 1, 3 and 5 apply.

## Options and tradeoffs
- **(a) The brief's shapes as written.** Gain: smallest. Pay: no `branch`, so E15's `import cli` under `if __name__ == "__main__":` would be confirmed, a stronger claim than the evidence (HC3); one context per record loses `[guarded, local]`; E17's relative literal cannot be resolved. Reverse: cheap now, costly after C5.
- **(b) The brief's shapes, completed for IR §8 (chosen).** Add `BRANCH`; `context` is `(TOP_LEVEL,)` or a sorted, unique, non-empty tuple of tags; `package` only on a relative `DYNAMIC_LITERAL`; `FileFlags.dynamic_sites` (lines) with `has_unresolvable_dynamic_import` derived; an explicit `analysed` field. Pay: three fields beyond the brief. Reverse: model-only.
- **(c) DATA_MODEL §4's `Parsed | NotParsed` union.** Gain: invalid states unbuildable by type. Pay: departs from the brief's single outcome; every caller matches on type. The explicit `analysed` field with a `__post_init__` check gives the same guarantee at runtime.

Checked in the repo: no `Basis` or `Reason` type existed in `src/`, so `model/basis.py` adds DATA_MODEL §5's two enums now. Not checked: nothing external is relied on.

## Decision
(b): the brief's types, completed so that `basis_of` and `reasons_of` reproduce IR §8 exactly, with parse diagnostics that carry no path.

## Because
1. Honest results: every IR §8 context keeps its reason, and a dynamic literal is always `conditional` + `dynamic-literal`; unknown flags never claim emptiness.
2. Determinism: records sort by line, then module, then every other field (`None` as `""`), a total order.
3. Robustness: a failed parse holds exactly one failure diagnostic, no imports and default flags; the shape cannot say more.
4. Simplicity: one outcome type, as the brief asks.

## Second opinion
Agree with changes:
- Pathless diagnostics: **adopted**, so a renamed file with the same blob never inherits the old path from the cache; C4.5 binds the path.
- The `None` in the sort key: **adopted** (`module or ""`, `package or ""`).
- Remove `too-large`, `limit-hit` and `internal-error` from the parse-failure set: **adopted**. `PARSE_FAILURE_CODES` is DATA_MODEL §3's parse row only. Size and budget skips are pipeline facts, recorded outside the cached outcome.
- An explicit `status` instead of deriving it from codes: **adopted** as the `analysed` field, checked against the codes.
- Union type: **rejected**; the brief asks for one outcome, and the check gives the same guarantee.
- Top level as `()` and contexts spelled like `Reason`: **rejected**; the brief names `top-level` and `function-local`, and `__post_init__` refuses `top-level` mixed with tags.
- The anchor rule: **adopted**. A relative literal's anchor is its `package=` literal, so IR §6's `no-package` does not apply. `__import__` with a `level` argument counts as non-literal (C4.4).

## Consequences
- DATA_MODEL §4 is rewritten to these types. The resolver (C5) reads `basis_of`/`reasons_of` and may only add `ambiguous` or `attribute-or-submodule`.
- `bindings` (an `__init__`'s top-level names, for E22) is added in C4.4 with the extractor.
- C4.2 decides what an exception outside the known list becomes. It cannot be a parse-failure code by accident.

## Revisit when
The resolver needs a fact the record does not hold, or IR §8 gains a context.
