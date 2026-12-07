# ADR-0024 Python 3.15 lazy imports are conditional

Status: accepted · Date: 2026-12-04 · Chunk: C7.0 · Amends ADR-0008 (lazy edges count in the test gap)

## Context
PEP 810 (Python 3.15) adds `lazy import x` and `lazy from m import y`. Until now such a statement was an ordinary record, `confirmed` at top level when PRScope runs on 3.15, and a syntax error (file not analysed) on 3.11–3.14 (A16). `confirmed` claims the import runs whenever the importer is imported, which a lazy import does not (HC3, ADR-0006). The test gap and reach count every edge except type-checking-only ones (RISK_MODEL §5, ADR-0008).

## Options and tradeoffs
- **(a) Keep `confirmed`.** Gain: no code. Pay: a stronger claim than the evidence. Reverse: trivial.
- **(b) `conditional` with a new reason `lazy`, from `is_lazy` and from a literal `__lazy_modules__`.** Gain: covers both written forms. Pay: `__lazy_modules__` is checked per statement and can change between statements, and modelling it while ignoring the interpreter-wide modes is arbitrary. Adding `lazy` to a type-checking record would make an unscored edge scored.
- **(b-lite) `conditional` with reason `lazy`, from `is_lazy` only, and only where the context would be `top-level`.** Gain: one syntactic rule, and no other context changes. Pay: imports made lazy through `__lazy_modules__` or a global mode stay `confirmed`; that is a stated limitation. Reverse: one enum value.
- **(c) Reuse `local`.** Pay: the note would say "function-local", which is false (IR §8).
- **(d) Do not follow lazy edges.** Pay: hides real dependents; first use loads the module.

Facts (checked, context7 `/python/cpython`, current docs):
- a lazy import binds a proxy, and "the actual module is loaded on first use of that name";
- `lazy` is a SyntaxError in a function, a class body and `try`/`except`/`finally`, and for star and `__future__` imports;
- `is_lazy` "records the source syntax. It does not reflect runtime controls such as `sys.set_lazy_imports()` or `module.__lazy_modules__`";
- `-X lazy_imports`, `PYTHON_LAZY_IMPORTS` and `sys.set_lazy_imports("all")` make eligible imports lazy at runtime.

Not checked: whether `lazy` is accepted inside a module-level `if` (the rule does not depend on it). The reviewer checked that the PEP allows `lazy` in a `with` block.

## Decision
(b-lite): a statement written lazy whose context would be `top-level` gets context and reason `lazy`, basis `conditional`. Every other context keeps its own tag, and nothing else is read.

## Because
1. Honest results: a module loaded on first use, if at all, is not claimed as confirmed, and the label says why.
2. Honest results: a type-checking edge never gains a scored reason.
3. Simplicity: one syntactic rule, no runtime modelling.

## Second opinion
The reviewer agreed with changes and preferred (b-lite) over (b). Adopted: `is_lazy` only; top-level only, with a type-checking test; the label's meaning in IR §8; the limitations in IR §10; ADR-0008 and RISK_MODEL amended. Deferred: the report schema records the new enum value with the C7.4b bump to 0.6, since no validator exists before C8.1.

## Consequences
- `ImportContext.LAZY` and `Reason.LAZY`. Scores do not change: conditional edges count fully (RISK_MODEL §5), and a lazy edge counts in the test gap like `local` and `guarded` (amends ADR-0008's list).
- IR §10 lists `__lazy_modules__`, the lazy-import modes and the filter as unsupported.

## Revisit when
Lazy imports through `__lazy_modules__` are common in analysed repositories, or Python makes laziness visible in the syntax tree.
