"""Import extraction: every import statement in a syntax tree, with its context (SPEC §5 F2,
IMPORT_RESOLUTION §4 and §8 as amended by ADR-0021).

The walk is iterative, with an explicit stack that carries each node's enclosing context,
so no input depth can reach the recursion limit (static-only 4). It visits every node,
expressions included.

- ``import a.b as x, c`` gives one IMPORT record per name; aliases are dropped.
- ``from m import a, b as c`` gives one FROM record, names in source order, duplicates
  dropped; ``from m import *`` gives one STAR record. Relative forms keep their level, and
  ``from . import x`` has no module (None). ``from __future__ import …`` is ignored.

**Context (ADR-0021).** Each record has exactly one context, the first that applies of:
``type-checking`` (under ``if TYPE_CHECKING:``, never run), ``function-local`` (anywhere in
a def, async def or lambda), ``guarded`` (any part of a try, the bodies of if/elif/else,
while, for, with and match), ``top-level``. A class body takes its enclosing context.
Tests, iterables, ``with`` items, match subjects, decorators, defaults and annotations are
evaluated where the statement is, so they keep the enclosing context. Constants are never
evaluated: ``if True:`` is guarded.

Statements are counted before duplicates merge, so ``max_imports_per_file`` bounds the
work. Records that agree on everything but the line are one record with the first line.
"""

from __future__ import annotations

import ast
from typing import NamedTuple

from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.imports import FileFlags, ImportContext, ImportForm, ImportRecord, ParseOutcome
from prscope.model.policy import DEFAULT_PARSE, ParsePolicy

FUTURE = "__future__"
TYPING_MODULES = frozenset({"typing", "typing_extensions"})
TYPE_CHECKING = "TYPE_CHECKING"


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


class _Aliases(NamedTuple):
    typing: frozenset[str]  # names bound to typing or typing_extensions
    type_checking: frozenset[str]  # names bound to TYPE_CHECKING


def _other_bindings(node: ast.AST) -> list[str]:
    """Names a node binds other than by importing (assignment targets, def, class, ...)."""
    if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
        return [node.id]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
        return [node.name]
    if isinstance(node, ast.MatchMapping) and node.rest:
        return [node.rest]
    return []


def _collect_aliases(tree: ast.Module) -> _Aliases:
    """File-wide, any scope: the names a TYPE_CHECKING test may use (ADR-0021).

    A name counts only if every binding of it in the file is an import from typing or
    typing_extensions (or it is never bound). A file that assigns ``TYPE_CHECKING`` or
    imports it from elsewhere may run that block, so its block is only guarded.
    """
    typing, flags = set(TYPING_MODULES), {TYPE_CHECKING}
    rebound: set[str] = set()
    stack: list[ast.AST] = [tree]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.partition(".")[0]
                is_typing = alias.name in TYPING_MODULES or (
                    alias.asname is None and bound in TYPING_MODULES
                )
                (typing.add if is_typing else rebound.add)(bound)
        elif isinstance(node, ast.ImportFrom):
            from_typing = not node.level and node.module in TYPING_MODULES
            for alias in node.names:
                bound = alias.asname or alias.name
                if from_typing and alias.name == TYPE_CHECKING:
                    flags.add(bound)
                elif alias.name != "*":
                    rebound.add(bound)
        rebound.update(_other_bindings(node))
        stack.extend(ast.iter_child_nodes(node))
    return _Aliases(frozenset(typing - rebound), frozenset(flags - rebound))


def _is_type_checking(test: ast.expr, aliases: _Aliases) -> bool:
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
}
_LOCAL_FIELDS: dict[type[ast.AST], frozenset[str]] = {
    ast.FunctionDef: frozenset({"body"}),
    ast.AsyncFunctionDef: frozenset({"body"}),
    ast.Lambda: frozenset({"body"}),
}


def _children(node: ast.AST, state: _State, aliases: _Aliases) -> list[tuple[ast.AST, _State]]:
    kind = type(node)
    guarded = _GUARDED_FIELDS.get(kind, frozenset())
    local = _LOCAL_FIELDS.get(kind, frozenset())
    out: list[tuple[ast.AST, _State]] = []
    for name, value in ast.iter_fields(node):
        if name in local:
            child_state = state._replace(local=True)
        elif name in guarded:
            child_state = state._replace(guarded=True)
        elif kind is ast.If and name == "body":
            test = node.test  # type: ignore[attr-defined]
            checking = _is_type_checking(test, aliases)
            child_state = (
                state._replace(type_checking=True) if checking else state._replace(guarded=True)
            )
        else:
            child_state = state
        items = value if isinstance(value, list) else [value]
        out.extend((item, child_state) for item in items if isinstance(item, ast.AST))
    return out


def _from_records(node: ast.ImportFrom, context: tuple[ImportContext, ...]) -> list[ImportRecord]:
    level = node.level or 0
    if node.module == FUTURE and level == 0:
        return []
    if any(alias.name == "*" for alias in node.names):
        return [ImportRecord(ImportForm.STAR, node.module, (), level, node.lineno, context)]
    names = tuple(dict.fromkeys(alias.name for alias in node.names))
    return [ImportRecord(ImportForm.FROM, node.module, names, level, node.lineno, context)]


def extract_imports(tree: ast.Module, policy: ParsePolicy = DEFAULT_PARSE) -> ParseOutcome:
    """The file's parse outcome: sorted, merged records, or ``too-many-imports``."""
    aliases = _collect_aliases(tree)
    found: list[ImportRecord] = []
    stack: list[tuple[ast.AST, _State]] = [(tree, _State())]
    while stack:
        node, state = stack.pop()
        if isinstance(node, ast.Import):
            context = state.context()
            found.extend(
                ImportRecord(ImportForm.IMPORT, alias.name, (), 0, node.lineno, context)
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            found.extend(_from_records(node, state.context()))
        if len(found) > policy.max_imports_per_file:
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
    records = tuple(sorted(first.values(), key=ImportRecord.sort_key))
    return ParseOutcome(records, FileFlags(), (), analysed=True)
