# ADR-0005 Edge semantics: kinds kept apart, ambiguous attributes weakened

Status: accepted · Date: 2026-12-03 · Chunk: C1.6 · Decision 2 refined by ADR-0023

## Context
D5 asks which edges an import statement creates. IMPORT_RESOLUTION.md (IR) §4–9 is the starting position: ancestor package-init edges, submodule before attribute, no edge for an unresolved import, ambiguity by root order. HC3 forbids upgrading a basis. A5 promises that importers reached only through package-init edges are shown separately.

## Options and tradeoffs
- **(a) IR as written.** Gain: no dependent lost. Pay: the per-edge merge took kind and basis separately, which **upgrades evidence**. In one file, `import a.b.c` gives a confirmed package-init edge and `if TYPE_CHECKING: from a import X` gives a conditional import edge. Merged, they became "import · confirmed", which neither statement supports.
- **(b) No ancestor edges.** Pay: hides package-initialisation effects. Checked (Language Reference §5): "Importing `parent.one` will implicitly execute `parent/__init__.py` and `parent/one/__init__.py`."
- **(c) Attribute first, as CPython does.** This reads the `__init__`'s top-level bindings. Checked (§7.11): from-import checks the attribute, "if not, attempt to import a submodule". Pay: star imports, conditional definitions and `__getattr__` make "not bound" unknowable, and the bindings are a partial symbol table (IR §10).

## Decision
(a), changed in three ways:
1. **Merge per `(src, dst, kind)`.** A file can have both an `import` and a `package-init` edge to the same target, each with its own strongest basis, reasons and lines. Within one kind, the strongest evidence wins.
2. **`attribute-or-submodule`.** When `from a.b import c` finds both a submodule `a/b/c.py` and a top-level binding of `c` in `a/b/__init__.py` (an assignment, def, class or import target), the submodule edge is `conditional` with reason `attribute-or-submodule`. Both edges are kept.
3. **Package-init edges are traversed** for reachability. An affected node whose every followed path contains a package-init edge is `package_init_only`, listed separately, and excluded from direct, transitive and fan-in counts in the score (ADR-0009). Unresolved imports still give no edge (SPEC §11.8). Ambiguity is resolved by root order, `conditional` (A26).

## Because
1. Honest results: no claim stronger than its statement, and a version bump in a root `__init__` no longer looks like a hub change.
2. Robustness: no dependent is dropped.
3. Simplicity: the binding check is one pass over an AST we already have.

## Second opinion
The reviewer agreed with changes, and all of them are adopted: per-kind merge with a fixture, the `attribute-or-submodule` reason (E8 and IR §10 updated), package-init edges excluded from the score counts, an explicit traversal rule, and a version-bump worked example in RISK_MODEL. It confirmed that "no edge when unresolved" and the root-order ambiguity rule are sound.

## Consequences
- C4.3 records top-level bindings of `__init__.py`.
- C5.4 merges by kind.
- DATA_MODEL `Reason` gains `attribute-or-submodule`.
- New fixtures: `ir-21-merge-kinds` and `ir-22-attr-or-submodule`.

## Revisit when
Symbol-level analysis (SPEC §13) is designed. Re-exports and the attribute rule would then be decided by names.
