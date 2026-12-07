# Import resolution

Status: design, C1.2. The resolver (C5) is written against this file rule by rule, and the worked examples in §12 become fixtures verbatim. Citations: `SPEC §n` is docs/SPEC.md, `A<n>` is in [SPEC_AMENDMENTS.md](../SPEC_AMENDMENTS.md), and `HC<n>` is a hard constraint in CLAUDE.md. Quotes from the Python Language Reference (3.15 docs, §5 "The import system" and §7.11 "The import statement") and from PEP 420 were fetched on 2026-12-03.

## 1. Scope

We model what a static reader can know from two git trees and the configuration (HC1). Resolution is a pure function of the module index, the importing file and the import statement. We do **not** model runtime `sys.path` (including edits to it), `.pth` files, import hooks, meta-path finders, zip imports, installed distributions or editable installs, and `PYTHONPATH` set by a test runner (SPEC §9 "Known limits"). The source roots stand in for `sys.path`, and the README says they must be configured to match how the code is really imported.

## 2. Source roots and projects

- **Configured roots win.** `[tool.prscope] source_roots` from the configuration snapshot (A7) is an ordered list. Earlier means higher priority, as on `sys.path`.
- **Default (A32, ADR-0004).** When `source_roots` is absent, the roots are `["src"]` if the tree has at least one `.py` file under `src/` **and no `src/__init__.py`**, otherwise none. When `src` is itself a package, `.` is its root, so relative imports inside it keep working.
- **Repository root last.** `.` is always appended as the lowest-priority root (SPEC §9).
- **Validation.** A root must be a relative POSIX path with no `..` and no leading `/`, and must exist as a tree in at least one snapshot. Each snapshot's index uses the roots present in it, so a deleted root still yields ghosts. An invalid root gets a `bad-root` diagnostic and is ignored. Roots are deduplicated, keeping the first occurrence.
- **Roots that look wrong.** `roots-suspect` (always shown in Limitations) fires when there are at least `roots_suspect_min_modules` (20) source modules and 0 internal edges, or when `.py` files sit under nested `src/` directories that are not roots. It also fires when strong `possibly-internal` matches number at least 1 and reach `possibly_internal_min_count`, or `possibly_internal_min_percent` of internal edges in integer arithmetic (ADR-0015). It never changes resolution (ADR-0004).
  - **As built (C7.4 prerequisite).** One warning per reason, with `detail` `no-internal-edges`, `nested-src` or `possibly-internal` and no path. "Internal edges" are the head graph's `import` edges (package-init edges excluded); "source modules" are its non-ghost source nodes. A **match** is one file importing a strongly matched top-level name, so 80 importers of `core` are 80 matches. A nested `src` is a directory named `src` below the top level, holding Python files, that is not a root.
- **Projects (monorepos).** Projects are optional. Each one names its own roots:

  ```toml
  [tool.prscope]
  source_roots = ["libs/common/src"]          # shared roots
  [[tool.prscope.projects]]
  name = "api"
  roots = ["services/api/src"]
  [[tool.prscope.projects]]
  name = "worker"
  roots = ["services/worker/src"]
  ```

- **Search order per file.** A file belongs to the project whose root contains it; with nested roots, the longest one wins. Its imports are searched in its own project's roots (in order), then in the shared roots, then in `.`. A name found only in another project's roots gives an `other-project` diagnostic and no edge, because projects are separate import worlds. With no projects declared, every file uses the shared roots and then `.`.
- **Own name and package.** A file's own dotted name comes from the longest root that contains it (SPEC §9). `src/app/api/users.py` under `src` is `app.api.users`, and its package is `app.api`.

> **Tradeoff: roots stand in for `sys.path`.** Gain: deterministic and explainable, using data in the repository only (HC4). Pay: a repository that edits `sys.path` or depends on an editable install resolves differently than at runtime, and auto-detection is often wrong for monorepos (SPEC §9, so the README asks for explicit roots). Checked: nothing external, since this is SPEC §6/§9 behaviour.

## 3. The module index

The index is built per snapshot, from the snapshot's tree entries only (A18):
- **Files.** For each root `R` and each `.py` file below it, the path relative to `R` gives a dotted name: `R/a/b/c.py` is `a.b.c`, and `R/a/b/__init__.py` is `a.b` (a **regular package**).
- **Valid names only.** A path component that is not a Python identifier (`str.isidentifier()` is false, or `keyword.iskeyword()` is true), or a file stem containing a dot, gets no name under that root. Such files are still graph nodes, but nothing can import them. Their relative imports get `unresolved-relative` with detail `not-importable` (§6). The code `not-importable` itself is reserved: defined in model/diagnostics.py, never emitted (C13.4).
- **Namespace portions.** A directory below `R` that has no `__init__.py` but contains `.py` files at any depth is a **namespace portion** (PEP 420). It has a name but no file, so it can never be an edge target.
- **Package before module.** Within one directory, a package beats a module of the same name. PEP 420 says the scan first checks for "`<directory>/foo/__init__.py`" and only "if not" a "`<directory>/foo.{py,…}`" module. The losing `foo.py` gets `shadowed-module`.
- **Across roots, the first root that has the top-level name wins.** It must have it as a regular package or a module; namespace portions are combined only when no root does. PEP 420: "If the scan completes without returning a module or package, and at least one directory was recorded, then a namespace package is created." Submodules of a regular package come only from that package's directory. Submodules of a namespace package come from all of its portions, in root order.
- **Not in the index.** Excluded files (SPEC §5 F2 exclusions and `exclude` globs) are left out. An import that would reach one finds no index entry, so it is `unresolved-internal` when its top-level name is internal, or external when the top-level name is unknown; either way there is no edge. The code `excluded-target` is reserved: defined in model/diagnostics.py, never emitted (C13.4). Symlinks and submodules were dropped at the snapshot stage, and an import that would reach one is handled the same way, with no note text.
- **Still in the index.** Oversize and unparseable files stay in. They are valid targets, and their own imports are unknown (basis `not-analysed`, §8).
- **Ghost names (A6, SPEC §9).** For every Python file deleted, renamed or type-changed by the PR (ADR-0007), the merge-base names are kept as ghost entries. They are used only when the head index has no entry for that name.

## 4. One import statement, step by step

1. **Context.** Determine the statement's context basis (§8).
2. **Base name.** For an absolute import, the dotted name in the statement. For a relative import, work out the anchor package first (§6).
3. **Resolve** against the importing file's search order (§2), using §5.
4. **Classify** (§7). Only internal results produce edges.
5. **Emit edges** `importer → target` with a `kind` and a basis:
   - `kind` is `import` for the statement's target, or `package-init` for an ancestor `__init__.py` (A5).
   - Self-edges are dropped.
6. **Merge (ADR-0005).** Statements yielding the same `(importer, target, kind)` merge into one edge. An `import` edge and a `package-init` edge to the same target stay **separate edges**, so one kind's evidence never strengthens the other's.
   - **basis:** the strongest of that kind's bases, since one unconditional statement is sufficient evidence for that kind;
   - **reasons:** the union of the reasons of the statements at that basis, sorted;
   - **lines:** the line of every distinct record, sorted. Records identical in form, module, names, level and context are one record with the first line (C4.3), so repeating the same statement in the same context adds no line.
7. **Traversal.** Package-init edges are traversed like any followed edge. An affected node whose every followed path contains a package-init edge is `package_init_only`. It is listed separately and not scored (A5, ADR-0009).

## 5. Absolute imports

The Language Reference §7.11 gives Python's rule for `from M import n`: "check if the imported module has an attribute by that name", and "if not, attempt to import a submodule with that name". A static reader cannot see attributes, so where both readings are possible we use the submodule when it exists in the index. That is the reading that names a file, and §10 explains why it is not narrower than Python's. Parent packages run first. §5: "Importing `parent.one` will implicitly execute `parent/__init__.py` and `parent/one/__init__.py`."

| Statement | Lookup order | Result | Edge basis |
|---|---|---|---|
| `import a.b.c` | `a`, then `a.b`, then `a.b.c` in the index; the longest prefix found is recorded | full name found: `import` edge to its file (`.py`, or `__init__.py` for a package), plus `package-init` edges to `a/__init__.py` and `a/b/__init__.py` where they exist (namespace portions have none). Full name not found: `unresolved-internal`, with the longest prefix named in the diagnostic, and **no edge** (SPEC §11.8) | context |
| `import a.b.c as x` | same | same; the alias is ignored | context |
| `import a, b.c` | each name separately | each as above | context |
| `from a.b import c` | `a.b` must resolve; then `a.b.c` | `a.b.c` in the index: `import` edge to it, plus `package-init` to `a/__init__.py` and `a/b/__init__.py`. If `a/b/__init__.py` also binds `c` at module scope (ADR-0023), the submodule edge is `conditional` with `attribute-or-submodule`. Otherwise `c` is an attribute: `import` edge to `a.b`'s file, plus `package-init` to `a/__init__.py` | context |
| `from a.b import c, d as e` / `from a.b import (c, d)` | each name separately | each as above; parentheses and aliases make no difference | context |
| `from a.b import *` | `a.b` | `import` edge to `a.b`'s file, plus `package-init` ancestors. `__all__` is not expanded (SPEC §9) | context |
| `from a.b import c` where `a.b` is a namespace package and `a.b.c` is not in the index | — | a namespace package has no attributes, so `unresolved-internal` unless §7 rule 3 applies | — |
| `from a import c` where `a` is a plain module (`a.py`) | `a` | `import` edge to `a.py`. A module has no submodules, so `c` is always an attribute | context |

## 6. Relative imports

The Language Reference §5.7: "A single leading dot indicates a relative import, starting with the current package. Two or more leading dots indicate a relative import to the parent(s) of the current package, one level per dot after the first."

1. **Anchor.** The anchor package `P` is the file's own package. For `a/b/c.py` that is `a.b`. For `a/b/__init__.py` it is `a.b`, the module itself (SPEC §5 F2).
2. **Climb.** For level `n`, remove `n − 1` trailing components from `P` to get the base `B`.
   - If `n − 1` reaches or exceeds the number of components, the result is `unresolved-relative` (detail `beyond-top`): a diagnostic, no edge, never a guess (SPEC §9). Removing every component is already beyond the top: `importlib.util.resolve_name("..x", "app")` raises "attempted relative import beyond top-level package" (checked on 3.11.9, C5.3).
   - If the file has no package (a top-level module directly under its root), any relative import is `unresolved-relative` (detail `no-package`): a diagnostic and no edge.
   - If the file is `not-importable` (§3), its relative imports get `unresolved-relative` (detail `not-importable`) and no edge.
3. **Rewrite.**
   - `from .x import y` becomes `from B.x import y`.
   - `from . import x` and `from .. import x` become `from B import x`.
4. **Resolve.** Apply §5 to the rewritten form, searching the root that gave the anchor first, then the rest of the file's search order: the file's package is the one in its own root. A name that another root in the search order gives to a different file stays `conditional` with `ambiguous` (§9). Ancestor `package-init` edges are added as for an absolute import. They often point at packages that are also the importer's own ancestors, and that is correct: the edge records that the importer depends on them.

## 7. Classification

Classification happens in this order, on the first component (the top-level name) after relative rewriting:

1. **Internal.** The top-level name is in the index for this file's search order, or is a ghost name.
   - If the full name resolves, the import produces an edge.
   - Otherwise it is **unresolved internal**: a diagnostic and no edge (SPEC §5 F2), except as rule 3 says.
2. **Standard library.** The name is not internal and is in `sys.stdlib_module_names` of the running interpreter (A16).
   - Checked (context7 `/python/cpython`, sys.rst): "A frozenset of strings containing the names of standard library modules. It is the same on all platforms."
   - "For packages, only the main package is listed", which is why we test only the top-level name.
   - **Namespace portions lose to the standard library** (C5.2). When the top-level name is internal only as namespace portions and is a stdlib name, the import is standard library with `namespace-open`, and no edge, even if the full name exists locally. PEP 420 creates a namespace package only when no path entry has a module or regular package by that name, and the standard library's package is one.
3. **Open namespace.** The top-level name is internal **only** as namespace portions (no regular package or module in any root), and the full name is not found. The import is classified **external** with `namespace-open`. Under PEP 420, installed distributions can add portions we cannot see (`google.protobuf` beside a local `google/` folder).
4. **External.** Everything else: third-party or unknown. No edge. If the top-level name equals a directory that holds `.py` files in either snapshot, other than its own namespace portions under the roots of the importing file's search order (a **strong** match, ADR-0026), or a module stem that is not a stdlib name (a **weak** match), record one `possibly-internal` per top-level name, with a count and at most 20 sorted candidates. Strong matches feed `roots-suspect` and the score floor (ADR-0015).

**Never by file name.** Resolution looks up dotted names relative to roots, never file stems. `import requests` cannot resolve to `src/utils/requests.py`, whose name is `utils.requests`.

**Shadowing.** When an internal top-level module or package has a name that is also in `sys.stdlib_module_names`, we resolve to the local file as Python would with the root first on `sys.path` (SPEC §5 F2), and record `shadows-stdlib`. The resolver can also record `shadows-dependency` when the name matches a distribution in `[project] dependencies` (name lowercased, `-` → `_`), but the pipeline does not read `[project] dependencies`, so it is never emitted. The code is reserved: defined in model/diagnostics.py, never emitted (C13.4).

## 8. Context and basis

An import's basis (A4, honest-impact 1) comes from the chain of AST nodes that encloses it. The chain is found with an explicit stack, never recursion (static-only 4). Each record has **one context**, the first of these that applies (ADR-0021, which replaced the earlier tag list and its `branch` tag):

| Context | Where | Basis | Reason |
|---|---|---|---|
| `type-checking` | the body of an `If` whose test is typing's flag: a bare `TYPE_CHECKING`, a name bound by `from typing|typing_extensions import TYPE_CHECKING [as X]`, or `<m>.TYPE_CHECKING` where `m` is `typing`, `typing_extensions` or an alias of either. A name the file binds in any other way (assignment, another module's import, def, `global`) does not count. Wins over everything: that code never runs | `conditional` | `type-checking` |
| `function-local` | anywhere in a `FunctionDef`, `AsyncFunctionDef` or `Lambda` body, nested or not (methods included); also annotations, which may be deferred, and generator-expression bodies, which are lazy | `conditional` | `local` |
| `guarded` | any part of `Try`/`TryStar`; the bodies of every other `If` and of all `else`/`elif` branches (including `if __name__ == "__main__"`, version checks and `if not TYPE_CHECKING`); `While`, `For`, `AsyncFor` bodies and their `else`; `With`/`AsyncWith` bodies; `Match` cases; for calls inside expressions, `IfExp` branches, `BoolOp` operands after the first, and list, set and dict comprehension bodies after the first iterable | `conditional` | `guarded` |
| `lazy` | a statement written `lazy import` or `lazy from` (PEP 810, Python 3.15) whose context would otherwise be `top-level`; in any other context the statement keeps that context. It means "written lazy: loaded on first use of the name, if at all" (ADR-0024) | `conditional` | `lazy` |
| `top-level` | module level, and class bodies, which take their enclosing context | `confirmed` | — |

Tests, iterables, `with` items, match subjects, decorators and defaults are evaluated where their statement is, so they keep the enclosing context. Edge-level reasons added by the resolver:

| Case | Basis | Reason |
|---|---|---|
| the target name is ambiguous (§9) | `conditional` | `ambiguous` |
| literal dynamic import (below) | `conditional` | `dynamic-literal` |
| `from a.b import c` where both a submodule `c` and a top-level binding of `c` in `a/b/__init__.py` exist (submodule edge only) | `conditional` | `attribute-or-submodule` |

- **Multiple reasons.** An edge keeps its record's context reason plus any edge-level reasons, sorted; the basis is `conditional`.
- **No folding.** `if True:` is still `guarded`. Constants are never evaluated (honest-impact 5: take the weaker claim).
- **`not-analysed`.** Any file that failed to parse, was oversize or hit a limit has basis `not-analysed` as an importer: we know nothing of its imports. Edges *into* it are unaffected.

**Dynamic imports (SPEC §9, A27).** The parser looks at calls and recognises the importers by name:
- `importlib.import_module(…)`, including through an alias from the file's own `import importlib as il`;
- `import_module(…)` after `from importlib import import_module`;
- `__import__(…)`, `importlib.__import__(…)` and `builtins.__import__(…)`.

A name counts only if every binding of it in the file is that import (`__import__` also when the file never binds it). A name the file also assigns or imports from elsewhere is not an importer (ADR-0021).

Two cases:
- **Literal.** The name argument is an `ast.Constant` string holding a dotted name. If it is relative, `import_module`'s `package=` argument must also be one, and it becomes the anchor; `__import__` has no anchor, so a relative name or a `level` argument counts as non-literal. The name is resolved as `import <name>` (§5/§6), and the edges get `conditional` + `dynamic-literal`.
- **Non-literal.** Anything else, such as an f-string, a variable, concatenation, `__name__` or `*args`: the file and line are recorded as `dynamic-import`, and **no edge is invented**.

`getattr(importlib, "import_module")` and other indirections are not recognised (§10).

## 9. Ambiguity

A dotted name is **ambiguous** for a file when it resolves to different files in two roots that both sit in that file's search order. It is never ambiguous across projects, since another project's roots are not searched.
- **Pick.** The first root in search order wins, as on `sys.path`.
- **Tag.** The edge is `conditional` with reason `ambiguous`.
- **Record.** An `ambiguous-module` diagnostic lists every candidate path, sorted. This changes SPEC §9's "edges to all candidates" (A26). Python would load exactly one, root order models which one, and the diagnostic keeps the others visible.

## 10. Re-exports, and what is not followed

- **Re-exports are module-level.** When `pkg/__init__.py` does `from .core import Engine` and `app.py` does `from pkg import Engine`, the edges are `app.py → pkg/__init__.py` and `pkg/__init__.py → pkg/core.py`. A change to `core.py` makes `pkg/__init__.py` a direct dependent and `app.py` a transitive one, at distance 2, with the path `app → pkg → pkg.core`.
- **Why names are not followed.** Following `Engine` to `core.py` would need a symbol table across modules: `__all__`, star chains, conditional definitions and PEP 562 module `__getattr__`. That is the "symbol-level analysis" of SPEC §13, and a partial version would make claims stronger than its evidence (HC3).
- **Submodule over attribute.** For `from a.b import c`, Python checks the attribute first. If `a/b/__init__.py` binds `c` at module scope and `a/b/c.py` also exists, Python may bind the attribute.
  - **What counts as module scope (ADR-0023).** An assignment, def, class, import, walrus, `type` alias or match-capture target, including inside module-level `if`/`try`/`with`/loop/`match` blocks, but not in function or class bodies.
  - **What does not count.** An unaliased `from . import c`: that binds the submodule itself (Language Reference §5.4.2). An alias, `from . import legacy as c`, does count. We keep the edge to `a/b/c.py`, but as `conditional` with `attribute-or-submodule`, and keep the ancestor edge to `a/b/__init__.py`. Both candidates stay dependents, and neither is claimed more strongly than the evidence allows (ADR-0005). Bindings hidden behind star imports, `__getattr__`, or a walrus inside a module-level def's decorators or defaults are not seen, so the edge then stays `confirmed`.

**Unsupported, stated in every report's Limitations (HC3).** The list is generated from `src/prscope/reporting/limitations.py`, the source the comment, the job summary and the explorer print it from (C13.4):

<!-- generated by tools/limitations.py from src/prscope/reporting/limitations.py -->

- `sys.path` or `sys.modules` changes;
- `.pth` files, import hooks, editable installs, `PYTHONPATH`;
- `pkgutil` and `pkg_resources` namespace declarations;
- computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`;
- plugin entry points;
- lazy imports switched on outside the source;
- framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names);
- stub files (`.pyi`) and compiled extensions.

<!-- end of generated list -->

Notes on the list:
- `sys.modules` tricks include conditional ones; `importlib` and `__import__` also include `getattr(importlib, …)` and `exec`/`eval` of import strings.
- Packages using `pkgutil.extend_path` or `pkg_resources.declare_namespace` have an `__init__.py`, so they are treated as regular packages.
- Lazy imports switched on outside the source syntax are `__lazy_modules__`, `-X lazy_imports`, `PYTHON_LAZY_IMPORTS`, and `sys.set_lazy_imports()` with its filter. Those edges stay `confirmed` (ADR-0024).
- Framework string references include Django settings and `INSTALLED_APPS` and Celery task names.
- Only `.py` files are indexed, so stub-only packages (`.pyi`) and compiled extension modules are not seen.

Not a limit on imports, but often taken for one: a file that stopped importing a module in this PR is a changed file, never "affected". The merge-base parse of changed files reports it as the info finding `import-dropped-in-change` (ADR-0007).

## 11. Diagnostics introduced here

`bad-root`, `other-project`, `shadowed-module`, `unresolved-internal`, `unresolved-relative`, `namespace-open`, `shadows-stdlib`, `ambiguous-module`, `dynamic-import`, `roots-suspect`, `possibly-internal`. Reserved, defined in model/diagnostics.py and never emitted (C13.4): `not-importable`, `excluded-target`, `shadows-dependency`. None carries source text (static-only 9). Import diagnostics carry the importer's path and line; `shadowed-module` carries the shadowed file; `bad-root` (detail: the configuration key) and `roots-suspect` carry neither path nor line; `possibly-internal` carries its first candidate as path and no line. DATA_MODEL.md (C1.3) fixes their schema.

**Where the details travel (C5).** A diagnostic's `detail` is a fixed word or a number (DATA_MODEL §3), so the facts this file says a diagnostic "names" or "lists" ride beside it:
- the longest prefix and the missing names of `unresolved-internal`: `Resolution.prefix`, `Resolution.missing` and the graph's `UnresolvedImport`;
- every candidate of `ambiguous-module`: `Resolution.candidates`;
- the strength, match count and at most 20 candidates of `possibly-internal`: `PossiblyInternal`. The diagnostic's path is the first candidate, and its detail is `strong` or `weak`.

`prscope graph --explain` prints them. report.json does not carry them: its diagnostics hold only code, severity, path, line and detail, and `stats.unresolved_imports` gives the count of unresolved imports (C8.1, ADR-0011).

## 12. Worked examples

Each example is a case, verbatim, in `EXAMPLES` of `tests/integration/test_gate_g3.py`, keyed `eNN_<slug>` (for example `e01_attribute`; variants are separate keys such as `e08a_parent_name_submodule` and `e20_ghost_deletion`), and the git-object builder (A33) builds it. The `ir-NN-<slug>` labels below are the examples' names in this file. Unless stated otherwise, the roots are the default `["src", "."]`, there are no projects, every file is unconditional top-level code, and edges are written `importer → target · kind · basis [reason]`. Edges not listed do not exist.

### E1 Attribute from-import (SPEC §2) · `ir-01-attribute`
```text
src/auth.py
src/users.py           from auth import verify_token
```
- `src/users.py → src/auth.py` · import · confirmed

### E2 Dotted import with parent packages (SPEC §11.6, A5) · `ir-02-dotted`
```text
src/a/__init__.py
src/a/b/__init__.py
src/a/b/c.py
src/main.py            import a.b.c as abc
```
- `src/main.py → src/a/b/c.py` · import · confirmed
- `src/main.py → src/a/__init__.py` · package-init · confirmed
- `src/main.py → src/a/b/__init__.py` · package-init · confirmed

### E3 Submodule and attribute in one parenthesised from-import · `ir-03-from-mixed`
```text
src/app/__init__.py
src/app/services/__init__.py     DEFAULT_TIMEOUT = 5
src/app/services/payment.py
src/app/cli.py         from app.services import (payment as pay, DEFAULT_TIMEOUT)
```
- `src/app/cli.py → src/app/services/payment.py` · import · confirmed (`payment` is a submodule)
- `src/app/cli.py → src/app/services/__init__.py` · import · confirmed (`DEFAULT_TIMEOUT` is an attribute). The ancestor edge to the same file stays separate: `→ src/app/services/__init__.py` · package-init · confirmed (ADR-0005)
- `src/app/cli.py → src/app/__init__.py` · package-init · confirmed

### E4 Star import is not expanded · `ir-04-star`
```text
src/app/__init__.py
src/app/models/__init__.py       __all__ = ["User"]
src/app/models/user.py
src/app/views.py       from app.models import *
```
- `src/app/views.py → src/app/models/__init__.py` · import · confirmed
- `src/app/views.py → src/app/__init__.py` · package-init · confirmed
- No edge to `user.py`. `__all__` is not read.

### E5 Relative, level 1 (SPEC §5 F2) · `ir-05-relative-1`
```text
src/app/__init__.py
src/app/api/__init__.py
src/app/api/database.py
src/app/api/users.py   from .database import get_connection
```
The anchor is `app.api`, so the import is rewritten to `from app.api.database import get_connection`.
- `src/app/api/users.py → src/app/api/database.py` · import · confirmed
- `→ src/app/__init__.py` and `→ src/app/api/__init__.py` · package-init · confirmed

### E6 Relative, level 2 (SPEC §5 F2) · `ir-06-relative-2`
```text
src/app/__init__.py
src/app/api/__init__.py
src/app/api/users.py   from ..services.payment import process_payment
src/app/services/__init__.py
src/app/services/payment/__init__.py
```
The anchor is `app.api`, level 2 removes one component to give `app`, and the import is rewritten to `from app.services.payment import process_payment`. `payment` is a package, so the target is its `__init__.py`.
- `src/app/api/users.py → src/app/services/payment/__init__.py` · import · confirmed
- `→ src/app/__init__.py` and `→ src/app/services/__init__.py` · package-init · confirmed

### E7 Relative import inside `__init__.py` (SPEC §11.13) · `ir-07-init-relative`
```text
src/app/__init__.py
src/app/api/__init__.py          from . import users
src/app/api/users.py
```
The anchor is `app.api` itself.
- `src/app/api/__init__.py → src/app/api/users.py` · import · confirmed
- `→ src/app/__init__.py` · package-init · confirmed. The self-edge to `src/app/api/__init__.py` is dropped.

### E8 `from .. import name`: submodule, then attribute · `ir-08-parent-name`
```text
src/app/__init__.py              config = load()       (variant b only)
src/app/config.py                                      (variant a only)
src/app/api/__init__.py
src/app/api/users.py   from .. import config
```
- **Variant a:** `src/app/api/users.py → src/app/config.py` · import · confirmed, plus `→ src/app/__init__.py` · package-init · confirmed.
- **Variant b:** `src/app/api/users.py → src/app/__init__.py` · import · confirmed.
- **Variant c** (both `config.py` and `config = load()` in `__init__.py`): `→ src/app/config.py` · import · conditional [attribute-or-submodule], plus `→ src/app/__init__.py` · package-init · confirmed.

### E9 Relative imports with nowhere to go (SPEC §11.5) · `ir-09-relative-invalid`
```text
src/app/__init__.py
src/app/x.py           from ... import y
src/tool.py            from . import helpers
src/helpers.py
```
- `src/app/x.py`: the anchor is `app`, and level 3 would remove 2 of its 1 components. This is `unresolved-relative` (detail `beyond-top`, line 1), with no edge.
- `src/tool.py`: its own name comes from the longest root (`src`) and is `tool`, which has no package. This is `unresolved-relative` (detail `no-package`), with no edge, even though `src.tool` under `.` would have one.

### E10 Namespace packages (SPEC §11.14, A28) · `ir-10-namespace`
```text
src/ns/mod.py                    (no src/ns/__init__.py)
src/main.py            import ns.mod
                       from ns import plugin
```
- `src/main.py → src/ns/mod.py` · import · confirmed. There is no package-init edge, because a namespace package has no file.
- `from ns import plugin`: `ns.plugin` is not in the index and `ns` exists only as a namespace. It is classified external, with `namespace-open`.

### E11 Standard library, external, and no file-name matching (SPEC §11.7) · `ir-11-classify`
```text
src/utils/__init__.py
src/utils/requests.py
src/app.py             import os
                       import requests
                       import numpy as np
                       from utils import requests as http
```
- `os` is standard library. `requests` and `numpy` are external. None of them gets an edge: `requests` never matches `utils/requests.py`. Because `requests` equals that module's stem, it gets a weak `possibly-internal` (information only, §7 rule 4).
- `src/app.py → src/utils/requests.py` · import · confirmed
- `src/app.py → src/utils/__init__.py` · package-init · confirmed

### E12 A local module shadows the standard library · `ir-12-shadow`
```text
src/logging.py
src/app.py             import logging
```
- `src/app.py → src/logging.py` · import · confirmed, plus the diagnostic `shadows-stdlib` (`logging`).

### E13 Unresolved internal imports (SPEC §11.8) · `ir-13-unresolved`
```text
src/app/__init__.py
src/app/b.py
src/app/main.py        from app.missing import x
                       import app.b.c
```
- `from app.missing import x`: `unresolved-internal` (longest prefix `app`), with no edge at all.
- `import app.b.c`: `unresolved-internal` (longest prefix `app.b`, a module, so it can have no submodule), with no edge.

### E14 Ambiguity across roots, and projects (A26, A29) · `ir-14-ambiguous`
```text
services/api/src/utils.py
services/worker/src/utils.py
services/worker/src/job.py       import utils
```
- **Without projects** (`source_roots = ["services/api/src", "services/worker/src"]`): the search order is api, worker, `.`. The result is `services/worker/src/job.py → services/api/src/utils.py` · import · conditional [ambiguous], plus `ambiguous-module` listing both candidates.
- **With projects** `api` and `worker`, each owning its own root: `job.py` searches the worker root first, so `→ services/worker/src/utils.py` · import · confirmed. There is no ambiguity.

### E15 Context bases in one file · `ir-15-context`
```text
src/fmt.py  src/models.py  src/fastjson.py  src/columns.py  src/charts.py  src/cli.py
src/report.py:
    from typing import TYPE_CHECKING
    import fmt
    if TYPE_CHECKING:
        from models import Order
    try:
        import fastjson
    except ImportError:
        fastjson = None
    class Exporter:
        import columns
    def render():
        import charts
    if __name__ == "__main__":
        import cli
```
| target | basis [reason] |
|---|---|
| `src/fmt.py` | confirmed |
| `src/models.py` | conditional [type-checking] |
| `src/fastjson.py` | conditional [guarded] |
| `src/columns.py` | confirmed (class bodies run at import) |
| `src/charts.py` | conditional [local] |
| `src/cli.py` | conditional [guarded] |

`typing` is standard library, with no edge.

### E16 Statements to the same target merge · `ir-16-merge`
```text
src/b.py
src/a.py               import b                (line 1)
                       def f():
                           import b            (line 3)
```
- `src/a.py → src/b.py` · import · confirmed, lines [1, 3]. One unconditional statement is enough evidence.

### E17 Dynamic imports (SPEC §9, A27) · `ir-17-dynamic`
```text
src/plugins/__init__.py
src/plugins/csv_export.py
src/loader.py:
    import importlib
    from importlib import import_module
    a = importlib.import_module("plugins.csv_export")
    b = import_module(".csv_export", package="plugins")
    name = "csv_export"
    c = importlib.import_module(f"plugins.{name}")
    d = __import__(name)
```
- `src/loader.py → src/plugins/csv_export.py` · import · conditional [dynamic-literal], lines [3, 4]
- `src/loader.py → src/plugins/__init__.py` · package-init · conditional [dynamic-literal]
- Lines 6 and 7: `dynamic-import`, with no edge. `importlib` is standard library.

### E18 Re-export through a package (§10) · `ir-18-reexport`
```text
src/pkg/__init__.py    from .core import Engine
src/pkg/core.py
src/app.py             from pkg import Engine
```
- `src/pkg/__init__.py → src/pkg/core.py` · import · confirmed
- `src/app.py → src/pkg/__init__.py` · import · confirmed
- If `core.py` changes, the direct dependent is `src/pkg/__init__.py` and the transitive one is `src/app.py`, with the path `app → pkg → pkg.core`.

### E19 A package beats a module of the same name (PEP 420 order) · `ir-19-precedence`
```text
src/a.py
src/a/__init__.py
src/main.py            import a
```
- `src/main.py → src/a/__init__.py` · import · confirmed, plus `shadowed-module` on `src/a.py`.

### E20 Deleted and renamed modules through ghosts (SPEC §11.9–10, A6) · `ir-20-ghost`
```text
base: src/auth.py
      src/users.py     from auth import verify_token
      src/admin.py     import auth
head: auth.py renamed to src/authentication.py;
      src/users.py now imports from authentication; admin.py unchanged
```
- `src/users.py → src/authentication.py` · import · confirmed
- `src/admin.py → src/auth.py (ghost)` · import · confirmed, with the finding "import of `auth` no longer resolves" (it resolved at the merge-base)
- **Deletion variant** (auth.py deleted, users.py unchanged): `src/users.py → src/auth.py (ghost)` · import · confirmed, with the same finding.

### E21 Kinds merge separately (ADR-0005) · `ir-21-merge-kinds`
```text
src/a/__init__.py
src/a/b/__init__.py
src/a/b/c.py
src/user.py:
    from typing import TYPE_CHECKING
    import a.b.c                     (line 2)
    if TYPE_CHECKING:
        from a import Thing          (line 4)
```
- `src/user.py → src/a/__init__.py` · package-init · confirmed, line [2]
- `src/user.py → src/a/__init__.py` · import · conditional [type-checking], line [4]. This is a separate edge, never merged into "import · confirmed".
- `src/user.py → src/a/b/c.py` · import · confirmed, and `→ src/a/b/__init__.py` · package-init · confirmed.

### E22 Attribute or submodule (ADR-0005) · `ir-22-attr-or-submodule`
This is E8 variant c, kept as its own fixture.

### E23 Wrong roots look external (ADR-0015) · `ir-23-unconfigured-backend`
```text
backend/core/__init__.py
backend/core/models.py
backend/billing/__init__.py
backend/billing/views.py         from core.models import Tenant
                                 from . import forms
backend/billing/forms.py
```
No roots are configured, so the roots are `["."]`.
- `from core.models import Tenant`: `core` is not in the index (it only knows `backend.core`) and is not standard library, so it is classified external, with `possibly-internal` naming `backend/core/` (a package-directory match).
- `from . import forms` resolves normally: `backend/billing/views.py → backend/billing/forms.py` · import · confirmed, plus `→ backend/billing/__init__.py` · package-init · confirmed (§6 step 4).
- If `backend/core/models.py` changes, it lies under the strongly matched `backend/core/`, so the score is a lower bound with the `analysis-truncated` floor (ADR-0016).
- **Variant b:** the PR also deletes `backend/core/__init__.py`. The match still holds, because it is computed on both snapshots.
- **Variant c:** `myapp/logging.py` exists and code does `import logging`. There is no `possibly-internal`, because `logging` is a stdlib name and `shadows-stdlib` applies instead.
