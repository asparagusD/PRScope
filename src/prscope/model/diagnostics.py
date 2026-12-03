"""Diagnostics: problems with the analysis itself, never with the pull request (DATA_MODEL §3).

The codes are a closed list and each code has one fixed severity, so a diagnostic is built
with ``Diagnostic.of(code, ...)`` and the severity comes from ``SEVERITY``. ``detail`` is a
word from the code's fixed vocabulary or a number, never analysed text or an exception
message (static-only 9). The one exception, ``config-invalid``, carries a TOML key path that
every renderer escapes (ADR-0010).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from prscope.model.paths import RepoPath


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class Code(StrEnum):
    # context and git
    SHALLOW_HISTORY = "shallow-history"
    IGNORED_STATUS = "ignored-status"
    PATH_REJECTED = "path-rejected"
    SYMLINK_SKIPPED = "symlink-skipped"
    SUBMODULE_SKIPPED = "submodule-skipped"
    TOO_LARGE = "too-large"
    TOO_MANY_FILES = "too-many-files"
    MULTIPLE_MERGE_BASES = "multiple-merge-bases"
    NUMSTAT_UNKNOWN = "numstat-unknown"
    RENAME_LIMIT_HIT = "rename-limit-hit"
    PARTIAL_CLONE = "partial-clone"
    # configuration
    CONFIG_INVALID = "config-invalid"
    CONFIG_UNREADABLE = "config-unreadable"
    BAD_ROOT = "bad-root"
    ROOTS_SUSPECT = "roots-suspect"
    # parsing
    SYNTAX_ERROR = "syntax-error"
    NULL_BYTES = "null-bytes"
    DECODE_ERROR = "decode-error"
    TOO_DEEP = "too-deep"
    OUT_OF_MEMORY = "out-of-memory"
    TOO_MANY_IMPORTS = "too-many-imports"
    # resolution (IMPORT_RESOLUTION §11)
    UNRESOLVED_INTERNAL = "unresolved-internal"
    UNRESOLVED_RELATIVE = "unresolved-relative"
    AMBIGUOUS_MODULE = "ambiguous-module"
    OTHER_PROJECT = "other-project"
    SHADOWS_STDLIB = "shadows-stdlib"
    SHADOWS_DEPENDENCY = "shadows-dependency"
    SHADOWED_MODULE = "shadowed-module"
    NAMESPACE_OPEN = "namespace-open"
    POSSIBLY_INTERNAL = "possibly-internal"
    NOT_IMPORTABLE = "not-importable"
    EXCLUDED_TARGET = "excluded-target"
    DYNAMIC_IMPORT = "dynamic-import"
    # tests
    NAME_MATCH_AMBIGUOUS = "name-match-ambiguous"
    # pipeline
    LIMIT_HIT = "limit-hit"
    INTERNAL_ERROR = "internal-error"


_I, _W, _E = Severity.INFO, Severity.WARNING, Severity.ERROR

SEVERITY: dict[Code, Severity] = {
    Code.SHALLOW_HISTORY: _E,
    Code.IGNORED_STATUS: _I,
    Code.PATH_REJECTED: _W,
    Code.SYMLINK_SKIPPED: _I,
    Code.SUBMODULE_SKIPPED: _I,
    Code.TOO_LARGE: _W,
    Code.TOO_MANY_FILES: _W,
    Code.MULTIPLE_MERGE_BASES: _I,
    Code.NUMSTAT_UNKNOWN: _I,
    Code.RENAME_LIMIT_HIT: _W,
    Code.PARTIAL_CLONE: _E,
    Code.CONFIG_INVALID: _W,
    Code.CONFIG_UNREADABLE: _W,
    Code.BAD_ROOT: _W,
    Code.ROOTS_SUSPECT: _W,
    Code.SYNTAX_ERROR: _W,
    Code.NULL_BYTES: _W,
    Code.DECODE_ERROR: _W,
    Code.TOO_DEEP: _W,
    Code.OUT_OF_MEMORY: _W,
    Code.TOO_MANY_IMPORTS: _W,
    Code.UNRESOLVED_INTERNAL: _W,
    Code.UNRESOLVED_RELATIVE: _W,
    Code.AMBIGUOUS_MODULE: _W,
    Code.OTHER_PROJECT: _W,
    Code.SHADOWS_STDLIB: _I,
    Code.SHADOWS_DEPENDENCY: _I,
    Code.SHADOWED_MODULE: _I,
    Code.NAMESPACE_OPEN: _I,
    Code.POSSIBLY_INTERNAL: _I,
    Code.NOT_IMPORTABLE: _I,
    Code.EXCLUDED_TARGET: _I,
    Code.DYNAMIC_IMPORT: _I,
    Code.NAME_MATCH_AMBIGUOUS: _I,
    Code.LIMIT_HIT: _W,
    Code.INTERNAL_ERROR: _E,
}


# What a reader can do about a diagnostic, shown with it in Limitations (C8.2).
REMEDY: dict[Code, str] = {
    Code.SYNTAX_ERROR: (
        "If this file uses syntax newer than the Python that ran PRScope, "
        "run the action on the newest Python."
    ),
}


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: Code
    severity: Severity
    path: RepoPath | None
    line: int | None
    detail: str

    def __post_init__(self) -> None:
        if SEVERITY[self.code] is not self.severity:
            raise ValueError("severity does not match the code")
        if self.line is not None and (isinstance(self.line, bool) or self.line < 1):
            raise ValueError("line numbers start at 1")

    @classmethod
    def of(
        cls,
        code: Code,
        *,
        path: RepoPath | None = None,
        line: int | None = None,
        detail: str = "",
    ) -> Diagnostic:
        """Build a diagnostic whose severity is the code's fixed severity."""
        return cls(code=code, severity=SEVERITY[code], path=path, line=line, detail=detail)

    def sort_key(self) -> tuple[str, int, str, str]:
        """DATA_MODEL §3 order: (path or "", line or 0, code, detail)."""
        path = self.path.value if self.path is not None else ""
        return (path, self.line or 0, self.code.value, self.detail)
