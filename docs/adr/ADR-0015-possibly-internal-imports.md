# ADR-0015 Detect imports that are probably internal under wrong roots

Status: accepted; its "namespace directories included" rule for a name's own portions superseded by ADR-0026 · Date: 2026-12-03 · Chunk: C1.G · Extends ADR-0004

## Context
The G0 review (weak point W1) found that wrong roots fail silently. Take a Django layout with `backend/core/__init__.py` and no root configured, where the code does `from core.models import X`. The index only knows `backend.core.models`, so `core` is classified external, with no edge and no diagnostic (IR §7 rule 4). Relative imports keep `roots-suspect` quiet, and a change to a module with 80 importers scores LOW. Unknown reach is shown as a confident LOW (HC3). Configuration comes from the merge-base (ADR-0010), so the PR cannot fix its own report.

## Options and tradeoffs
- **(a) Footer only.** Print the roots used (pre-mortem 1). Pay: reviewers cannot tell that `.` is wrong.
- **(b) A `possibly-internal` diagnostic** for an external-classified import whose top-level name matches a directory or module in the tree. Gain: deterministic, from tree data alone. Pay: false alarms, and a PR could remove the matching directory to avoid the signal.
- **(c) Auto-add roots from the signal.** Pay: guessing changes resolution (HC3).

Facts: none external.

## Decision
(b), hardened:
- **Strong match.** The top-level name equals a directory that holds `.py` files, with or without `__init__.py`, in the **union of the merge-base and head trees**. Deleting `__init__.py` or the directory in the PR therefore cannot remove the signal.
- **Weak match.** The name equals a module stem, excluding names in `sys.stdlib_module_names` (these already get `shadows-stdlib`). Weak matches are informational only.
- **Reporting.** One `possibly-internal` diagnostic (info) per top-level name. It carries a match count and at most 20 candidate paths, sorted. Resolution never changes.
- **`roots-suspect`** fires when strong matches number at least 1 **and** either `count ≥ possibly_internal_min_count` (20) or `100·count ≥ possibly_internal_min_percent (10) · internal_edges`, in integer arithmetic.
- **Score.** If a changed file's path lies under a strongly matched directory, the score is a lower bound with the `analysis-truncated` floor (ADR-0016).
- **Fixtures.** `ir-23-unconfigured-backend`, plus variants where the PR deletes `backend/core/__init__.py` and where the project has a `myapp/logging.py` stem.

## Because
1. Honest results: unknown reach cannot present itself as LOW, and the PR under review cannot switch the signal off.
2. Determinism: tree names only, in integer arithmetic.
3. Robustness: the stdlib exclusion and per-name aggregation keep the noise bounded (T18).

## Second opinion
The G0 reviewer proposed (b). A second review of this ADR agreed with changes, and all of them are adopted:
- the union of trees with namespace directories counted;
- the floor condition rephrased as "a changed file lies under a strongly matched directory";
- `count ≥ 1` with integer percentages;
- the stdlib exclusion, one diagnostic per name, and capped candidates;
- the two fixture variants.

## Consequences
- IMPORT_RESOLUTION §2, §7 and E23, DATA_MODEL §3 and §10, and RISK_MODEL §4 are updated.
- C5.1 builds the name index; C7.4 applies the floor.

## Revisit when
`possibly-internal` (strong) fires on more than one in five correctly configured dogfood or sandbox repositories.
