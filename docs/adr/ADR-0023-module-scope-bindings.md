# ADR-0023 Which `__init__` bindings make a submodule edge conditional

Status: accepted · Date: 2026-12-04 · Chunk: C5 close · Refines ADR-0005 decision 2.

## Context
Which names bound in `pkg/__init__.py` drop the edge for `from pkg import c` to `pkg/c.py` from `confirmed` to `conditional [attribute-or-submodule]`? ADR-0005 and IMPORT_RESOLUTION §5 and §10 say "binds `c` at top level (an assignment, def, class or import target)". C5 had to choose what "top level" covers. The choice changes what a report claims (HC3, honest-impact 5: take the weaker claim). Outcomes are path-free and cached by blob (ADR-0020), so a binding can be judged only from the file itself.

## Options and tradeoffs
- **(a) Unconditional module-body statements only.** Gain: the literal reading, few conditional edges. Pay: `try: … except ImportError: c = None` keeps `confirmed` although `pkg.c` may be `None`, an over-claim. Reverse: cheap.
- **(b) Module scope including module-level `if`/`try`/`with`/loop/`match` blocks, walrus, type-alias and match-capture targets; not function or class bodies; an unaliased `from . import x` is not counted.** Gain: every module-scope rival is seen; E7's own import does not weaken itself. Pay: shims that never collide still weaken edges. Reverse: cheap.
- **(c) As (b), counting `from . import x` too.** Pay: E7 and every outside import of that submodule become conditional (DEBUG_LOG, C5.3).
- **(d) Any binding in the file, `global` in functions included.** Pay: weakens edges on code that may never run.

Facts:
- **Checked** (Language Reference §5.4.2, by the second opinion): "When a submodule is loaded using any mechanism … a binding is placed in the parent module's namespace to the submodule object". So `from . import x` binds `x` to the submodule itself, and a rival binding's value depends on order, which a static reader cannot know.
- **Not checked:** how common shims are whose name equals a submodule's.

## Decision
(b).

## Because
1. Honest results: every module-scope rival makes the edge conditional, and the package's own submodule binding does not.
2. Determinism and robustness: one iterative pass over a tree we already have, independent of the path.
3. Simplicity: no symbol table (IR §10).

## Second opinion
The reviewer agreed with (b), with changes:
- **An aliased `from . import legacy as users` rebinds `users`:** adopted (3243368).
- **Walrus, `type` and match captures:** adopted (3243368).
- **Amend IMPORT_RESOLUTION §5 and §10 to say "module scope":** adopted.
- **Skip absolute self-imports such as `from app.api import users` inside `app/api/__init__.py`:** rejected. The outcome does not know its own path (ADR-0020), and counting the name only weakens the edge, the safe direction.

It rejected (a) for over-claiming on shims, (c) for contradicting §5.4.2, and (d) for noise.

## Consequences
- `analysis/bindings.py` implements (b).
- Not seen: star imports, module `__getattr__`, and walrus inside decorators or defaults of module-level defs. Each leaves an edge `confirmed`, so IR §10 lists them as unsupported.

## Revisit when
Dogfood or sandbox reports show `attribute-or-submodule` on more than one in ten package-submodule edges, or symbol-level analysis (SPEC §13) is designed.
