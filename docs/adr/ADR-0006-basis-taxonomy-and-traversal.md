# ADR-0006 Basis taxonomy, traversal and node basis

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D6 asks how certainty is labelled and which links the blast-radius search follows. HC3 says every edge and mapping carries a basis and nothing upgrades one. honest-impact 3 says a path is as strong as its weakest edge, and honest-impact 4 says heuristics are never traversed. A4 proposes four classes.

## Options and tradeoffs
- **(a) Four ordered classes**, confirmed > conditional > heuristic > not-analysed. Confirmed and conditional edges are followed; heuristic links never are. Gain: one ordered vocabulary for every claim. Pay: `TYPE_CHECKING` imports, which never run, count as reach.
- **(b) Follow confirmed edges only** and list conditional dependents separately. Gain: no inflation from type-only imports. Pay: lazy and `try` imports are real runtime dependents and would drop out of the score; two traversals; the score would depend on coding style.
- **(c) Numeric confidence multiplied along paths.** Pay: floats or invented fractions (HC4), and numbers that read as chances of failure (HC3).

Facts: none external. The `Basis` IntEnum and min() rule are in DATA_MODEL §5.

## Decision
(a), refined:
- **Node basis.** Each path's basis is its weakest edge. An affected node's basis is the **best** path basis: the maximum over its followed paths of each path's minimum. This combines evidence for a node without upgrading any path.
- **Which path `why` shows.** `why` stays the shortest path. When the strongest path is not the shortest, `Affected` also carries `strongest_why`.
- **Type-checking edges.** An edge whose only reason is `type-checking` is traversed and listed, but RISK_MODEL does not score it (ADR-0009).
- **Where not-analysed applies.** `not-analysed` belongs to nodes and limits only, never to edges or paths. When any node is not-analysed, the affected section itself prints "N files could not be analysed; they may also depend on the change".

## Because
1. Honest results: a module with a confirmed two-hop path is not described as merely conditional, and an unparsed importer is admitted where the reader is looking.
2. Determinism: integer ordering; the layered BFS chooses predecessors by `(basis desc, path)`.
3. Simplicity: one traversal.

## Second opinion
The reviewer agreed with changes. Adopted: best-path node basis, not scoring type-checking-only edges, the not-analysed sentence in the affected section, and documenting that not-analysed is a node-only status. Its rejection of (c) matches ours.

## Consequences
- DATA_MODEL: `Affected.basis` is the best-path basis, and `Affected` gains `strongest_why` (optional).
- C6.2 implements a layered BFS that tracks the best basis per node.
- Fixtures: shortest-conditional with longer-confirmed; a TYPE_CHECKING-heavy repository.

## Revisit when
Users find conditional (non-type-checking) edges misleading in practice, which would make (b)'s split worth its cost.
