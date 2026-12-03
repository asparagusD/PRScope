"""Resolve one import record and classify it (IMPORT_RESOLUTION §5-§7, §9).

Pure: a function of the record, the importer's path, the snapshot's ``Layout`` and the
``__init__`` bindings. Names are looked up per root in the importer's search order (§2),
never by file name (§7). The rule it would rather break is "invent an edge": an import that
is not found gives a diagnostic and no target.

Lookup (§3, PEP 420): the first root in search order that has the top-level name as a
module or regular package owns the whole dotted name; submodules come only from that root.
Only when no root has it do namespace portions combine, in root order, level by level.

Classification (§7), on the top-level name:
1. internal: a regular top-level name, or namespace portions holding the full name;
   a regular top-level name whose full name is missing is ``unresolved``;
2. standard library: ``sys.stdlib_module_names`` of the running Python (A16), checked also
   before namespace-only names, which a stdlib package always beats (PEP 420);
3. open namespace: portions only, full name missing: ``external`` with ``namespace-open``;
4. external, with ``other-project`` when another project's roots have the name (A29).
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass, replace

from prscope.analysis.roots import INIT, Layout
from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import ImportForm, ImportRecord
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.resolution import Resolution, Status, Step, Target, Via

STDLIB = frozenset(sys.stdlib_module_names)


@dataclass(frozen=True, slots=True)
class _Level:
    name: str
    path: RepoPath | None  # None for a namespace level


@dataclass(frozen=True, slots=True)
class _Walk:
    levels: tuple[_Level, ...]  # each prefix of the name that was found, in order
    regular_top: bool  # the top-level name is a module or regular package somewhere
    full: bool  # every component was found


def _is_package(path: RepoPath | None) -> bool:
    return path is not None and (path.value == INIT or path.value.endswith(SEPARATOR + INIT))


def _kind(path: RepoPath | None, namespace: bool) -> str:
    if path is not None:
        return "package" if _is_package(path) else "module"
    return "namespace" if namespace else "missing"


def _walk(layout: Layout, order: tuple[str, ...], name: str, trace: list[Step]) -> _Walk:
    parts = name.split(".")
    levels: list[_Level] = []
    owner: str | None = None  # the root that owns the name once a regular level is found
    for root in order:
        index = layout.index(root)
        path = index.get(parts[0])
        if path is not None:
            trace.append(Step(root, parts[0], _kind(path, False)))
            owner = root
            levels.append(_Level(parts[0], path))
            break
    portions: tuple[str, ...] = ()
    if owner is None:
        portions = tuple(r for r in order if layout.index(r).is_namespace(parts[0]))
        trace.extend(Step(r, parts[0], "namespace") for r in portions)
        if not portions:
            trace.extend(Step(r, parts[0], "missing") for r in order)
            return _Walk((), False, False)
        levels.append(_Level(parts[0], None))
    regular_top = owner is not None
    for depth in range(2, len(parts) + 1):
        current = levels[-1]
        if current.path is not None and not _is_package(current.path):
            break  # a plain module has no submodules
        nxt = ".".join(parts[:depth])
        candidates = (owner,) if owner is not None else portions
        found = next(
            ((r, p) for r in candidates if (p := layout.index(r).get(nxt)) is not None), None
        )
        if found is not None:
            owner = found[0]
            trace.append(Step(found[0], nxt, _kind(found[1], False)))
            levels.append(_Level(nxt, found[1]))
            continue
        portions = tuple(r for r in candidates if layout.index(r).is_namespace(nxt))
        trace.extend(Step(r, nxt, "namespace") for r in portions)
        if not portions:
            trace.extend(Step(r, nxt, "missing") for r in candidates)
            break
        owner = None
        levels.append(_Level(nxt, None))
    return _Walk(tuple(levels), regular_top, len(levels) == len(parts))


def resolve(
    record: ImportRecord,
    importer: RepoPath,
    layout: Layout,
    *,
    bindings: Mapping[RepoPath, tuple[str, ...]] | None = None,
    dependencies: frozenset[str] = frozenset(),
    stdlib: frozenset[str] = STDLIB,
) -> Resolution:
    """Resolve one record. ``dependencies`` are normalised distribution names from
    ``[project] dependencies`` (lowercase, ``-`` as ``_``). A relative record is first
    rewritten to the absolute name it means (§6) and looked up in the importer's own root
    first; one with nowhere to go is ``unresolved-relative`` with no target."""
    relative = record.level > 0
    if relative:
        rewritten = _rewrite(record, importer, layout)
        if isinstance(rewritten, str):
            note = Diagnostic.of(
                Code.UNRESOLVED_RELATIVE, path=importer, line=record.line, detail=rewritten
            )
            spelled = "." * record.level + (record.module or "")
            return Resolution(Status.UNRESOLVED, spelled, (), (note,))
        record, order = rewritten
    else:
        order = layout.search_order(importer)
    assert record.module is not None  # absolute records always name a module (model)
    bound = bindings or {}
    module = record.module
    top = module.split(".")[0]
    trace: list[Step] = []
    notes: set[Code] = set()
    walk = _walk(layout, order, module, trace)
    found: dict[tuple[RepoPath, Via], tuple[str, set[Reason]]] = {}
    missing: list[str] = []

    def add(level: _Level, via: Via, *extra: Reason) -> None:
        if level.path is not None and level.path != importer:
            _, reasons = found.setdefault((level.path, via), (level.name, set()))
            reasons.update(extra)

    def parents(levels: tuple[_Level, ...]) -> None:
        for level in levels:
            add(level, Via.PARENT_PACKAGE)

    def finish(status: Status, prefix: str | None = None) -> Resolution:
        return _finish(record, importer, layout, status, module, found, notes, prefix,
                       tuple(missing), tuple(trace))  # fmt: skip

    ghost = None if walk.full else _ghost(layout, order, module, trace)
    if ghost is not None:  # §3, A6: a name the PR deleted or renamed away is still internal
        add(_Level(module, ghost), Via.PACKAGE if _is_package(ghost) else Via.MODULE)
        parents(tuple(level for level in walk.levels if level.name != module))
        return finish(Status.INTERNAL)
    if not walk.levels or (not walk.regular_top and top in stdlib):
        if walk.levels:
            notes.add(Code.NAMESPACE_OPEN)
        if top in stdlib:
            return finish(Status.STDLIB)
        others = [i for i in layout.indexes if i.root not in order]
        if any(i.get(top) is not None or i.is_namespace(top) for i in others):
            notes.add(Code.OTHER_PROJECT)
        return finish(Status.EXTERNAL)
    # Only an absolute statement can be shadowed; a relative one names its own package.
    if walk.regular_top and not relative and top in stdlib:
        notes.add(Code.SHADOWS_STDLIB)
    if walk.regular_top and not relative and top.lower() in dependencies:
        notes.add(Code.SHADOWS_DEPENDENCY)
    if not walk.full:
        if not walk.regular_top:
            notes.add(Code.NAMESPACE_OPEN)
            return finish(Status.EXTERNAL)
        notes.add(Code.UNRESOLVED_INTERNAL)
        missing.append(module)
        return finish(Status.UNRESOLVED, walk.levels[-1].name)

    target = walk.levels[-1]
    plain_module = target.path is not None and not _is_package(target.path)
    if record.form is not ImportForm.FROM or plain_module:
        # import a.b.c, a star import, a literal dynamic import, or from <plain module>
        add(target, Via.PACKAGE if _is_package(target.path) else Via.MODULE)
        parents(walk.levels[:-1])
        return finish(Status.INTERNAL)
    for name in record.names:
        sub = _walk(layout, order, f"{module}.{name}", [])
        gone = None if sub.full else _ghost(layout, order, f"{module}.{name}", trace)
        if gone is not None:  # a submodule the PR deleted or renamed away (§3, A6)
            add(_Level(f"{module}.{name}", gone), Via.SUBMODULE)
            parents(walk.levels)
        elif sub.full:
            submodule = sub.levels[-1]
            extra: tuple[Reason, ...] = ()
            if target.path is not None and name in bound.get(target.path, ()):
                extra = (Reason.ATTRIBUTE_OR_SUBMODULE,)
            add(submodule, Via.PACKAGE if _is_package(submodule.path) else Via.SUBMODULE,
                *extra)  # fmt: skip
            parents(sub.levels[:-1])
        elif target.path is not None:
            add(target, Via.ATTRIBUTE_OF_PACKAGE)
            parents(walk.levels[:-1])
        elif walk.regular_top:  # a namespace directory inside a regular package
            notes.add(Code.UNRESOLVED_INTERNAL)
            missing.append(f"{module}.{name}")
        else:  # an open namespace has no attributes; other portions may provide it (A28)
            notes.add(Code.NAMESPACE_OPEN)
    if not found and missing:
        return finish(Status.UNRESOLVED, module)
    if not found and Code.NAMESPACE_OPEN in notes:
        return finish(Status.EXTERNAL)
    return finish(Status.INTERNAL)


def _ghost(layout: Layout, order: tuple[str, ...], name: str, trace: list[Step]) -> RepoPath | None:
    """The merge-base file of ``name`` when the PR deleted or renamed it away (§3, A6):
    the first root in search order whose ghosts have the name."""
    for root in order:
        path = layout.index(root).ghost(name)
        if path is not None:
            trace.append(Step(root, name, "ghost"))
            return path
    return None


def _rewrite(
    record: ImportRecord, importer: RepoPath, layout: Layout
) -> tuple[ImportRecord, tuple[str, ...]] | str:
    """§6: the absolute record a relative one means, and the roots to search; or the
    ``unresolved-relative`` detail when it has nowhere to go.

    1. Anchor: the importer's own package from its longest root (``a/b/c.py`` is in
       ``a.b``; ``a/b/__init__.py`` is ``a.b`` itself), or a literal ``package=`` (§8).
    2. Climb: level n removes n - 1 trailing components; removing all of them or more is
       beyond the top-level package, as ``importlib.util.resolve_name`` says.
    3. Rewrite: ``from .x import y`` is ``from B.x import y``; ``from . import x`` is
       ``from B import x``. The importer's own root is searched first, since that is the
       package the file is in; a name other roots also give stays ``ambiguous`` (§9).
    """
    order = layout.search_order(importer)
    if record.package is not None:
        package = record.package
    else:
        root, own = layout.own_name(importer)
        if own is None:
            return "not-importable"
        is_init = importer.value.rsplit(SEPARATOR, 1)[-1] == INIT
        package = own if is_init else own.rpartition(".")[0]
        if not package:
            return "no-package"
        order = (root, *(r for r in order if r != root))
    parts = package.split(".")
    if record.level - 1 >= len(parts):
        return "beyond-top"
    base = ".".join(parts[: len(parts) - (record.level - 1)])
    module = f"{base}.{record.module}" if record.module else base
    return replace(record, module=module, level=0, package=None), order


def _finish(
    record: ImportRecord,
    importer: RepoPath,
    layout: Layout,
    status: Status,
    module: str,
    found: dict[tuple[RepoPath, Via], tuple[str, set[Reason]]],
    notes: set[Code],
    prefix: str | None,
    missing: tuple[str, ...],
    trace: tuple[Step, ...],
) -> Resolution:
    """Weaken ambiguous targets (§9), apply the record's context, sort, bind diagnostics."""
    scope = layout.project_of(importer)
    candidates: set[RepoPath] = set()
    targets: list[Target] = []
    for (path, via), (name, extra) in sorted(
        found.items(), key=lambda item: (item[0][0], item[0][1].value)
    ):
        ambiguity = layout.ambiguity(scope, name)
        if ambiguity is not None and path in ambiguity.candidates:
            extra = extra | {Reason.AMBIGUOUS}
            candidates.update(ambiguity.candidates)
        reasons = tuple(sorted({*record.reasons, *extra}))
        basis = Basis.CONDITIONAL if reasons else Basis.CONFIRMED
        targets.append(Target(path, via, basis, reasons))
    if candidates:
        notes = notes | {Code.AMBIGUOUS_MODULE}
    diagnostics = [Diagnostic.of(code, path=importer, line=record.line) for code in notes]
    return Resolution(
        status=status,
        module=module,
        targets=tuple(targets),
        diagnostics=tuple(sorted(diagnostics, key=Diagnostic.sort_key)),
        prefix=prefix,
        missing=missing,
        candidates=tuple(sorted(candidates)),
        trace=trace,
    )
