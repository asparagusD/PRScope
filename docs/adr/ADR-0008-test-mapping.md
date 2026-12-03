# ADR-0008 Test mapping

Status: accepted, amended by ADR-0024 (lazy edges count) and ADR-0025 (Django `tests.py` is a default test pattern) · Date: 2026-12-03 · Chunk: C1.6

## Context
D8 asks which tests are "related" to the change and which changed modules count as untested. SPEC §5 F4 defines import and naming heuristics, and SPEC §5 F4 forbids claiming that tests exercise the change. A12 adds conftest scope. RISK_MODEL's test gap uses "import-confirmed".

## Options and tradeoffs
- **(a) Import relations from the graph, name match and conftest scope as heuristic relations never traversed, and an "untested" score input from direct confirmed imports only.** Pay: libraries tested through their public package (`import mylib`, with code re-exported from `mylib/sessions.py`) always pay the full test gap. Pytest's in-function imports (`conditional[local]`) never count, which is inconsistent with how reach counts them.
- **(b) Imports only, no names.** Gain: less noise. Pay: suites that test through subprocesses lose their only link; this changes SPEC's visible behaviour.
- **(c) SPEC as is, with name matches equal to imports.** Pay: an empty `test_foo.py` would lower the score.

Facts: Django's default `tests.py` layout is **not checked**.

## Decision
(a), with these changes:
- **Counting for the test gap.** A test counts as importing a changed module M if it reaches M through followed edges whose intermediate nodes are only `__init__.py` re-export hops. Edges with reason `local` or `guarded` count, the same as for reach; `type-checking` edges do not. The basis is the weakest edge, and it is shown.
- **Two names for two lists.** `no_importing_test` is the score input: changed live source modules. `no_related_test` is the informational list: changed and affected modules with no related test under any relation. Both are in `stats`, and the factor detail lists the modules it charged.
- **Scoped name matching.** Matches are made within the same project. A stem shared by more than one source module there gives `name-match-ambiguous` and no relation.
- **Django's `tests.py`** stays out of the default patterns until verified. The README shows how to add it.

## Because
1. Honest results: one definition per list, and naming never satisfies the gap.
2. Robustness: good testing practice (public API, local imports) is not penalised.
3. Simplicity: the same edge rules as reach.

## Second opinion
The reviewer agreed with changes. Adopted: the re-export hop rule, local and guarded edges counting, two named lists, and scoped name matching. Deferred: Django `tests.py`, until verified from Django's documentation (C7.1).

## Consequences
- DATA_MODEL `stats` gains `no_importing_test` and `no_related_test`, replacing `untested`; `Relation` gains a diagnostic for ambiguous name matches.
- C7.1 and C7.2 implement this; fixtures cover a public-API library, local test imports and a 30-app name clash.

## Revisit when
Name-match ambiguity diagnostics dominate the reports of real repositories.
