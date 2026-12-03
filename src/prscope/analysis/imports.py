"""Import extraction: every import statement and importer call in a syntax tree, with its
context (SPEC §5 F2, IMPORT_RESOLUTION §4 and §8 as amended by ADR-0021).

The walk is iterative, with an explicit stack that carries each node's enclosing context,
so no input depth can reach the recursion limit (static-only 4). It visits every node,
expressions included.

- ``import a.b as x, c`` gives one IMPORT record per name; aliases are dropped.
- ``from m import a, b as c`` gives one FROM record, names in source order, duplicates
  dropped; ``from m import *`` gives one STAR record. Relative forms keep their level, and
  ``from . import x`` has no module (None). ``from __future__ import …`` is ignored.
- Importer calls (``analysis.dynamic``) give a DYNAMIC_LITERAL record for a literal name,
  or a dynamic-import site (a line, a diagnostic, no record) for a computed one.

**Context (ADR-0021).** Each record has exactly one context, the first that applies of:
``type-checking`` (under typing's ``if TYPE_CHECKING:``, never run), ``function-local``
(in a def, async def or lambda body, in an annotation, which may be deferred, or in a
generator expression, which is lazy), ``guarded`` (any part of a try; the bodies of
if/elif/else, while, for, with and match; an ``IfExp`` branch; a ``BoolOp`` operand after
the first; a list, set or dict comprehension body), and ``top-level``. A class body takes
its enclosing context. Tests, the first iterable of a comprehension, ``with`` items, match
subjects, decorators and defaults run where their statement is, so they keep the enclosing
context. Constants are never evaluated: ``if True:`` is guarded.

**Lazy imports (ADR-0024).** A statement written ``lazy import`` or ``lazy from`` (PEP 810,
``is_lazy`` in the 3.15 syntax tree) whose context would be ``top-level`` gets ``lazy``
instead; in any other context it keeps that context. Only the source syntax is read:
``__lazy_modules__`` and the interpreter's lazy-import modes are not modelled.

Records and sites are counted before duplicates merge, so ``max_imports_per_file`` bounds
the work. Records that agree on everything but the line are one record with the first line.
"""

from __future__ import annotations

import ast
from typing import NamedTuple

from prscope.analysis.aliases import TYPE_CHECKING, Aliases, collect_aliases
from prscope.analysis.bindings import module_bindings
from prscope.analysis.dynamic import Literal, read_call
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import FileFlags, ImportContext, ImportForm, ImportRecord, ParseOutcome
from prscope.model.policy import DEFAULT_PARSE, ParsePolicy

FUTURE = "__future__"


class _State(NamedTuple):
    type_checking: bool = False
    local: bool = False
    guarded: bool = False

    def context(self) -> tuple[ImportContext, ...]:
        if self.type_checking:
            return (ImportContext.TYPE_CHECKING,)
        if self.local:
            return (ImportContext.FUNCTION_LOCAL,)
        if self.guarded:
            return (ImportContext.GUARDED,)
        return (ImportContext.TOP_LEVEL,)

    def as_guarded(self) -> _State:
        return self._replace(guarded=True)

    def as_local(self) -> _State:
        return self._replace(local=True)


def _is_type_checking(test: ast.expr, aliases: Aliases) -> bool:
    if isinstance(test, ast.Name):
        return test.id in aliases.type_checking
    return (
        isinstance(test, ast.Attribute)
        and test.attr == TYPE_CHECKING
        and isinstance(test.value, ast.Name)
        and test.value.id in aliases.typing
    )


_GUARDED_FIELDS: dict[type[ast.AST], frozenset[str]] = {
    ast.If: frozenset({"orelse"}),  # "body" is decided by the test
    ast.While: frozenset({"body", "orelse"}),
    ast.For: frozenset({"body", "orelse"}),
    ast.AsyncFor: frozenset({"body", "orelse"}),
    ast.With: frozenset({"body"}),
    ast.AsyncWith: frozenset({"body"}),
    ast.Try: frozenset({"body", "handlers", "orelse", "finalbody"}),
    ast.TryStar: frozenset({"body", "handlers", "orelse", "finalbody"}),
    ast.Match: frozenset({"cases"}),
    ast.IfExp: frozenset({"body", "orelse"}),
}
_LOCAL_FIELDS: dict[type[ast.AST], frozenset[str]] = {
    ast.FunctionDef: frozenset({"body", "returns"}),
    ast.AsyncFunctionDef: frozenset({"body", "returns"}),
    ast.Lambda: frozenset({"body"}),
    ast.arg: frozenset({"annotation"}),
    ast.AnnAssign: frozenset({"annotation"}),
}
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _nodes(value: object) -> list[ast.AST]:
    items = value if isinstance(value, list) else [value]
    return [item for item in items if isinstance(item, ast.AST)]


def _comprehension_children(
    node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp, state: _State
) -> list[tuple[ast.AST, _State]]:
    # The first iterable runs at once; the rest runs per item, or lazily for a generator.
    inner = state.as_local() if isinstance(node, ast.GeneratorExp) else state.as_guarded()
    first, *later = node.generators
    out: list[tuple[ast.AST, _State]] = [(first.iter, state)]
    out += [(child, inner) for child in [first.target, *first.ifs]]
    for generator in later:
        out += [(child, inner) for child in [generator.target, generator.iter, *generator.ifs]]
    for name, value in ast.iter_fields(node):
        if name != "generators":
            out += [(child, inner) for child in _nodes(value)]
    return out


def _children(node: ast.AST, state: _State, aliases: Aliases) -> list[tuple[ast.AST, _State]]:
    if isinstance(node, _COMPREHENSIONS):
        return _comprehension_children(node, state)
    if isinstance(node, ast.BoolOp):
        first, *rest = node.values
        operands: list[tuple[ast.AST, _State]] = [(first, state)]
        return operands + [(value, state.as_guarded()) for value in rest]
    kind = type(node)
    guarded = _GUARDED_FIELDS.get(kind, frozenset())
    local = _LOCAL_FIELDS.get(kind, frozenset())
    out: list[tuple[ast.AST, _State]] = []
    for name, value in ast.iter_fields(node):
        if name in local:
            child = state.as_local()
        elif name in guarded:
            child = state.as_guarded()
        elif isinstance(node, ast.If) and name == "body":
            checking = _is_type_checking(node.test, aliases)
            child = state._replace(type_checking=True) if checking else state.as_guarded()
        else:
            child = state
        out.extend((item, child) for item in _nodes(value))
    return out


def _statement_context(
    node: ast.Import | ast.ImportFrom, state: _State
) -> tuple[ImportContext, ...]:
    """The state's context, or ``lazy`` for a top-level statement written lazy. ``is_lazy``
    exists from Python 3.15 only, so older parsers read it as false."""
    context = state.context()
    if context == (ImportContext.TOP_LEVEL,) and getattr(node, "is_lazy", False):
        return (ImportContext.LAZY,)
    return context


def _from_records(node: ast.ImportFrom, context: tuple[ImportContext, ...]) -> list[ImportRecord]:
    level = node.level or 0
    if node.module == FUTURE and level == 0:
        return []
    if any(alias.name == "*" for alias in node.names):
        return [ImportRecord(ImportForm.STAR, node.module, (), level, node.lineno, context)]
    names = tuple(dict.fromkeys(alias.name for alias in node.names))
    return [ImportRecord(ImportForm.FROM, node.module, names, level, node.lineno, context)]


def _is_effectively_empty(tree: ast.Module) -> bool:
    """Empty, or one docstring (comments are not in the tree)."""
    body = tree.body
    return not body or (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )


def _deeper_than(tree: ast.Module, limit: int) -> bool:
    """Whether any node lies deeper than ``limit`` (the module is depth 0); iterative."""
    stack: list[tuple[ast.AST, int]] = [(tree, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > limit:
            return True
        stack.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
    return False


def extract_imports(tree: ast.Module, policy: ParsePolicy = DEFAULT_PARSE) -> ParseOutcome:
    """The file's parse outcome: sorted, merged records and dynamic sites, or a failure.

    Depth is checked first, so a file over both limits is always ``too-deep``."""
    if _deeper_than(tree, policy.max_ast_depth):
        failure = Diagnostic.of(Code.TOO_DEEP, detail="max_ast_depth")
        return ParseOutcome((), FileFlags(), (failure,), analysed=False)
    aliases = collect_aliases(tree)
    found: list[ImportRecord] = []
    sites: list[int] = []
    stack: list[tuple[ast.AST, _State]] = [(tree, _State())]
    while stack:
        node, state = stack.pop()
        if isinstance(node, ast.Import):
            context = _statement_context(node, state)
            found.extend(
                ImportRecord(ImportForm.IMPORT, alias.name, (), 0, node.lineno, context)
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            found.extend(_from_records(node, _statement_context(node, state)))
        elif isinstance(node, ast.Call):
            call = read_call(node, aliases)
            if isinstance(call, Literal):
                found.append(
                    ImportRecord(
                        ImportForm.DYNAMIC_LITERAL,
                        call.module,
                        (),
                        call.level,
                        node.lineno,
                        state.context(),
                        call.package,
                    )
                )
            elif call:
                sites.append(node.lineno)
        if len(found) + len(sites) > policy.max_imports_per_file:
            failure = Diagnostic.of(Code.TOO_MANY_IMPORTS, detail="max_imports_per_file")
            return ParseOutcome((), FileFlags(), (failure,), analysed=False)
        stack.extend(_children(node, state, aliases))
    first: dict[tuple[object, ...], ImportRecord] = {}
    for record in found:
        key = (record.form, record.module, record.names, record.level, record.package,
               record.context)  # fmt: skip
        kept = first.get(key)
        if kept is None or record.line < kept.line:
            first[key] = record
    lines = tuple(sorted(set(sites)))
    return ParseOutcome(
        imports=tuple(sorted(first.values(), key=ImportRecord.sort_key)),
        flags=FileFlags(
            dynamic_sites=lines,
            is_effectively_empty=_is_effectively_empty(tree),
            bindings=module_bindings(tree),
        ),
        diagnostics=tuple(Diagnostic.of(Code.DYNAMIC_IMPORT, line=line) for line in lines),
        analysed=True,
    )
