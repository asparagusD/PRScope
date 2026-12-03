# ADR-0021 One context per import, with typing's own flag only

Status: accepted · Date: 2026-12-03 · Chunk: C4.4 · Supersedes ADR-0020's `branch` context and tag lists, and IMPORT_RESOLUTION §8's context table.

## Context
How does the parser label the code that encloses an import or a dynamic call? The owner's C4.4 brief has four contexts: type-checking; guarded (a try, or any other `if`, `while`, `with` or `match`); function-local, which wins over guarded; top-level (class bodies at module level included). An `else` after a TYPE_CHECKING test is guarded. IR §8 instead had a `branch` tag, kept every tag that applied, and treated `with` bodies as confirmed. ADR-0006 does not score an edge whose only reason is `type-checking`. HC3 and honest-impact 1 and 5 apply.

## Options and tradeoffs
- **(A) IR §8 as written.** Gain: precise tags. Pay: contradicts the brief; `with` stays confirmed. Reverse: model and docs only.
- **(B) The brief, completed toward the weaker claim (chosen).** One context, with precedence type-checking > function-local > guarded > top-level. `branch` is gone. Gaps filled weaker: `for` bodies and `else` are guarded; `finally` is guarded; annotations are function-local (they may be deferred); `IfExp` branches, `BoolOp` operands after the first, and comprehension bodies are guarded, and generator bodies function-local (dynamic calls only). Pay: `if __name__ == "__main__"` reads "guarded", not "branch". Reverse: the extractor and two enums.
- **(C) The brief's names, with all tags kept.** Gain: `[guarded, type-checking]` stays scored. Pay: a wider, noisier record, and a different shape from the brief's.

Checked by test: E15, E16 and E21 keep their bases; only E15's `cli` reason changes (branch → guarded). Basis is `conditional` in every non-top-level case under all options. Nothing external relied on.

## Decision
(B), and a `TYPE_CHECKING` test counts only when it is typing's own flag, never a name the file binds another way.

## Because
1. Honest results: no case is stronger than before. `with` and `finally` become weaker. "Never runs" (type-checking, unscored) is claimed only for typing's flag.
2. Determinism: one label per record, chosen by a fixed precedence.
3. Simplicity: the brief's vocabulary and one context per record.

## Second opinion
Agree with changes:
- **A rebound flag** (`TYPE_CHECKING = os.environ…`, or `from mypkg.compat import TYPE_CHECKING`) would be called type-checking and left unscored: **adopted**. The name counts only if every binding of it in the file is an import from typing or typing_extensions; the same rule applies to aliases of typing.
- **Deferred annotations** run later, if at all: **adopted**. Annotations are function-local.
- **Name ADR-0020's rejected rationale** ("loses `[guarded, local]`"): **adopted**. With precedence, the lost tag never changes the basis. The only scoring effect, type-checking over guarded, is right exactly when the flag is typing's, which the first point now ensures.
- **Keep tags for scoring only:** **rejected**. The first point closes the same failure with one representation.

## Consequences
- `ImportContext.BRANCH` and `Reason.BRANCH` are removed. IR §8 and E15 and DATA_MODEL §4 and §5 are amended.
- The model still accepts sorted tag tuples; the extractor emits one context.
- Aliases are collected file-wide, from any scope.

## Revisit when
Users need to tell a try-guarded import from an `if`-guarded one, or the scoring needs more than one reason per record.
