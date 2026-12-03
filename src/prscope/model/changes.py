"""Changed files between the merge-base and the head (DATA_MODEL §2, SPEC §5 F1, A30).

Git status letters map as SPEC §5 F1 says, with two amendments: a copy (``C``) is ``added``,
and a type change (``T``) keeps its own kind so a ``.py`` file turning into a symlink is
visible as such. ``role`` is decided from the path alone by ``analysis.classify`` (C3.5);
this module only holds the value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from prscope.model.diagnostics import Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath

PYTHON_SUFFIX = ".py"


class ChangeKind(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"
    RENAMED = "renamed"
    TYPE_CHANGED = "type-changed"


class Role(StrEnum):
    SOURCE = "source"
    TEST = "test"
    OTHER = "other"


def is_python_change(path: RepoPath, old_path: RepoPath | None) -> bool:
    """SPEC §5 F1 filter: the path, or for a rename either path, ends in ``.py``."""
    paths = (path,) if old_path is None else (path, old_path)
    return any(p.value.endswith(PYTHON_SUFFIX) for p in paths)


@dataclass(frozen=True, slots=True)
class ChangedFile:
    path: RepoPath  # the path at head; the old path for deletions
    old_path: RepoPath | None  # renames only
    kind: ChangeKind
    is_python: bool
    role: Role
    lines_added: int | None  # None when numstat printed "-" (numstat-unknown, ADR-0002)
    lines_removed: int | None

    def __post_init__(self) -> None:
        if (self.old_path is not None) != (self.kind is ChangeKind.RENAMED):
            raise ValueError("old_path is set exactly for renames")
        if self.is_python != is_python_change(self.path, self.old_path):
            raise ValueError("is_python must follow the .py filter")
        counts = (self.lines_added, self.lines_removed)
        if counts.count(None) == 1:
            raise ValueError("line counts are both known or both unknown")
        for count in counts:
            if count is not None and (isinstance(count, bool) or count < 0):
                raise ValueError("line counts are non-negative integers")


@dataclass(frozen=True, slots=True)
class Changes:
    """The changed files between the merge-base and the head, sorted by path."""

    merge_base: Sha
    files: tuple[ChangedFile, ...]
    diagnostics: tuple[Diagnostic, ...]  # sorted by Diagnostic.sort_key

    def __post_init__(self) -> None:
        paths = [changed.path for changed in self.files]
        if paths != sorted(paths) or len(set(paths)) != len(paths):
            raise ValueError("files are unique and sorted by path")
        keys = [diagnostic.sort_key() for diagnostic in self.diagnostics]
        if keys != sorted(keys):
            raise ValueError("diagnostics are sorted")

    @property
    def has_python_source_changes(self) -> bool:
        """A changed `.py` file is a source module on its regular-file side (RISK_MODEL §2)."""
        return any(f.is_python and f.role is Role.SOURCE for f in self.files)
