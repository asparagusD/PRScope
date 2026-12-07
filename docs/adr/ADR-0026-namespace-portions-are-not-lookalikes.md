# ADR-0026 A known namespace portion is not a strong look-alike

Status: accepted · Date: 2026-12-04 · Chunk: C7.4 · Amends ADR-0015 (a name's own namespace portions are not strong matches)

## Context
ADR-0015 made an external top-level name that equals a directory holding `.py` files a **strong** `possibly-internal` match, namespace directories included; strong matches raise `roots-suspect` and, from C7.4, the `analysis-truncated` floor (RISK_MODEL §4). A28 classifies `from ns import plugin` as external (`namespace-open`) when `ns` is a namespace package the index knows and `plugin` is in none of its portions, because an installed distribution may provide it. Under ADR-0015 that name strongly matches its own portion, so a correctly configured repository gets `roots-suspect`, and a change under `src/ns/` would be scored as a lower bound (seen on the `namespace-packages` fixture, PROGRESS). HC3 cuts both ways: no confident LOW from wrong roots, and no "roots look wrong" when they are right.

## Options and tradeoffs
- **(a) Keep ADR-0015.** Pay: every namespace-open import in a correct repository raises the warning and the floor. Reverse: trivial.
- **(b) Exclude every namespace-open name.** Gain: simple, and the classification decides. Pay: a same-named directory outside the roots (`lib/ns` when `lib` is not a root) is also excused, although it really is unanalysed.
- **(c) Exclude only the name's own portions.** A candidate directory is dropped when it is a namespace portion of the name in the layout of the snapshot being built, under a root in the search order of a file importing the name; any other directory still counts. Gain: precise. Pay: a layout lookup per external name.

Facts (checked, context7 `/python/cpython`, reference/import and glossary): a namespace package "is a composite of various portions", which "may reside in different locations on the file system"; namespace packages "allow several individually installable packages to have a common parent package".

## Decision
(c). Everything else in ADR-0015 is unchanged: the union of trees, the weak stem fallback, the stdlib exclusion, one diagnostic per name with capped candidates, the `roots-suspect` thresholds and the floor.

## Because
1. Honest results: a portion resolution already saw says nothing about wrong roots, and a directory outside every root still does.
2. Robustness: deleting `__init__.py` still cannot hide wrong roots: under wrong roots a candidate is almost never a portion at its exact path.
3. Determinism: paths are built from root and name, with `.` handled.

## Second opinion
The reviewer agreed with changes and named a per-import (b) as the strongest alternative, rejected as too coarse. Adopted: portions come from the layout being built, not always the head's; only roots in the importer's own search order count, so another project's portion still signals; tests for a PR adding `__init__.py`, two projects and a `.` root; and this record. This reverses ADR-0015's reviewer-added "namespace directories included" for the name's own portions only. The `namespace-packages` fixture still fires through `lib/ns` until C7.5 reads its configured roots `["src", "lib"]`; that is honest under the default roots.

## Consequences
- `graph.py` passes each name's excused portions to `_lookalikes`; IR §7 rule 4 is updated.
- C7.4's floor reads strong matches as defined here.

## Revisit when
Strong matches on correctly configured dogfood or sandbox repositories still exceed one in five (ADR-0015's trigger).
