# ADR-0029 Report caps and the writer's byte budget

Status: accepted · Date: 2026-12-04 · Chunk: C8.1

## Context
The publish job runs a strict validator on a hostile report.json (THREAT_MODEL T8). The C8.1 brief requires: a size cap checked before parsing, bounded nesting, a cap on every string and every list, and no unknown keys. Whatever the validator rejects, the writer must never produce, even for a hostile PR. ADR-0028 bounds the per-record path lists (K = 32) and asks for a whole-report byte budget. HC3: a cut must be visible. HC4: no configuration may move a cap.

## Options and tradeoffs
- **(a) Fixed caps on everything, and a writer that cuts lists by halving, with one `limit-hit`.** Gain: simple. Pay: halving overshoots, and one diagnostic does not say which lists were cut.
- **(b) As (a), plus a required `truncation` object** mapping each cut list to its true total. The writer finds the largest prefix that fits by binary search, over a fixed order of lists. Gain: the cut is exact, and every list says whether it is whole. Pay: one more field and a slower writer, which only matters for hostile input.
- **(c) Refuse to write**, giving an incomplete report, when anything is over a cap. Pay: a hostile PR can always force "analysis did not complete".

Facts (this repository, checked): `config._key` already cuts keys at 128 code points; the resolver's `detail` is a fixed word; `dynamic_sites` can hold 5,000 lines per node; the configuration accepts up to 1,024 roots and projects, project names of any length, and `max_conftest_tests` up to 1,000,000; hub-position puts a path in a factor's detail.

## Decision
(b), with these fixed values:
- **Bytes.** The writer's budget is 16,000,000 bytes, measured on the exact bytes it writes. The validator refuses more than 20,000,000 bytes, or nesting deeper than 8, before it parses. Output keeps `indent=2`, so the goldens stay reviewable; DATA_MODEL §8's compact separators are dropped.
- **Lists.** affected, tests 5,000, diagnostics 2,000 and every other top-level list 5,000 (`max_report_list`). Graph caps as before. Per-record lists hold K = 32 entries plus a count: why, strongest_why, origins, depends_on, name_matches, candidates, modules, dynamic_sites, and factor subjects.
- **Configuration.** roots and projects at most 64 each; project names at most 128 characters, refused (`config-invalid`), never cut; `max_conftest_tests` 1 to 1,000, and the validator uses the same maximum.
- **Strings.** Paths and module names 1,024 code points; diagnostic detail 256; factor detail values 1,024; words 64; versions 128; repository 140 with a pattern; SHAs by pattern. The two stats objects have closed key sets.
- **Cutting.** Over budget, the graph is dropped whole first (re-indexing a partial graph is error-prone). Then, in order: tests, affected, diagnostics other than `limit-hit`, findings, changed_dependencies, the other test lists, changed. Each list is cut to its largest prefix by binary search, gets a `truncation` entry, and a `limit-hit` names it.

## Because
1. Security: every byte the privileged job parses is bounded before and after parsing.
2. Honest results: every cut list carries its true total, and the validator checks `len < total`.
3. Determinism: fixed values, one cut order, the exact written bytes.

## Second opinion
It agreed with changes, and all are adopted:
- caps on dynamic_sites, modules, roots and projects;
- the conftest maximum;
- detail-value and SHA patterns, and closed stats keys;
- the truncation map, info diagnostics cut before findings, binary search, no partial graph;
- the budget measured on the written bytes;
- two wrong premises corrected (the facts above).

## Consequences
- C8.1 builds this; config.py narrows three ranges; pipeline count caps move into the writer.

## Revisit when
Real, non-hostile reports approach the byte budget or a list cap.
