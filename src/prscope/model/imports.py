"""Import records and parse outcomes: what the syntax of one file says (DATA_MODEL §4, ADR-0020).

A record holds only what the syntax says. Resolution comes later, so a parse depends on the
blob alone and can be cached by blob id across both snapshots (A6). For the same reason the
outcome's diagnostics carry no path; the path is attached when an outcome is bound to a file.

``basis_of`` and ``reasons_of`` give the basis and reasons an edge built from a record carries
(IMPORT_RESOLUTION §8). The resolver may only weaken them further, with ``ambiguous`` or
``attribute-or-submodule``; nothing here or later raises a basis (honest-impact 3).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Code, Diagnostic


class ImportForm(StrEnum):
    IMPORT = "import"  # import a.b (one record per name; the alias is irrelevant)
    FROM = "from"  # from a.b import c, d / from . import c
    STAR = "star"  # from a.b import *  (__all__ is never expanded)
    DYNAMIC_LITERAL = "dynamic-literal"  # importlib.import_module("a.b") with literal strings


class ImportContext(StrEnum):
    """The enclosing code that decides a record's basis (IMPORT_RESOLUTION §8, ADR-0021).

    The extractor gives each record one context, the first that applies of type-checking,
    function-local, guarded and top-level. ``TOP_LEVEL`` covers module level and class
    bodies there, and appears only alone.
    """

    TOP_LEVEL = "top-level"
    TYPE_CHECKING = "type-checking"  # body of `if TYPE_CHECKING:` with typing's own flag
    GUARDED = "guarded"  # any part of try; if/elif/else, while, for, with, match bodies
    FUNCTION_LOCAL = "function-local"  # def, async def, lambda (methods included)
    # `lazy import` / `lazy from` (PEP 810, Python 3.15) where the context would otherwise be
    # top-level; any other context keeps its own tag. Source syntax only (ADR-0024).
    LAZY = "lazy"


_TAG_REASON = {
    ImportContext.TYPE_CHECKING: Reason.TYPE_CHECKING,
    ImportContext.GUARDED: Reason.GUARDED,
    ImportContext.FUNCTION_LOCAL: Reason.LOCAL,
    ImportContext.LAZY: Reason.LAZY,
}

# DATA_MODEL §3, parse row, plus a parser defect (internal-error from analysis.parser for
# that blob only, C4.5): a file with one of these is `not-analysed` as an importer.
PARSE_FAILURE_CODES = frozenset(
    {
        Code.SYNTAX_ERROR,
        Code.NULL_BYTES,
        Code.DECODE_ERROR,
        Code.TOO_DEEP,
        Code.OUT_OF_MEMORY,
        Code.TOO_MANY_IMPORTS,
        Code.INTERNAL_ERROR,
    }
)


def _check_context(context: tuple[ImportContext, ...]) -> None:
    if context == (ImportContext.TOP_LEVEL,):
        return
    if not context or ImportContext.TOP_LEVEL in context:
        raise ValueError("context is top-level alone, or one or more tags")
    if list(context) != sorted(set(context)):
        raise ValueError("context tags are sorted and unique")


def reasons_of(form: ImportForm, context: tuple[ImportContext, ...]) -> tuple[Reason, ...]:
    """The sorted reasons an edge from this record carries; empty means confirmed."""
    _check_context(context)
    reasons = {_TAG_REASON[c] for c in context if c is not ImportContext.TOP_LEVEL}
    if form is ImportForm.DYNAMIC_LITERAL:
        reasons.add(Reason.DYNAMIC_LITERAL)
    return tuple(sorted(reasons))


def basis_of(form: ImportForm, context: tuple[ImportContext, ...]) -> Basis:
    """IMPORT_RESOLUTION §8: unconditional top-level syntax is confirmed, all else conditional."""
    return Basis.CONDITIONAL if reasons_of(form, context) else Basis.CONFIRMED


def _dotted(name: str) -> bool:
    return all(part.isidentifier() for part in name.split("."))


@dataclass(frozen=True, slots=True)
class ImportRecord:
    form: ImportForm
    module: str | None  # dotted text after import/from; None only for `from . import x`
    names: tuple[str, ...]  # FROM only: imported names in source order, aliases dropped
    level: int  # 0 absolute; n leading dots
    line: int
    context: tuple[ImportContext, ...]
    # DYNAMIC_LITERAL with level > 0 only: the literal `package=` argument. It is the anchor
    # of the relative name, instead of the file's own package (IMPORT_RESOLUTION §8, ADR-0020).
    package: str | None = None

    def __post_init__(self) -> None:
        _check_context(self.context)
        for number, what in ((self.line, "line"), (self.level, "level")):
            if isinstance(number, bool) or not isinstance(number, int):
                raise ValueError(f"{what} is an integer")
        if self.line < 1 or self.level < 0:
            raise ValueError("lines start at 1 and levels at 0")
        if self.module is not None and not _dotted(self.module):
            raise ValueError("module is a dotted name")
        relative_from = self.level > 0 and self.form in (ImportForm.FROM, ImportForm.STAR)
        if self.module is None and not relative_from:
            raise ValueError("only a relative from-import may omit the module")
        if (self.form is ImportForm.FROM) != bool(self.names):
            raise ValueError("names are given exactly for a from-import")
        if any(not n.isidentifier() for n in self.names) or len(set(self.names)) != len(self.names):
            raise ValueError("names are unique identifiers")
        if self.form is ImportForm.IMPORT and self.level:
            raise ValueError("a plain import is never relative")
        dynamic_relative = self.form is ImportForm.DYNAMIC_LITERAL and self.level > 0
        if (self.package is not None) != dynamic_relative:
            raise ValueError("package is given exactly for a relative dynamic import")
        if self.package is not None and not _dotted(self.package):
            raise ValueError("package is a dotted name")

    @property
    def basis(self) -> Basis:
        return basis_of(self.form, self.context)

    @property
    def reasons(self) -> tuple[Reason, ...]:
        return reasons_of(self.form, self.context)

    def sort_key(
        self,
    ) -> tuple[int, str, str, tuple[str, ...], int, str, tuple[ImportContext, ...]]:
        """By line, then module, then every other field, so the order is total (HC4)."""
        return (
            self.line,
            self.module or "",
            self.form.value,
            self.names,
            self.level,
            self.package or "",
            self.context,
        )


@dataclass(frozen=True, slots=True)
class FileFlags:
    # Lines of importlib/__import__ calls whose target is not a literal: `dynamic-import`.
    dynamic_sites: tuple[int, ...] = ()
    # The module body is empty or only a docstring (comments are not in the syntax tree).
    # Meaningful for `__init__.py` (ADR-0016); False whenever it is not known.
    is_effectively_empty: bool = False
    # Names the module binds at module scope (assignment, def, class or import target),
    # including inside module-level blocks; sorted and unique. Read for `__init__.py` by the
    # attribute-or-submodule rule (IMPORT_RESOLUTION §10, ADR-0005). A star import's names
    # are not seen.
    bindings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        sites = list(self.dynamic_sites)
        if sites != sorted(set(sites)) or any(line < 1 for line in sites):
            raise ValueError("dynamic sites are sorted, unique line numbers")
        names = list(self.bindings)
        if names != sorted(set(names)) or not all(name.isidentifier() for name in names):
            raise ValueError("bindings are sorted, unique identifiers")

    @property
    def has_unresolvable_dynamic_import(self) -> bool:
        return bool(self.dynamic_sites)


@dataclass(frozen=True, slots=True)
class ParseOutcome:
    """One file's parse. ``analysed`` is False exactly when the parse failed: then there is
    one diagnostic with a code from PARSE_FAILURE_CODES, and nothing else is claimed."""

    imports: tuple[ImportRecord, ...]  # sorted by ImportRecord.sort_key, unique
    flags: FileFlags
    diagnostics: tuple[Diagnostic, ...]  # sorted by Diagnostic.sort_key, no path
    analysed: bool

    def __post_init__(self) -> None:
        keys = [record.sort_key() for record in self.imports]
        if keys != sorted(set(keys)):
            raise ValueError("imports are sorted and unique")
        notes = [diagnostic.sort_key() for diagnostic in self.diagnostics]
        if notes != sorted(notes):
            raise ValueError("diagnostics are sorted")
        if any(diagnostic.path is not None for diagnostic in self.diagnostics):
            raise ValueError("outcome diagnostics carry no path; it is bound later")
        failures = [d for d in self.diagnostics if d.code in PARSE_FAILURE_CODES]
        if self.analysed and failures:
            raise ValueError("an analysed file has no parse failure")
        if not self.analysed and (
            len(failures) != 1
            or len(self.diagnostics) != 1
            or self.imports
            or self.flags != FileFlags()
        ):
            raise ValueError("a failed parse has one failure diagnostic and claims nothing")
