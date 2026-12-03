# ADR-0028 Bounded path lists in report.json

Status: accepted · Date: 2026-12-04 · Chunk: C8.0

## Context
report.json writes each affected and test record's `why`, `strongest_why` and `origins` in full. A chain of n modules gives about n²/2 path entries, and `origins` grows with affected × changed. `max_report_affected` caps the count, not the length (G4 scope note, PROGRESS follow-up). The publish job refuses a report.json over 20,000,000 decompressed bytes (DATA_MODEL §10), and ADR-0011 asks for a worst-case size computed from the caps. HC3: a shortened list must say so. HC4: the bound must not vary with configuration.

## Options and tradeoffs
- **(a) Elide per record.** Keep a path of up to K nodes whole; a longer one keeps its first and last K/2 nodes, with a count. `origins` keeps its first K entries, with a total. Gain: records stay self-contained; `hops`, `why[1]` and `why[-1]`, all a renderer uses today, are exact. Pay: the middle of a long chain is not in the report. Reverse: a schema change. Alone, it does not bound the size: 5,000 records × about 97 paths × 1,024 code points is far over 20 MB (checked against the caps).
- **(b) Pointer tree:** only `why[1]` per record, with the path rebuilt by following records. Gain: exact and linear. Pay: a node's `why` at its level is not always its predecessor's `why` (blast_radius.py `_Walk.path`, checked), so `why` would be redefined and the G4 oracle rewritten. `strongest_why` comes from separate walks and does not compose. Test records can point at test files outside `affected`.
- **(c) Whole-report byte budget:** records are written in their order until the budget is spent, then `limit-hit`. Gain: the only way to prove a worst-case size. Pay: lists can end early (disclosed).
- **(d) Edge-index paths:** still quadratic, and the report graph is itself capped and truncated.

## Decision
(a) and (c) together: each path list is bounded by the fixed schema constant K = 32, and report.json gets a whole-report byte budget enforced by the writer.

## Because
1. Security: only (c) bounds what the privileged job reads; (a) keeps records small enough that the budget rarely cuts.
2. Honest results: every cut is counted in the record or reported as `limit-hit`, and the weakest edge is named even when it falls in an elided middle.
3. Determinism: K is a schema constant, not policy, so no configuration can change it.
4. Simplicity: `why` keeps its definition and the G4 oracle stands, unlike (b).

## Second opinion
It agreed with changes:
- The byte budget is needed whatever else is chosen. Adopted.
- K is a schema constant. Adopted.
- Explicit totals. Adopted: `hops` already fixes the length of `why`; `strongest_hops` and `origin_count` are added, and the validator checks the arithmetic.
- `limiting_edge` (importer, imported, first line, basis) on each record whose `why` is weaker than confirmed. Adopted.
- Renderers mark elisions, and the explorer takes full chains from `prscope why`, never by composing records. Adopted.

## Consequences
- C8.1 implements all of this in schema 1.0: the K bound on `why`, `strongest_why` and `origins` in affected and test records; `strongest_hops`, `origin_count` and `limiting_edge`; the byte budget in the canonical writer, records in (hops, path) order; and a test of the worst case at 1,024 four-byte code points per path.
- The analysis keeps full paths; the score and `prscope why` are unaffected.
- C8.2 prints "… n more …" wherever an elided path is shown.

## Revisit when
Real reports carry chains longer than 32, or the budget cuts a report that is not hostile.
