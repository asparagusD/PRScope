"""The report.json contract, schema 1.1, as one field table (ADR-0011, DATA_MODEL §8).

The table is data. ``reporting/validate.py`` interprets it on untrusted input, and
``emit_json_schema`` turns it into ``reporting/report.schema.json`` for people and for the
web code; a test keeps that file equal to what this table emits. Every string has a cap in
code points, every list a cap in entries, every object a closed set of keys. What JSON
Schema cannot say (orders, cross-field arithmetic, the repository-path rule) the validator
checks by hand; ``SCHEMA_GAPS`` names those checks.

Pure: no I/O. The caps come from the policy module (ReportPolicy, IngestPolicy) or are
schema constants here (ADR-0028, ADR-0029).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangeKind, Role
from prscope.model.diagnostics import Code, Severity
from prscope.model.impact import EVIDENCE_KEYS, FindingCode, Relation
from prscope.model.policy import DEFAULT_INGEST, DEFAULT_REPORT, MAX_CONFTEST_TESTS
from prscope.model.resolution import EdgeKind
from prscope.model.risk import FactorId, FloorId

SCHEMA_VERSION = "1.1"  # 1.1 adds affected[].why_notes (C8.3); 1.0 was never released

# Always printed (honest-impact 8, DATA_MODEL §8); the renderers own the sentences.
PERMANENT_LIMITATIONS = (
    "dynamic-not-traced",
    "merge-base-only",
    "python-version",
    "static-only",
    "unsupported-imports",
)
# Lists the writer may cut (ADR-0029), each recorded in `truncation` with its true total.
CUTTABLE = (
    "affected",
    "ambiguous_name_matches",
    "changed",
    "changed_dependencies",
    "conftest_scopes",
    "diagnostics",
    "findings",
    "graph.edges",
    "graph.nodes",
    "no_importing_test",
    "no_related_test",
    "tests",
)
SCHEMA_ID = "urn:prscope:report:1.1"  # a name, not a location: nothing fetches it

# ADR-0028: at most this many entries in a path list of one record (why, strongest_why,
# origins and the other per-record lists of paths); a longer path keeps its first and last
# half. A schema constant, so no configuration can move it.
PATH_LIST_CAP = 32
HALF = PATH_LIST_CAP // 2

# ADR-0029: string caps in code points, and the nesting the format needs at most.
PATH_CAP = DEFAULT_INGEST.max_path_length
MODULE_CAP = PATH_CAP
DETAIL_CAP = 256
KEY_CAP = 128
VERSION_CAP = 128
REPOSITORY_CAP = 140
WORD_CAP = 64
MAX_DEPTH = 8
MAX_INT = 2**53 - 1  # exact in JavaScript too (web/ reads the same numbers)

SHA_PATTERN = "^[0-9a-f]{40}([0-9a-f]{24})?$"
REPOSITORY_PATTERN = "^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$"
# A repo-relative POSIX path: no leading "/", no "\", no control character, no empty, "."
# or ".." segment (model/paths.py). The validator applies RepoPath's own rule as well.
PATH_PATTERN = r"^(?!\.\.?(/|$))(?!.*/\.\.?(/|$))[^/\\\x00-\x1f]+(/[^/\\\x00-\x1f]+)*$"
ROOT_PATTERN = r"^(\.|" + PATH_PATTERN[1:-1] + ")$"  # a source root: a path, or "."
WORD_PATTERN = "^[a-z0-9_-]+$"
DIGITS_PATTERN = "^(0|[1-9][0-9]{0,15})$"

TextKind = Literal["text", "path", "root", "sha", "repository", "word", "digits"]
Order = Literal["none", "sorted-unique"]


@dataclass(frozen=True, slots=True)
class Text:
    cap: int
    kind: TextKind = "text"
    enum: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class Integer:
    low: int = 0
    high: int = MAX_INT


@dataclass(frozen=True, slots=True)
class Flag:
    pass


@dataclass(frozen=True, slots=True)
class Maybe:
    """The inner field, or null."""

    inner: Field


@dataclass(frozen=True, slots=True)
class Seq:
    item: Field
    cap: int
    order: Order = "none"  # sorted-unique applies to string items


@dataclass(frozen=True, slots=True)
class Row:
    """A fixed-length array whose positions have their own fields (a graph edge)."""

    items: tuple[Field, ...]


@dataclass(frozen=True, slots=True)
class Record:
    """An object with exactly these keys, all required."""

    fields: tuple[tuple[str, Field], ...]


@dataclass(frozen=True, slots=True)
class Table:
    """An object used as a map: keys from ``key``, values from ``value``, at most ``cap``."""

    key: Text
    value: Field
    cap: int


Field = Text | Integer | Flag | Maybe | Seq | Row | Record | Table


def _enum(values: object) -> tuple[str, ...]:
    return tuple(sorted(str(getattr(v, "value", v)) for v in values))  # type: ignore[attr-defined]


PATH = Text(PATH_CAP, "path")
SHA = Text(64, "sha")
COUNT = Integer()
LINE = Integer(1)
BASES = tuple(sorted(b.label for b in Basis))
FOLLOWED = tuple(sorted(b.label for b in (Basis.CONFIRMED, Basis.CONDITIONAL)))
LIST = DEFAULT_REPORT.max_report_list


def _paths(cap: int = PATH_LIST_CAP) -> Seq:
    return Seq(PATH, cap)


# The reasons on a why-path's edges and `package-init` when it passes a package __init__.
WHY_NOTES = tuple(sorted({*_enum(Reason), EdgeKind.PACKAGE_INIT.value}))

LIMITING_EDGE = Record(
    (
        ("basis", Text(WORD_CAP, enum=FOLLOWED)),
        ("dst", PATH),
        ("line", LINE),
        ("src", PATH),
    )
)

AFFECTED = Record(
    (
        ("basis", Text(WORD_CAP, enum=BASES)),
        ("hops", Integer(1)),
        ("limiting_edge", Maybe(LIMITING_EDGE)),
        ("origin_count", Integer(1)),
        ("origins", Seq(PATH, PATH_LIST_CAP, "sorted-unique")),
        ("package_init_only", Flag()),
        ("path", PATH),
        ("strongest_hops", Maybe(Integer(1))),
        ("strongest_why", Maybe(_paths())),
        ("type_checking_only", Flag()),
        ("why", _paths()),
        ("why_basis", Text(WORD_CAP, enum=BASES)),
        ("why_notes", Seq(Text(WORD_CAP, enum=WHY_NOTES), len(WHY_NOTES), "sorted-unique")),
    )
)

TEST = Record(
    (
        ("basis", Text(WORD_CAP, enum=BASES)),
        ("hops", Maybe(Integer(1))),
        ("path", PATH),
        ("relation", Text(WORD_CAP, enum=_enum(Relation))),
        ("subject", PATH),
        ("via", Maybe(PATH)),
        ("why", _paths()),
    )
)

CHANGED = Record(
    (
        ("is_python", Flag()),
        ("kind", Text(WORD_CAP, enum=_enum(ChangeKind))),
        ("lines_added", Maybe(COUNT)),
        ("lines_removed", Maybe(COUNT)),
        ("old_path", Maybe(PATH)),
        ("path", PATH),
        ("role", Text(WORD_CAP, enum=_enum(Role))),
    )
)

DIAGNOSTIC = Record(
    (
        ("code", Text(WORD_CAP, enum=_enum(Code))),
        ("detail", Text(DETAIL_CAP)),
        ("line", Maybe(LINE)),
        ("path", Maybe(PATH)),
        ("severity", Text(WORD_CAP, enum=_enum(Severity))),
    )
)

FINDING = Record(
    (
        ("code", Text(WORD_CAP, enum=_enum(FindingCode))),
        (
            "evidence",
            Seq(Row((Text(WORD_CAP, enum=_enum(EVIDENCE_KEYS)), Text(MODULE_CAP))), 16),
        ),
        ("severity", Text(WORD_CAP, enum=("info", "notice"))),
        ("subject", PATH),
    )
)

FACTOR = Record(
    (
        ("detail", Table(Text(WORD_CAP, "word"), Text(PATH_CAP), 16)),
        ("id", Text(WORD_CAP, enum=_enum(FactorId))),
        ("normalised", Integer(0, 1000)),
        ("points", Integer(0, 100)),
        ("raw", COUNT),
        ("reason", Text(WORD_CAP, "word")),
        ("saturation", COUNT),
        ("subject_count", COUNT),
        ("subjects", Seq(Text(PATH_CAP), PATH_LIST_CAP)),
        ("weight", Integer(0, 100)),
    )
)

FLOOR = Record(
    (
        ("applied", Flag()),
        ("id", Text(WORD_CAP, enum=_enum(FloorId))),
        ("minimum", Integer(0, 100)),
        ("minimum_level", Text(WORD_CAP, enum=("high", "low", "medium"))),
    )
)

RISK = Record(
    (
        ("factors", Seq(FACTOR, len(FactorId))),
        ("floors", Seq(FLOOR, len(FloorId))),
        ("level", Text(WORD_CAP, enum=("high", "low", "medium"))),
        ("lower_bound", Flag()),
        ("note", Maybe(Text(WORD_CAP, enum=("no-python-source-change",)))),
        ("pre_floor", Integer(0, 100)),
        ("score", Integer(0, 100)),
    )
)

NODE = Record(
    (
        ("dynamic_site_count", COUNT),
        ("dynamic_sites", Seq(LINE, PATH_LIST_CAP)),
        ("is_init", Flag()),
        ("module_count", COUNT),
        ("modules", Seq(Text(MODULE_CAP), PATH_LIST_CAP, "sorted-unique")),
        ("path", PATH),
        ("role", Text(WORD_CAP, enum=_enum(Role))),
        ("status", Text(WORD_CAP, enum=("ghost", "not-analysed", "parsed"))),
    )
)

EDGE = Row(
    (
        Integer(0, DEFAULT_REPORT.report_graph_node_cap - 1),
        Integer(0, DEFAULT_REPORT.report_graph_node_cap - 1),
        Text(WORD_CAP, enum=_enum(EdgeKind)),
        Text(WORD_CAP, enum=FOLLOWED),
        Seq(Text(WORD_CAP, enum=_enum(Reason)), len(Reason), "sorted-unique"),
        Seq(LINE, DEFAULT_REPORT.max_lines_per_edge),
        Integer(1),
    )
)

STATS = Record(
    (
        ("changed_other", COUNT),
        ("changed_python", COUNT),
        ("cycles", COUNT),
        ("diagnostics_by_code", Table(Text(WORD_CAP, enum=_enum(Code)), COUNT, len(Code))),
        ("direct", COUNT),
        ("edges", COUNT),
        ("edges_by_basis", Table(Text(WORD_CAP, enum=FOLLOWED), COUNT, len(FOLLOWED))),
        ("modules", COUNT),
        ("no_importing_test", COUNT),
        ("no_related_test", COUNT),
        ("not_analysed", COUNT),
        ("package_init_only", COUNT),
        ("parsed", COUNT),
        ("python_files", COUNT),
        ("python_source_changed", Flag()),
        ("related_tests", COUNT),
        ("transitive", COUNT),
        ("unresolved_imports", COUNT),
    )
)

LIMITATION_CODES = tuple(sorted({*PERMANENT_LIMITATIONS, *_enum(Code)}))

REPORT = Record(
    (
        (
            "affected",
            Seq(AFFECTED, DEFAULT_REPORT.max_report_affected),
        ),
        (
            "ambiguous_name_matches",
            Seq(
                Record(
                    (
                        ("candidate_count", Integer(1)),
                        ("candidates", _paths()),
                        ("subject", PATH),
                    )
                ),
                LIST,
            ),
        ),
        ("changed", Seq(CHANGED, LIST)),
        (
            "changed_dependencies",
            Seq(
                Record(
                    (
                        ("depends_on", _paths()),
                        ("depends_on_count", Integer(1)),
                        ("path", PATH),
                    )
                ),
                LIST,
            ),
        ),
        (
            "config",
            Record(
                (
                    ("changed_in_pr", Flag()),
                    ("changed_keys", Seq(Text(KEY_CAP), 64, "sorted-unique")),
                    ("projects", Seq(Text(KEY_CAP), 64, "sorted-unique")),
                    ("roots", Seq(Text(PATH_CAP, "root"), 64)),
                    (
                        "source",
                        Text(WORD_CAP, enum=("cli", "defaults", "merge-base:pyproject.toml")),
                    ),
                )
            ),
        ),
        (
            "conftest_scopes",
            Seq(
                Record(
                    (
                        ("conftest", PATH),
                        ("count", COUNT),
                        ("directory", Text(PATH_CAP)),
                        ("tests", Seq(PATH, MAX_CONFTEST_TESTS, "sorted-unique")),
                    )
                ),
                LIST,
            ),
        ),
        ("diagnostics", Seq(DIAGNOSTIC, DEFAULT_REPORT.max_report_diagnostics)),
        ("findings", Seq(FINDING, LIST)),
        (
            "graph",
            Record(
                (
                    ("edges", Seq(EDGE, DEFAULT_REPORT.report_graph_edge_cap)),
                    ("nodes", Seq(NODE, DEFAULT_REPORT.report_graph_node_cap)),
                    ("truncated", Flag()),
                )
            ),
        ),
        (
            "limitations",
            Seq(
                Record((("code", Text(WORD_CAP, enum=LIMITATION_CODES)), ("count", COUNT))),
                len(LIMITATION_CODES),
            ),
        ),
        (
            "no_importing_test",
            Seq(
                Record(
                    (
                        ("name_match_count", COUNT),
                        ("name_matches", _paths()),
                        ("path", PATH),
                    )
                ),
                LIST,
            ),
        ),
        ("no_related_test", Seq(PATH, LIST, "sorted-unique")),
        (
            "pull_request",
            Record(
                (
                    ("base", SHA),
                    ("behind_base", Maybe(COUNT)),
                    ("head", SHA),
                    ("merge_base", Maybe(SHA)),
                    ("number", Maybe(Integer(1))),
                    ("repository", Maybe(Text(REPOSITORY_CAP, "repository"))),
                )
            ),
        ),
        ("risk", Maybe(RISK)),
        ("schema_version", Text(WORD_CAP, enum=(SCHEMA_VERSION,))),
        ("stats", STATS),
        ("status", Text(WORD_CAP, enum=("complete", "incomplete"))),
        ("tests", Seq(TEST, DEFAULT_REPORT.max_report_tests)),
        ("truncation", Table(Text(WORD_CAP, enum=CUTTABLE), COUNT, len(CUTTABLE))),
        (
            "tool",
            Record(
                (
                    ("git", Text(VERSION_CAP)),
                    ("name", Text(WORD_CAP, enum=("prscope",))),
                    ("python", Text(VERSION_CAP)),
                    ("version", Text(VERSION_CAP)),
                )
            ),
        ),
    )
)

# Checked by the validator, not expressible in JSON Schema (ADR-0011's named gaps).
SCHEMA_GAPS = (
    "list orders other than sorted-unique strings (affected by (hops, path), changed by "
    "path, graph edges by (src, dst, kind), and the other orders of DATA_MODEL §8)",
    "repository paths: strict UTF-8 (no lone surrogate)",
    "why and strongest_why start at the record's path, have min(hops + 1, 32) entries and "
    "end at a changed file",
    "origins hold min(origin_count, 32) entries, every one a changed file",
    "graph edge endpoints index existing nodes; line_count is at least len(lines)",
    "risk: points sum to pre_floor; score is pre_floor raised by applied floors, clamped; "
    "level follows the score; weights sum to 100; lower_bound follows analysis-truncated",
    "status is incomplete exactly when risk is null",
    "a list named in truncation is shorter than its total",
    "finding evidence: dependents, keys, line, package_init_only and sites are numbers, "
    "diagnostic is a diagnostic code, roots_changed is true; factor details are numbers; "
    "structural_flags subjects are flag names",
)

_PATTERNS: dict[TextKind, str] = {
    "path": PATH_PATTERN,
    "root": ROOT_PATTERN,
    "sha": SHA_PATTERN,
    "repository": REPOSITORY_PATTERN,
    "word": WORD_PATTERN,
    "digits": DIGITS_PATTERN,
}


def pattern(kind: TextKind) -> str | None:
    return _PATTERNS.get(kind)


def emit_json_schema() -> dict[str, object]:
    """The JSON Schema (draft 2020-12) of ``REPORT``. Iterative over an explicit stack."""
    root: dict[str, object] = {}
    work: list[tuple[Field, dict[str, object]]] = [(REPORT, root)]
    while work:
        field, out = work.pop()
        if isinstance(field, Text):
            out["type"] = "string"
            out["maxLength"] = field.cap
            if field.enum is not None:
                out["enum"] = list(field.enum)
            found = pattern(field.kind)
            if found is not None:
                out["pattern"] = found
        elif isinstance(field, Integer):
            out.update(type="integer", minimum=field.low, maximum=field.high)
        elif isinstance(field, Flag):
            out["type"] = "boolean"
        elif isinstance(field, Maybe):
            inner: dict[str, object] = {}
            out["anyOf"] = [inner, {"type": "null"}]
            work.append((field.inner, inner))
        elif isinstance(field, Seq):
            items: dict[str, object] = {}
            out.update(type="array", maxItems=field.cap, items=items)
            if field.order == "sorted-unique":
                out["uniqueItems"] = True
            work.append((field.item, items))
        elif isinstance(field, Row):
            slots: list[dict[str, object]] = [{} for _ in field.items]
            size = len(field.items)
            out.update(type="array", prefixItems=slots, items=False, minItems=size)
            out["maxItems"] = size
            work.extend(zip(field.items, slots, strict=True))
        elif isinstance(field, Record):
            props: dict[str, dict[str, object]] = {name: {} for name, _ in field.fields}
            out.update(
                type="object",
                properties=props,
                required=[name for name, _ in field.fields],
                additionalProperties=False,
            )
            work.extend((sub, props[name]) for name, sub in field.fields)
        else:
            names: dict[str, object] = {}
            values: dict[str, object] = {}
            out.update(type="object", propertyNames=names, additionalProperties=values)
            out["maxProperties"] = field.cap
            work.extend(((field.key, names), (field.value, values)))
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        "title": "PRScope report",
        "description": "report.json, schema "
        + SCHEMA_VERSION
        + " (generated from prscope.model.report_schema; "
        "the validator also checks: " + "; ".join(SCHEMA_GAPS) + ")",
        **root,
    }
