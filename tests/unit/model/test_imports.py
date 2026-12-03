"""Import records, contexts, file flags and parse outcomes (DATA_MODEL §4, IR §8, ADR-0020)."""

from __future__ import annotations

import itertools
from dataclasses import FrozenInstanceError

import pytest

from prscope.model.basis import Basis, Reason
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import (
    PARSE_FAILURE_CODES,
    FileFlags,
    ImportContext,
    ImportForm,
    ImportRecord,
    ParseOutcome,
    basis_of,
    reasons_of,
)
from prscope.model.paths import RepoPath

TOP = (ImportContext.TOP_LEVEL,)
TAGS = tuple(c for c in ImportContext if c is not ImportContext.TOP_LEVEL)
# IR §8: each context tag names one edge reason.
TAG_REASON = {
    ImportContext.TYPE_CHECKING: Reason.TYPE_CHECKING,
    ImportContext.GUARDED: Reason.GUARDED,
    ImportContext.FUNCTION_LOCAL: Reason.LOCAL,
    ImportContext.LAZY: Reason.LAZY,
}


def _contexts() -> list[tuple[ImportContext, ...]]:
    """Every valid context: top level alone, or any non-empty sorted set of tags."""
    combos = [
        tuple(sorted(c)) for n in range(1, len(TAGS) + 1) for c in itertools.combinations(TAGS, n)
    ]
    return [TOP, *combos]


def _record(
    form: ImportForm, context: tuple[ImportContext, ...] = TOP, **kw: object
) -> ImportRecord:
    defaults: dict[ImportForm, dict[str, object]] = {
        ImportForm.IMPORT: {"module": "a.b", "names": (), "level": 0},
        ImportForm.FROM: {"module": "a", "names": ("b",), "level": 0},
        ImportForm.STAR: {"module": "a", "names": (), "level": 0},
        ImportForm.DYNAMIC_LITERAL: {"module": "plugins.x", "names": (), "level": 0},
    }
    fields: dict[str, object] = {"line": 1, "package": None, **defaults[form], **kw}
    return ImportRecord(form=form, context=context, **fields)  # type: ignore[arg-type]


@pytest.mark.parametrize("form", list(ImportForm))
@pytest.mark.parametrize("context", _contexts())
def test_basis_and_reasons_for_every_form_and_context(
    form: ImportForm, context: tuple[ImportContext, ...]
) -> None:
    reasons = {TAG_REASON[c] for c in context if c is not ImportContext.TOP_LEVEL}
    if form is ImportForm.DYNAMIC_LITERAL:
        reasons.add(Reason.DYNAMIC_LITERAL)
    expected = Basis.CONDITIONAL if reasons else Basis.CONFIRMED
    assert basis_of(form, context) is expected
    assert reasons_of(form, context) == tuple(sorted(reasons))
    record = _record(form, context)
    assert (record.basis, record.reasons) == (expected, tuple(sorted(reasons)))


def test_e15_contexts_give_the_documented_bases() -> None:
    # IR §12 E15: top level and class body confirmed; the rest conditional with one reason.
    assert basis_of(ImportForm.IMPORT, TOP) is Basis.CONFIRMED
    for tag, reason in TAG_REASON.items():
        assert basis_of(ImportForm.FROM, (tag,)) is Basis.CONDITIONAL
        assert reasons_of(ImportForm.FROM, (tag,)) == (reason,)


def test_bases_are_ordered_weakest_first() -> None:
    assert Basis.NOT_ANALYSED < Basis.HEURISTIC < Basis.CONDITIONAL < Basis.CONFIRMED
    assert [b.label for b in Basis] == ["not-analysed", "heuristic", "conditional", "confirmed"]


@pytest.mark.parametrize(
    "context",
    [
        (),
        (ImportContext.TOP_LEVEL, ImportContext.GUARDED),
        (ImportContext.TYPE_CHECKING, ImportContext.GUARDED),  # not sorted
        (ImportContext.GUARDED, ImportContext.GUARDED),  # not unique
    ],
)
def test_context_must_be_top_level_alone_or_sorted_unique_tags(
    context: tuple[ImportContext, ...],
) -> None:
    with pytest.raises(ValueError):
        _record(ImportForm.IMPORT, context)
    with pytest.raises(ValueError):
        basis_of(ImportForm.IMPORT, context)


@pytest.mark.parametrize(
    ("form", "fields"),
    [
        (ImportForm.IMPORT, {"names": ("x",)}),  # `import a.b` names nothing
        (ImportForm.IMPORT, {"level": 1}),  # `import` is never relative
        (ImportForm.IMPORT, {"module": None}),
        (ImportForm.FROM, {"names": ()}),
        (ImportForm.FROM, {"names": ("*",)}),  # star has its own form
        (ImportForm.FROM, {"names": ("b", "b")}),
        (ImportForm.FROM, {"module": None}),  # `from import b` needs a level
        (ImportForm.STAR, {"names": ("*",)}),
        (ImportForm.DYNAMIC_LITERAL, {"names": ("x",)}),
        (ImportForm.DYNAMIC_LITERAL, {"module": None}),
        (ImportForm.DYNAMIC_LITERAL, {"level": 1}),  # relative needs package=
        (ImportForm.DYNAMIC_LITERAL, {"package": "plugins"}),  # package= only when relative
        (ImportForm.FROM, {"level": 1, "package": "plugins"}),  # package= only for dynamic
        (ImportForm.IMPORT, {"module": "a..b"}),
        (ImportForm.IMPORT, {"module": "a.1b"}),
        (ImportForm.IMPORT, {"module": ""}),
        (ImportForm.FROM, {"names": ("not a name",)}),
        (ImportForm.IMPORT, {"line": 0}),
        (ImportForm.IMPORT, {"line": True}),
        (ImportForm.FROM, {"level": -1}),
    ],
)
def test_records_reject_shapes_the_syntax_cannot_produce(
    form: ImportForm, fields: dict[str, object]
) -> None:
    with pytest.raises(ValueError):
        _record(form, TOP, **fields)


def test_records_accept_every_form_the_syntax_can_produce() -> None:
    _record(ImportForm.FROM, module=None, level=1, names=("utils",))  # from . import utils
    _record(ImportForm.FROM, module="services.payment", level=2, names=("pay", "x"))
    _record(ImportForm.STAR, module=None, level=1)  # from . import *
    _record(ImportForm.DYNAMIC_LITERAL, module="csv_export", level=1, package="plugins")


def test_records_are_immutable_and_hashable() -> None:
    record = _record(ImportForm.FROM)
    with pytest.raises(FrozenInstanceError):
        record.line = 2  # type: ignore[misc]
    assert hash(record) == hash(_record(ImportForm.FROM))
    assert len({record, _record(ImportForm.FROM), _record(ImportForm.IMPORT)}) == 2
    flags = FileFlags()
    with pytest.raises(FrozenInstanceError):
        flags.is_effectively_empty = True  # type: ignore[misc]
    assert hash(_ok(record)) == hash(_ok(record))
    assert hash(_failed(Code.SYNTAX_ERROR)) == hash(_failed(Code.SYNTAX_ERROR))


def test_records_sort_by_line_then_module_then_the_rest() -> None:
    records = [
        _record(ImportForm.IMPORT, line=3, module="b"),
        _record(ImportForm.FROM, line=1, module="z"),
        _record(ImportForm.FROM, line=3, module="a", names=("y",)),
        _record(ImportForm.IMPORT, line=3, module="a"),
        _record(ImportForm.FROM, line=3, module=None, level=1, names=("x",)),
        _record(ImportForm.FROM, line=3, module="a", names=("x",)),
    ]
    ordered = sorted(records, key=ImportRecord.sort_key)
    assert [(r.line, r.module, r.form, r.names) for r in ordered] == [
        (1, "z", ImportForm.FROM, ("b",)),
        (3, None, ImportForm.FROM, ("x",)),
        (3, "a", ImportForm.FROM, ("x",)),
        (3, "a", ImportForm.FROM, ("y",)),
        (3, "a", ImportForm.IMPORT, ()),
        (3, "b", ImportForm.IMPORT, ()),
    ]
    # The key is total: no two distinct records compare equal.
    keys = [r.sort_key() for r in records]
    assert len(set(keys)) == len(keys)


def _ok(
    *imports: ImportRecord, flags: FileFlags | None = None, diagnostics: tuple[Diagnostic, ...] = ()
) -> ParseOutcome:
    return ParseOutcome(
        imports=imports, flags=flags or FileFlags(), diagnostics=diagnostics, analysed=True
    )


def _failed(code: Code, **kw: object) -> ParseOutcome:
    fields: dict[str, object] = {"imports": (), "flags": FileFlags(), "analysed": False, **kw}
    fields.setdefault("diagnostics", (Diagnostic.of(code, line=1, detail="SyntaxError"),))
    return ParseOutcome(**fields)  # type: ignore[arg-type]


def test_outcome_requires_sorted_unique_imports_and_sorted_diagnostics() -> None:
    first, second = _record(ImportForm.IMPORT, line=1), _record(ImportForm.IMPORT, line=2)
    _ok(first, second)
    with pytest.raises(ValueError):
        _ok(second, first)
    with pytest.raises(ValueError):
        _ok(first, first)
    late = Diagnostic.of(Code.DYNAMIC_IMPORT, line=9)
    early = Diagnostic.of(Code.DYNAMIC_IMPORT, line=2)
    with pytest.raises(ValueError):
        _ok(diagnostics=(late, early))


def test_outcome_diagnostics_carry_no_path() -> None:
    # The outcome is cached by blob id; the path is attached when it is bound to a file (C4.5).
    with pytest.raises(ValueError):
        _ok(diagnostics=(Diagnostic.of(Code.DYNAMIC_IMPORT, path=RepoPath("a.py"), line=2),))


def test_dynamic_sites_drive_the_unresolvable_flag() -> None:
    assert not FileFlags().has_unresolvable_dynamic_import
    assert FileFlags(dynamic_sites=(6, 7)).has_unresolvable_dynamic_import
    for sites in [(7, 6), (6, 6), (0,)]:
        with pytest.raises(ValueError):
            FileFlags(dynamic_sites=sites)


@pytest.mark.parametrize("code", sorted(PARSE_FAILURE_CODES))
def test_a_failed_parse_has_one_failure_and_claims_nothing(code: Code) -> None:
    assert not _failed(code).analysed
    with pytest.raises(ValueError):
        _failed(code, imports=(_record(ImportForm.IMPORT),))
    for flags in [FileFlags(is_effectively_empty=True), FileFlags(dynamic_sites=(1,))]:
        with pytest.raises(ValueError):
            _failed(code, flags=flags)
    with pytest.raises(ValueError):
        _failed(code, diagnostics=())  # a failure names its reason
    with pytest.raises(ValueError):
        _ok(diagnostics=(Diagnostic.of(code, line=1),))  # an analysed file has no failure


def test_parse_failure_codes_are_the_parse_stage_codes() -> None:
    # DATA_MODEL §3 parse row and a per-blob parser defect; too-large (git) and limit-hit
    # (pipeline) are other stages.
    assert PARSE_FAILURE_CODES == {
        Code.SYNTAX_ERROR,
        Code.NULL_BYTES,
        Code.DECODE_ERROR,
        Code.TOO_DEEP,
        Code.OUT_OF_MEMORY,
        Code.TOO_MANY_IMPORTS,
        Code.INTERNAL_ERROR,  # a parser defect for that blob (C4.5)
    }
    with pytest.raises(ValueError):
        _failed(Code.LIMIT_HIT)
    assert _ok(flags=FileFlags(dynamic_sites=(3,))).analysed
