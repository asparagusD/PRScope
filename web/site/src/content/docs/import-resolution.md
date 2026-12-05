---
title: How imports are resolved
order: 50
summary: How PRScope turns an import statement into an edge from one file to another, how sure each edge is, and the import forms it does not follow.
section: Understanding a report
---

An edge in the report means "this file imports that file". PRScope finds edges by reading import statements and looking their names up in an index of the repository's own Python files. It never runs the code, so it knows only what the files say.

## Source roots stand in for sys.path

Python finds a module by searching the directories on `sys.path`. PRScope searches the **source roots** instead:

- the roots you configure in `source_roots`, in order; or, when you configure none,
- `src`, when it holds `.py` files and has no `src/__init__.py`;
- and the repository root, always last.

A file's module name comes from the longest root that contains it: under the root `src`, the file `src/app/api/users.py` is the module `app.api.users`. A monorepo can group roots into **projects**. A file's imports search its own project's roots, then the shared roots, then the repository root, and never another project's.

When the roots look wrong (many modules and no internal imports, or `src` directories that are not roots), the report says `roots-suspect` in its limitations. It never guesses different roots.

## One import, step by step

1. **Where it sits** decides how sure the edge is (below).
2. **The name.** An absolute import uses its dotted name. A relative import is first anchored to the importing file's package.
3. **The lookup.** The name is searched in the file's roots, in order. Within one directory a package wins over a module of the same name, as in Python.
4. **What it is.** A name found in the repository is internal and gives an edge. A name of the standard library, or one found nowhere, gives no edge. Names are looked up by dotted name, never by file name: `import requests` never reaches `src/utils/requests.py`, whose name is `utils.requests`.
5. **The edge** points from the importing file to the file the name reaches. `import a.b.c` also gives edges to the `__init__.py` files of `a` and `a.b`, which Python runs too.

## How sure an edge is

Where an import statement sits decides its basis:

| Where the import is                                  | Basis                                |
| ---------------------------------------------------- | ------------------------------------ |
| at module level, or in a class body                  | confirmed                            |
| inside a function                                    | conditional                          |
| inside `if`, `try`, `with`, a loop or a `match` case | conditional                          |
| inside `if TYPE_CHECKING:`                           | conditional, listed but never scored |
| written `lazy import` (Python 3.15)                  | conditional                          |
| a name that two roots both have                      | conditional                          |
| `importlib.import_module` with a literal name        | conditional                          |

A constant condition is not evaluated: `if True:` is still conditional. When two statements give the same edge, it keeps the stronger basis. A file that could not be parsed is **not analysed**: nothing is known about what it imports, so it is drawn hatched and named in the limitations.

[Reading the report](../reading-the-report/) shows how each basis is drawn.

## Re-exports go through the package

When `pkg/__init__.py` does `from .core import Engine` and `app.py` does `from pkg import Engine`, the edges are `app.py` to `pkg/__init__.py`, and `pkg/__init__.py` to `pkg/core.py`. A change to `core.py` reaches `app.py` at two hops, through the package. PRScope does not follow the name `Engine` itself: that would need a symbol table across modules, and a partial one would claim more than it knows.

## What it does not follow

Every report prints a limitation for these:

- changes to `sys.path` or `sys.modules`;
- `.pth` files, import hooks, editable installs and `PYTHONPATH`;
- namespace declarations with `pkgutil.extend_path` or `pkg_resources.declare_namespace`; such packages have an `__init__.py` and are treated as regular packages;
- `importlib` or `__import__` with a computed name, `getattr` on `importlib`, and imports inside `exec` or `eval` strings;
- plugin entry points;
- imports made lazy outside the source code (`__lazy_modules__`, `-X lazy_imports`, `PYTHON_LAZY_IMPORTS`, `sys.set_lazy_imports()`); those edges stay confirmed;
- framework references held in strings, such as `"app.models.User"` in settings, `INSTALLED_APPS` or task names;
- stub-only packages (`.pyi`) and compiled extension modules: only `.py` files are read.

A dynamic import with a computed name is recorded as `dynamic-import` with its file and line, and no edge is invented for it.
