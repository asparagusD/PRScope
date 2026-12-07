# ADR-0016 Impact model: import-time reach through `__init__` counts

Status: accepted · Date: 2026-12-03 · Chunk: C1.G · Amends ADR-0009 (active `__init__` changes)

## Context
ADR-0009 excluded `package_init_only` dependents from every score count, so that version bumps would not look like hub changes. The G0 review (W2) showed that this made package-root side effects the cheapest LOW. Adding `from . import _compat; _compat.patch()` to `mypkg/__init__.py` scored 12 with 400 importers, although Python runs `__init__` for every `import mypkg.x` (Language Reference §5, as quoted in IR §5). A second review showed two more gaps: editing `_compat.py`, which `__init__` already imports, bypassed a rule that only looked at `__init__` edits; and the inert list was open-ended ("such as").

## Options and tradeoffs
- **(a) ADR-0009 unchanged.** Pay: the evasion.
- **(b) Always count package-init-only dependents, in direct reach as well.** Pay: version bumps score HIGH again (R7).
- **(c) Count them in transitive reach `A` only when the `__init__` they go through executes changed code**, and never in direct reach or hub position. Pay: one ordered AST comparison per changed `__init__`, and a re-export edit now counts as reach (it is real import-time reach).

Facts: the Language Reference §5 quote was checked in C1.2. `ast.dump` omits positions by default; the reviewer checked this.

## Decision
(c):
- **When they count.** A `package_init_only` dependent counts in `A` when the `__init__.py` its package-init edge targets is an **actively** changed file, or an affected node that is not itself `package_init_only` (its import edges reach changed code).
- **Inert.** A change is inert only when every differing top-level statement, compared as an **ordered** sequence of `ast.dump` text, is a constant expression (a docstring), or an assignment of a constant, or of a list or tuple of constants, to exactly one plain name from a closed list: `__version__`, `__version_info__`, `__all__`, `__author__`, `__license__`, `__copyright__`, `__email__`. An annotation is allowed only if it is a name or a string constant.
- **Active.** A parse failure on either side, an added `__init__.py` and a deleted `__init__.py` are all active.
- **New flag.** `init_changed_active` (8 points) replaces `init_changed_with_dependents` (5 points) when the changed `__init__` is active and has importers.
- **Disclosure.** The reach reason string states how many of `A` count only through package initialisation.
- **Unchanged from ADR-0009:** the six factors, type-checking-only exclusion, merge-base population, `saturation`, the uncalibrated statement and the `import-no-longer-resolves` floor.
- **Changed floor.** `analysis-truncated` also applies on ADR-0015's strong match.

Goldens: **R8** (untested, N = 420, 400 dependents) 20 + 2 + 5 + 8 = **35 medium**; **R8b** (one test imports `mypkg.sub`) 20 + 2 + 0 + 8 = **30 medium**; **R7** (version bump) stays **11 low**. Honest limit: in a 4,000-module monorepo where `mypkg` holds 400 modules, the same change gives 8 + 2 + 5 + 8 = 23, low, because it reaches 10 % of the code.

## Because
1. Honest results: import-time reach is counted wherever it truly runs, and version bumps stay quiet.
2. Robustness: an ordered comparison and a closed list leave no gaming room in the inert rule.
3. Determinism: a pure AST comparison, with `ast.dump` text fixed per Python minor (A16).

## Second opinion
The G0 reviewer proposed (c). A second review of this ADR agreed with changes, and all of them are adopted: the path-based rule (the `_compat` bypass), the closed allowlist, the ordered comparison, add and delete as active, R8b stated honestly plus a larger flag, and reason-string disclosure.

Not adopted: counting these dependents in direct reach, which would bring back the noise of R7-style repositories.

## Consequences
- RISK_MODEL §2, §3.6 and §9 and DATA_MODEL §10 are updated.
- C4.3 keeps ordered top-level dumps for `__init__.py` files only; C7.4 implements this.
- A property test: an inert statement changed into a call never lowers the score.

## Revisit when
Dogfood reports show inert or active misclassifications.
