# Import resolution

Status: design, C1.2. The resolver (C5) is written against this file rule by rule, and the worked examples in §12 become fixtures verbatim. Citations: `SPEC §n` is docs/SPEC.md, `A<n>` is in [SPEC_AMENDMENTS.md](../SPEC_AMENDMENTS.md), and `HC<n>` is a hard constraint in CLAUDE.md. Quotes from the Python Language Reference (3.15 docs, §5 "The import system" and §7.11 "The import statement") and from PEP 420 were fetched on 2026-12-03.

## 1. Scope

We model what a static reader can know from two git trees and the configuration (HC1). Resolution is a pure function of the module index, the importing file and the import statement. We do **not** model runtime `sys.path` (including edits to it), `.pth` files, import hooks, meta-path finders, zip imports, installed distributions or editable installs, and `PYTHONPATH` set by a test runner (SPEC §9 "Known limits"). The source roots stand in for `sys.path`, and the README says they must be configured to match how the code is really imported.

## 2. Source roots and projects

- **Configured roots win.** `[tool.prscope] source_roots` from the configuration snapshot (A7) is an ordered list. Earlier means higher priority, as on `sys.path`.
- **Default.** When `source_roots` is absent, the roots are `["src"]` if the tree has at least one `.py` file under `src/`, otherwise none. This matches SPEC §6.
- **Repository root last.** `.` is always appended as the lowest-priority root (SPEC §9).
- **Validation.** A root must be a relative POSIX path with no `..` and no leading `/`, and must exist as a tree at the head. An invalid root gets a `bad-root` diagnostic and is ignored. Roots are deduplicated, keeping the first occurrence.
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
- **Valid names only.** A path component that is not a Python identifier (`str.isidentifier()` is false, or `keyword.iskeyword()` is true), or a file stem containing a dot, gets no name under that root. Such files are still graph nodes, but nothing can import them. Their relative imports get `not-importable`.
- **Namespace portions.** A directory below `R` that has no `__init__.py` but contains `.py` files at any depth is a **namespace portion** (PEP 420). It has a name but no file, so it can never be an edge target.
- **Package before module.** Within one directory, a package beats a module of the same name. PEP 420 says the scan first checks for "`<directory>/foo/__init__.py`" and only "if not" a "`<directory>/foo.{py,…}`" module. The losing `foo.py` gets `shadowed-module`.
- **Across roots, the first root that has the top-level name wins.** It must have it as a regular package or a module; namespace portions are combined only when no root does. PEP 420: "If the scan completes without returning a module or package, and at least one directory was recorded, then a namespace package is created." Submodules of a regular package come only from that package's directory. Submodules of a namespace package come from all of its portions, in root order.
- **Not in the index.** Excluded files (SPEC §5 F2 exclusions and `exclude` globs) are left out, and an import that would reach one is recorded as `excluded-target` with no edge. Symlinks and submodules were dropped at the snapshot stage; an import that would reach one gives `unresolved-internal` with the note "target is a symlink or submodule, not followed".
- **Still in the index.** Oversize and unparseable files stay in. They are valid targets, and their own imports are unknown (basis `not_analysed`, §8).
- **Ghost names (A6, SPEC §9).** For every Python file deleted or renamed by the PR, the base snapshot's names are kept as ghost entries. They are used only when the head index has no entry for that name.

## 4. One import statement, step by step

1. **Context.** Determine the statement's context basis (§8).
2. **Base name.** For an absolute import, the dotted name in the statement. For a relative import, work out the anchor package first (§6).
3. **Resolve** against the importing file's search order (§2), using §5.
4. **Classify** (§7). Only internal results produce edges.
5. **Emit edges** `importer → target` with a `kind` and a basis:
   - `kind` is `import` for the statement's target, or `package_init` for an ancestor `__init__.py` (A5).
   - Self-edges are dropped.
6. **Merge.** Several statements yielding the same `(importer, target)` merge into one edge:
   - **kind:** `import` if any of them is `import`;
   - **basis:** the strongest of their bases, because one unconditional statement is sufficient evidence (this combines evidence and upgrades nothing);
   - **lines:** every source line, sorted.

## 5. Absolute imports

The Language Reference §7.11 gives Python's rule for `from M import n`: "check if the imported module has an attribute by that name", and "if not, attempt to import a submodule with that name". A static reader cannot see attributes, so where both readings are possible we use the submodule when it exists in the index. That is the reading that names a file, and §10 explains why it is not narrower than Python's. Parent packages run first. §5: "Importing `parent.one` will implicitly execute `parent/__init__.py` and `parent/one/__init__.py`."

| Statement | Lookup order | Result | Edge basis |
|---|---|---|---|
| `import a.b.c` | `a`, then `a.b`, then `a.b.c` in the index; the longest prefix found is recorded | full name found: `import` edge to its file (`.py`, or `__init__.py` for a package), plus `package_init` edges to `a/__init__.py` and `a/b/__init__.py` where they exist (namespace portions have none). Full name not found: `unresolved-internal`, with the longest prefix named in the diagnostic, and **no edge** (SPEC §11.8) | context |
| `import a.b.c as x` | same | same; the alias is ignored | context |
| `import a, b.c` | each name separately | each as above | context |
| `from a.b import c` | `a.b` must resolve; then `a.b.c` | `a.b.c` in the index: `import` edge to it, plus `package_init` to `a/__init__.py` and `a/b/__init__.py`. Otherwise `c` is an attribute: `import` edge to `a.b`'s file, plus `package_init` to `a/__init__.py` | context |
| `from a.b import c, d as e` / `from a.b import (c, d)` | each name separately | each as above; parentheses and aliases make no difference | context |
| `from a.b import *` | `a.b` | `import` edge to `a.b`'s file, plus `package_init` ancestors. `__all__` is not expanded (SPEC §9) | context |
| `from a.b import c` where `a.b` is a namespace package and `a.b.c` is not in the index | — | a namespace package has no attributes, so `unresolved-internal` unless §7 rule 3 applies | — |
| `from a import c` where `a` is a plain module (`a.py`) | `a` | `import` edge to `a.py`. A module has no submodules, so `c` is always an attribute | context |

## 6. Relative imports

The Language Reference §5.7: "A single leading dot indicates a relative import, starting with the current package. Two or more leading dots indicate a relative import to the parent(s) of the current package, one level per dot after the first."

1. **Anchor.** The anchor package `P` is the file's own package. For `a/b/c.py` that is `a.b`. For `a/b/__init__.py` it is `a.b`, the module itself (SPEC §5 F2).
2. **Climb.** For level `n`, remove `n − 1` trailing components from `P` to get the base `B`.
   - If `n − 1` exceeds the number of components, the result is `relative-beyond-top`: a diagnostic, no edge, never a guess (SPEC §9).
   - If the file has no package (a top-level module directly under its root), any relative import is `relative-no-package`: a diagnostic and no edge.
   - If the file is `not-importable` (§3), its relative imports get that diagnostic and no edge.
3. **Rewrite.**
   - `from .x import y` becomes `from B.x import y`.
   - `from . import x` and `from .. import x` become `from B import x`.
4. **Resolve.** Apply §5 to the rewritten form. Ancestor `package_init` edges are added as for an absolute import. They often point at packages that are also the importer's own ancestors, and that is correct: the edge records that the importer depends on them.

## 7. Classification

Classification happens in this order, on the first component (the top-level name) after relative rewriting:

1. **Internal.** The top-level name is in the index for this file's search order, or is a ghost name.
   - If the full name resolves, the import produces an edge.
   - Otherwise it is **unresolved internal**: a diagnostic and no edge (SPEC §5 F2), except as rule 3 says.
2. **Standard library.** The name is not internal and is in `sys.stdlib_module_names` of the running interpreter (A16).
   - Checked (context7 `/python/cpython`, sys.rst): "A frozenset of strings containing the names of standard library modules. It is the same on all platforms."
   - "For packages, only the main package is listed", which is why we test only the top-level name.
3. **Open namespace.** The top-level name is internal **only** as namespace portions (no regular package or module in any root), and the full name is not found. The import is classified **external** with `namespace-open`. Under PEP 420, installed distributions can add portions we cannot see (`google.protobuf` beside a local `google/` folder).
4. **External.** Everything else: third-party or unknown. No edge.

**Never by file name.** Resolution looks up dotted names relative to roots, never file stems. `import requests` cannot resolve to `src/utils/requests.py`, whose name is `utils.requests`.

**Shadowing.** When an internal top-level module or package has a name that is also in `sys.stdlib_module_names`, we resolve to the local file as Python would with the root first on `sys.path` (SPEC §5 F2), and record `shadows-stdlib`. When it matches a distribution named in the configuration snapshot's `[project] dependencies`, we record `shadows-dependency`. The match is approximate (name lowercased, `-` → `_`) and only produces a diagnostic.

## 8. Context and basis

An import's basis (A4, honest-impact 1) comes from the chain of AST nodes that encloses it. The chain is found with an explicit stack, never recursion (static-only 4).

| Enclosing node anywhere in the chain | Basis | Reason tag |
|---|---|---|
| only `Module`, `ClassDef` or `With`/`AsyncWith` | `confirmed` | — |
| `If` whose test is `TYPE_CHECKING` or `<name>.TYPE_CHECKING` (body only) | `conditional` | `type_checking` |
| `Try`/`TryStar` (any part) | `conditional` | `guarded` |
| any other `If` (including its `else`, `if __name__ == "__main__"` and version checks), `Match` cases, `For`, `While`, `AsyncFor` | `conditional` | `branch` |
| `FunctionDef`, `AsyncFunctionDef`, `Lambda` (methods included) | `conditional` | `local` |
| the target name is ambiguous (§9) | `conditional` | `ambiguous` |
| literal dynamic import (below) | `conditional` | `dynamic_literal` |

- **Multiple reasons.** When several apply, all tags are kept, sorted, and the basis is `conditional`.
- **No folding.** `if True:` is still `branch`. Constants are never evaluated (honest-impact 5: take the weaker claim).
- **`not_analysed`.** Any file that failed to parse, was oversize or hit a limit has basis `not_analysed` as an importer: we know nothing of its imports. Edges *into* it are unaffected.

**Dynamic imports (SPEC §9, A27).** The parser looks at calls and recognises the importers by name:
- `importlib.import_module(…)`, including through an alias from the file's own `import importlib as il`;
- `import_module(…)` after `from importlib import import_module`;
- `__import__(…)` and `importlib.__import__(…)`.

Two cases:
- **Literal.** The first argument is an `ast.Constant` string. If it is relative, the `package=` argument must also be an `ast.Constant`. The name is resolved as `import <name>` (§5/§6), and the edges get `conditional` + `dynamic_literal`.
- **Non-literal.** Anything else, such as an f-string, a variable, concatenation or `__name__`: the file and line are recorded as `dynamic-import`, and **no edge is invented**.

`getattr(importlib, "import_module")` and other indirections are not recognised (§10).

## 9. Ambiguity

A dotted name is **ambiguous** for a file when it resolves to different files in two roots that both sit in that file's search order. It is never ambiguous across projects, since another project's roots are not searched.
- **Pick.** The first root in search order wins, as on `sys.path`.
- **Tag.** The edge is `conditional` with reason `ambiguous`.
- **Record.** An `ambiguous-module` diagnostic lists every candidate path, sorted. This changes SPEC §9's "edges to all candidates" (A26). Python would load exactly one, root order models which one, and the diagnostic keeps the others visible.

## 10. Re-exports, and what is not followed

- **Re-exports are module-level.** When `pkg/__init__.py` does `from .core import Engine` and `app.py` does `from pkg import Engine`, the edges are `app.py → pkg/__init__.py` and `pkg/__init__.py → pkg/core.py`. A change to `core.py` makes `pkg/__init__.py` a direct dependent and `app.py` a transitive one, at distance 2, with the path `app → pkg → pkg.core`.
- **Why names are not followed.** Following `Engine` to `core.py` would need a symbol table across modules: `__all__`, star chains, conditional definitions and PEP 562 module `__getattr__`. That is the "symbol-level analysis" of SPEC §13, and a partial version would make claims stronger than its evidence (HC3).
- **Submodule over attribute.** For `from a.b import c`, Python checks the attribute first. If `a/b/__init__.py` defines `c` and `a/b/c.py` also exists, Python may bind the attribute. We emit an edge to `a/b/c.py` *and* (as an ancestor) to `a/b/__init__.py`, so both candidates stay dependents and no dependent is lost.

**Unsupported, stated in every report's Limitations (HC3):**
- `sys.path` or `sys.modules` manipulation, and conditional `sys.modules` tricks;
- `.pth` files, import hooks, editable installs, `PYTHONPATH`;
- `pkgutil.extend_path` and `pkg_resources.declare_namespace` namespace declarations. These packages have an `__init__.py`, so they are treated as regular packages;
- `importlib` or `__import__` with computed names, `getattr(importlib, …)`, `exec`/`eval` of import strings;
- plugin entry points;
- framework string references (`"app.models.User"` in settings, `INSTALLED_APPS`, Celery task names);
- stub-only packages (`.pyi`) and compiled extension modules: only `.py` files are indexed;
- files that stopped importing a module in this PR. They are reported only through the base graph for deleted or renamed targets (A6).

## 11. Diagnostics introduced here

`bad-root`, `other-project`, `not-importable`, `shadowed-module`, `excluded-target`, `unresolved-internal`, `relative-beyond-top`, `relative-no-package`, `namespace-open`, `shadows-stdlib`, `shadows-dependency`, `ambiguous-module`, `dynamic-import`. Each carries the path and line, never source text (static-only 9). DATA_MODEL.md (C1.3) fixes their schema.
