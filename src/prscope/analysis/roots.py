"""Source roots, projects and the module index (IMPORT_RESOLUTION §2-§3, ADR-0004, A29, A32).

Pure: it reads one snapshot's file paths and the roots configuration, never file contents.

- **Roots.** Configured ``source_roots`` win, in order; without them, ``src`` is a root when
  it holds ``.py`` files and has no ``src/__init__.py`` (A32). The repository root ``.`` is
  always last. An invalid root gets ``bad-root`` with its configuration key as detail. A root
  absent from this snapshot is set aside in ``missing_roots``: a root is valid when it exists
  in either snapshot, so only the caller, holding both, can call it bad.
- **Projects** (A29). A file belongs to the project whose root contains it, the longest root
  winning. Its imports search that project's roots, then the shared roots, then ``.``.
- **Index.** One ``ModuleIndex`` per root: ``a/b/c.py`` is ``a.b.c`` and ``a/b/__init__.py``
  is ``a.b``. A package beats a module of the same name (``shadowed-module``), and a module
  beats a namespace directory (PEP 420 scan order). A directory without ``__init__.py`` that
  holds ``.py`` files at any depth is a namespace portion: a name with no file, never a
  target. A path segment that is not an identifier, or is a keyword, or a stem with a dot,
  leaves the file a graph node with no name under that root.
- **Ambiguity** (§9). A name that two roots of one search order give to different files.
"""

from __future__ import annotations

import keyword
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_INDEX, DEFAULT_INGEST, IndexPolicy, IngestPolicy

REPO_ROOT = "."
DEFAULT_SRC = "src"
PY_SUFFIX = ".py"
INIT = "__init__.py"


@dataclass(frozen=True, slots=True)
class Project:
    name: str
    roots: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RootsConfig:
    """``[tool.prscope]`` roots as configured; read from the merge-base in C7.5 (ADR-0010)."""

    source_roots: tuple[str, ...] | None = None  # None: the A32 default
    projects: tuple[Project, ...] = ()

    def __post_init__(self) -> None:
        names = [project.name for project in self.projects]
        if any(not name for name in names) or len(set(names)) != len(names):
            raise ValueError("project names are non-empty and unique")


DEFAULT_ROOTS = RootsConfig()


@dataclass(frozen=True, slots=True)
class ModuleIndex:
    root: str
    modules: tuple[tuple[str, RepoPath], ...]  # by name; a regular package names its __init__
    namespaces: tuple[str, ...]  # sorted; namespace portions have a name and no file
    shadowed: tuple[RepoPath, ...]  # modules hidden by a package of the same name
    unimportable: tuple[RepoPath, ...]  # nodes with no dotted name under this root
    # Merge-base names of Python files the PR deleted, renamed or turned into something
    # else (A6, ADR-0007), by name; consulted only when the head has no entry (§3).
    ghosts: tuple[tuple[str, RepoPath], ...] = ()
    _by_name: dict[str, RepoPath] = field(init=False, repr=False, compare=False)
    _portions: frozenset[str] = field(init=False, repr=False, compare=False)
    _ghosts: dict[str, RepoPath] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_name", dict(self.modules))
        object.__setattr__(self, "_portions", frozenset(self.namespaces))
        object.__setattr__(self, "_ghosts", dict(self.ghosts))

    def get(self, name: str) -> RepoPath | None:
        return self._by_name.get(name)

    def ghost(self, name: str) -> RepoPath | None:
        return self._ghosts.get(name)

    def is_namespace(self, name: str) -> bool:
        return name in self._portions


@dataclass(frozen=True, slots=True)
class Ambiguity:
    project: str | None  # the project whose search order has both; None for the shared one
    name: str
    candidates: tuple[RepoPath, ...]  # sorted


@dataclass(frozen=True, slots=True)
class Layout:
    shared_roots: tuple[str, ...]  # priority order, "." last
    projects: tuple[Project, ...]  # configuration order, present roots only
    indexes: tuple[ModuleIndex, ...]  # by root
    ambiguous: tuple[Ambiguity, ...]  # by (project or "", name)
    excluded: tuple[RepoPath, ...]  # .py files left out by the exclusions, sorted
    missing_roots: tuple[str, ...]  # configured roots with no file in this snapshot
    diagnostics: tuple[Diagnostic, ...]  # sorted

    def index(self, root: str) -> ModuleIndex:
        return next(index for index in self.indexes if index.root == root)

    @property
    def ghost_paths(self) -> frozenset[RepoPath]:
        return frozenset(path for index in self.indexes for _, path in index.ghosts)

    def ambiguity(self, project: str | None, name: str) -> Ambiguity | None:
        """The ambiguity of ``name`` in that project's search order (None: the shared one)."""
        return next((a for a in self.ambiguous if (a.project, a.name) == (project, name)), None)

    def project_of(self, path: RepoPath) -> str | None:
        best: tuple[int, str] | None = None
        for project in self.projects:
            for root in project.roots:
                if contains(root, path.value) and (best is None or len(root) > best[0]):
                    best = (len(root), project.name)
        return None if best is None else best[1]

    def search_order(self, path: RepoPath) -> tuple[str, ...]:
        name = self.project_of(path)
        own = next((p.roots for p in self.projects if p.name == name), ())
        return _unique((*own, *self.shared_roots))

    def own_name(self, path: RepoPath) -> tuple[str, str | None]:
        """The longest root containing the file, and its dotted name there (SPEC §9)."""
        roots = [index.root for index in self.indexes if contains(index.root, path.value)]
        root = max(roots, key=lambda r: 0 if r == REPO_ROOT else len(r))
        named = module_name(_relative(root, path.value))
        return root, None if named is None else named[0]


def contains(root: str, path: str) -> bool:
    return root == REPO_ROOT or path.startswith(root + SEPARATOR)


def _relative(root: str, path: str) -> str:
    return path if root == REPO_ROOT else path[len(root) + 1 :]


def _identifier(part: str) -> bool:
    return part.isidentifier() and not keyword.iskeyword(part)


def module_name(relative: str) -> tuple[str, bool] | None:
    """``a/b/c.py`` gives ``("a.b.c", False)``, ``a/b/__init__.py`` gives ``("a.b", True)``,
    and a path that is not importable by name gives None (IMPORT_RESOLUTION §3)."""
    *dirs, filename = relative.split(SEPARATOR)
    is_package = filename == INIT
    parts = dirs if is_package else [*dirs, filename.removesuffix(PY_SUFFIX)]
    if not parts or not all(_identifier(part) for part in parts):
        return None
    return ".".join(parts), is_package


def _unique(roots: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(roots))


def _ghost_names(root: str, ghosts: list[str]) -> tuple[tuple[str, RepoPath], ...]:
    names: dict[str, str] = {}
    for path in ghosts:
        if contains(root, path):
            named = module_name(_relative(root, path))
            if named is not None and (named[1] or named[0] not in names):
                names[named[0]] = path  # a package's __init__ beats a module, as in §3
    return tuple((name, RepoPath(names[name])) for name in sorted(names))


def _build_index(root: str, files: list[str]) -> ModuleIndex:
    packages: dict[str, str] = {}
    plain: dict[str, str] = {}
    directories: set[str] = set()
    unimportable: list[str] = []
    for path in files:
        if not contains(root, path):
            continue
        relative = _relative(root, path)
        *dirs, _ = relative.split(SEPARATOR)
        for depth in range(1, len(dirs) + 1):
            if not _identifier(dirs[depth - 1]):
                break
            directories.add(".".join(dirs[:depth]))
        named = module_name(relative)
        if named is None:
            unimportable.append(path)
        else:
            (packages if named[1] else plain)[named[0]] = path
    modules = {name: path for name, path in plain.items() if name not in packages} | packages
    return ModuleIndex(
        root=root,
        modules=tuple((name, RepoPath(modules[name])) for name in sorted(modules)),
        namespaces=tuple(sorted(d for d in directories if d not in modules)),
        shadowed=tuple(RepoPath(plain[name]) for name in sorted(plain) if name in packages),
        unimportable=tuple(RepoPath(path) for path in sorted(unimportable)),
    )


def build_layout(
    paths: Iterable[RepoPath],
    config: RootsConfig = DEFAULT_ROOTS,
    index: IndexPolicy = DEFAULT_INDEX,
    ingest: IngestPolicy = DEFAULT_INGEST,
    ghosts: Iterable[RepoPath] = (),
) -> Layout:
    """The roots, projects and per-root module indexes of one snapshot's regular files.

    ``ghosts`` are the merge-base paths of Python files the PR deleted, renamed away or
    type-changed (A6, ADR-0007); they get names under the same roots, and one still present
    at head as a regular file is not a ghost."""
    every = sorted({path.value for path in paths})
    python = [p for p in every if p.endswith(PY_SUFFIX)]
    files = [p for p in python if not index.excluded(p)]
    present_files = set(files)
    gone = sorted({g.value for g in ghosts} - present_files)
    gone = [g for g in gone if g.endswith(PY_SUFFIX) and not index.excluded(g)]
    notes: list[Diagnostic] = []
    missing: list[str] = []

    def present(root: str) -> bool:
        return any(contains(root, path) for path in every)

    def validated(raws: tuple[str, ...], key: str) -> tuple[str, ...]:
        kept: list[str] = []
        for position, raw in enumerate(raws):
            root = raw.removesuffix(SEPARATOR) if raw != SEPARATOR else raw
            if root != REPO_ROOT and RepoPath.parse(root, ingest.max_path_length) is None:
                notes.append(Diagnostic.of(Code.BAD_ROOT, detail=f"{key}[{position}]"))
            elif root == REPO_ROOT or root in kept:
                continue
            elif not present(root):
                missing.append(root)
            else:
                kept.append(root)
        return tuple(kept)

    shared: tuple[str, ...]
    if config.source_roots is None:
        src_files = [p for p in files if contains(DEFAULT_SRC, p)]
        has_init = f"{DEFAULT_SRC}{SEPARATOR}{INIT}" in files
        shared = (DEFAULT_SRC,) if src_files and not has_init else ()
    else:
        shared = validated(config.source_roots, "source_roots")
    shared = (*shared, REPO_ROOT)
    projects = tuple(
        Project(p.name, validated(p.roots, f"projects[{i}].roots"))
        for i, p in enumerate(config.projects)
    )
    every_root = sorted({*shared, *(root for p in projects for root in p.roots)})
    indexes = tuple(
        replace(_build_index(root, files), ghosts=_ghost_names(root, gone)) for root in every_root
    )
    by_root = {built.root: built for built in indexes}

    ambiguous: list[Ambiguity] = []
    scopes = [(None, shared), *((p.name, _unique((*p.roots, *shared))) for p in projects)]
    for scope, order in scopes:
        found: dict[str, set[RepoPath]] = {}
        for root in order:
            for name, path in by_root[root].modules:
                found.setdefault(name, set()).add(path)
        ambiguous += [
            Ambiguity(scope, name, tuple(sorted(found[name])))
            for name in sorted(found)
            if len(found[name]) > 1
        ]
    shadowed = sorted({path for built in indexes for path in built.shadowed})
    notes += [Diagnostic.of(Code.SHADOWED_MODULE, path=path) for path in shadowed]
    return Layout(
        shared_roots=shared,
        projects=projects,
        indexes=indexes,
        ambiguous=tuple(sorted(ambiguous, key=lambda a: (a.project or "", a.name))),
        excluded=tuple(RepoPath(p) for p in python if index.excluded(p)),
        missing_roots=tuple(sorted(set(missing))),
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
    )
