"""What one import record resolves to (IMPORT_RESOLUTION §4-§9, ADR-0005).

A ``Resolution`` says how a record was classified, which files of this repository it reaches
and why, and what the lookup tried. Every target keeps its basis and reasons: the record's
context, weakened by ``ambiguous`` or ``attribute-or-submodule`` (never strengthened).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Diagnostic
from prscope.model.paths import RepoPath


class EdgeKind(StrEnum):
    IMPORT = "import"
    PACKAGE_INIT = "package-init"  # an ancestor __init__.py that runs first (A5)


class Via(StrEnum):
    """How a target was reached by the §5 decision table."""

    MODULE = "module"  # the named module's file, or a plain module's attribute
    PACKAGE = "package"  # the named package's __init__.py
    SUBMODULE = "submodule"  # `from a.b import c` where a/b/c is in the index
    ATTRIBUTE_OF_PACKAGE = "attribute-of-package"  # `from a.b import c`, c not a submodule
    PARENT_PACKAGE = "parent-package"  # an ancestor package's __init__.py

    @property
    def kind(self) -> EdgeKind:
        return EdgeKind.PACKAGE_INIT if self is Via.PARENT_PACKAGE else EdgeKind.IMPORT


class Status(StrEnum):
    INTERNAL = "internal"  # resolved in this repository (targets may still be empty, §5)
    STDLIB = "stdlib"
    EXTERNAL = "external"  # third-party or unknown; includes open namespaces (A28)
    UNRESOLVED = "unresolved"  # the top-level name is internal, the full name is not


@dataclass(frozen=True, slots=True)
class Target:
    path: RepoPath
    via: Via
    basis: Basis
    reasons: tuple[Reason, ...]  # sorted, unique; empty exactly when confirmed

    def __post_init__(self) -> None:
        if self.basis not in (Basis.CONFIRMED, Basis.CONDITIONAL):
            raise ValueError("an edge is confirmed or conditional")
        if list(self.reasons) != sorted(set(self.reasons)):
            raise ValueError("reasons are sorted and unique")
        if (self.basis is Basis.CONFIRMED) != (not self.reasons):
            raise ValueError("reasons are given exactly when conditional")

    @property
    def kind(self) -> EdgeKind:
        return self.via.kind


@dataclass(frozen=True, slots=True)
class Step:
    """One lookup the resolver tried, for `prscope graph --explain` (C5.5)."""

    root: str
    name: str
    found: str  # "module", "package", "namespace", "missing" or "ghost" (A6)


@dataclass(frozen=True, slots=True)
class Resolution:
    status: Status
    module: str  # the dotted name looked up (for a from-import, the module after `from`)
    targets: tuple[Target, ...]  # sorted by (path, via); self-targets dropped
    diagnostics: tuple[Diagnostic, ...]  # sorted; bound to the importer and line
    prefix: str | None = None  # UNRESOLVED: the longest prefix that was found
    missing: tuple[str, ...] = ()  # dotted names that did not resolve (C6 compares them)
    candidates: tuple[RepoPath, ...] = ()  # ambiguous-module: every candidate, sorted
    trace: tuple[Step, ...] = ()

    def __post_init__(self) -> None:
        keys = [(t.path, t.via.value) for t in self.targets]
        if keys != sorted(set(keys)):
            raise ValueError("targets are sorted and unique by (path, via)")
        if self.targets and self.status is not Status.INTERNAL:
            raise ValueError("only an internal resolution has targets")
