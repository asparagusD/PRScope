# ADR-0022 A measured AST depth cap of 1,000

Status: accepted · Date: 2026-12-03 · Chunk: C4.G · Changes DATA_MODEL §10's `max_ast_depth` (200).

## Context
How deep a syntax tree does PRScope analyse? DATA_MODEL §10 had `max_ast_depth` 200, never built. HC2 asks for depth limits, HC4 for the same result wherever a run happens, and static-only 4 for iterative walks. A left-deep chain `a + b + c + …` of N terms is about N deep, and real files (string building, generated tables) reach a few hundred.

Measured (child-process probe, five chain shapes, default recursion limit). The deepest chain `ast.parse` accepts:
- 3.11.9: 2,985 from a shallow stack, but only 582 from 800 frames deep. The ceiling there is about 3 × (recursion limit − stack depth).
- 3.12.13: 2,995 at either depth.
- 3.14.3: 5,966 for unary and `not` chains, 37,202 for binary, attribute and call chains.
- Those are Windows numbers. On Linux, CPython 3.15.2 parses 100,000-level binary and attribute chains (CI run 47157835062), likely because recent CPython bounds the parser by the real C stack, which is larger there (cause not verified against CPython sources). So the platform matters too, and only a cap gives one verdict.

## Options and tradeoffs
- **(A) 200, as the table said.** Gain: small trees. Pay: ordinary long `+` chains become not-analysed, losing their edges and triggering ADR-0009's truncated floor.
- **(B) No cap; CPython's limits answer.** Gain: nothing to maintain. Pay: on 3.11 the verdict depends on how deep the caller's stack is, so the same file could differ between the CLI and pytest (HC4).
- **(C) A measured cap below every ceiling (chosen): 1,000.** Gain: the same verdict on every supported version and at any realistic call depth. Real chains stay analysed. Pay: one more iterative walk per file. Generated files deeper than 1,000 are not analysed, and most of them already fail at about 3,000 on 3.11.

## Decision
(C): `max_ast_depth` = 1,000, checked iteratively before anything else, giving `too-deep` with detail `max_ast_depth`.

## Because
1. Honest results: realistic code stays analysed, and a refused file says why.
2. Determinism: below CPython's ceiling, the cap decides, not the stack. Above about 3,000, the parser's own exception decides, and its detail may name a version's exception (A16).
3. Robustness: no walk in `analysis/` can recurse on a deep tree.

## Second opinion
Agree with changes. Its strongest alternative, a measured cap, became the decision once the 3.11 measurement confirmed its stack-depth concern.
- **A static-only ban on recursive AST helpers and self-recursive functions in `analysis/` and `model/`:** adopted. A later recursive walker would otherwise crash the whole run.
- **Amend THREAT_MODEL T7, DATA_MODEL §3 and §10, and ARCHITECTURE's parse row** (including its stale `out-of-memory`): adopted.
- **A deepest-valid fixture run on every CI Python:** adopted in the G2 checks.
- **Record that the detail beyond the ceiling depends on the version:** adopted.

## Consequences
- `ParsePolicy.max_ast_depth`. Depth wins over the import count when both are exceeded.
- `out-of-memory` remains reserved and unused.

## Revisit when
A supported Python version's measured ceiling falls below about 1,500 at realistic call depth, or users report real files over 1,000 deep.
