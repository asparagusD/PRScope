"""The strict report.json validator (ADR-0011, ADR-0029, THREAT_MODEL T8).

The privileged publisher trusts a report only after this accepts it, so every input is
treated as hostile. Hand-written and dependency-free (ADR-0001); it interprets the field
table in ``model/report_schema.py`` and then checks by hand what JSON Schema cannot say
(``SCHEMA_GAPS``).

Before parsing: the byte size and the nesting depth. While parsing: strict UTF-8, no
duplicate key, no float, no NaN or Infinity, no integer longer than 16 digits. Then every
field: exact types (a bool is not an int), enums, patterns, the repository-path rule, a cap
on every string (code points) and every list, and no unknown or missing key. Then the
cross-field rules. Problems are typed, carry an RFC 6901 JSON pointer, and are capped in
number. ``check`` never raises: anything unexpected is itself a problem.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from prscope.model.basis import Basis
from prscope.model.diagnostics import Code
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_REPORT, DEFAULT_RISK, FLAG_NAMES, ReportPolicy
from prscope.model.report_schema import (
    MAX_DEPTH,
    PATH_LIST_CAP,
    REPORT,
    Field,
    Flag,
    Integer,
    Maybe,
    Record,
    Row,
    Seq,
    Table,
    Text,
    TextKind,
    pattern,
)
from prscope.model.risk import FactorId, FloorId

MAX_PROBLEMS = 50
# Evidence values the renderers print as words or numbers, never through the escaper
# (C13.3a): each must be exactly what the analysis writes. Names and paths (module,
# package, target, file) are escaped wherever they are printed.
_DIGITS = re.compile(pattern("digits") or "")
_EVIDENCE_WORDS: dict[str, frozenset[str]] = {
    "diagnostic": frozenset(code.value for code in Code),
    "roots_changed": frozenset({"true"}),
}
_EVIDENCE_NUMBERS = frozenset({"dependents", "keys", "line", "package_init_only", "sites"})
MAX_INT_DIGITS = 16  # report_schema.MAX_INT is 2**53 - 1, sixteen digits
_KINDS: tuple[TextKind, ...] = ("path", "root", "sha", "repository", "word", "digits")
_PATTERNS = {kind: re.compile(found) for kind in _KINDS if (found := pattern(kind)) is not None}
_IMPORT_RELATIONS = ("imports-affected", "imports-changed")


@dataclass(frozen=True, slots=True)
class Problem:
    pointer: str  # RFC 6901; "" is the whole document
    code: str  # a fixed word, e.g. "unknown-key", "too-long", "risk-arithmetic"
    message: str  # fixed text plus numbers or field names from the table; never input


@dataclass(frozen=True, slots=True)
class Result:
    report: dict[str, Any] | None  # the parsed report, only when there is no problem
    problems: tuple[Problem, ...]

    @property
    def valid(self) -> bool:
        return not self.problems


class _Refused(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _pointer(parent: str, key: str | int) -> str:
    text = str(key).replace("~", "~0").replace("/", "~1")
    return f"{parent}/{text}"


def _depth(raw: bytes) -> int:
    """The deepest nesting of arrays and objects, outside strings, without parsing."""
    deepest = level = 0
    in_string = escaped = False
    for byte in raw:
        if in_string:
            if escaped:
                escaped = False
            elif byte == 0x5C:  # backslash
                escaped = True
            elif byte == 0x22:  # quote
                in_string = False
        elif byte == 0x22:
            in_string = True
        elif byte in (0x5B, 0x7B):  # [ {
            level += 1
            deepest = max(deepest, level)
        elif byte in (0x5D, 0x7D):  # ] }
            level -= 1
    return deepest


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for key, value in pairs:
        if key in found:
            raise _Refused("duplicate-key", "an object repeats a key")
        found[key] = value
    return found


def _no_float(_: str) -> float:
    raise _Refused("float", "numbers are integers")


def _no_constant(_: str) -> float:
    raise _Refused("float", "NaN and Infinity are not allowed")


def _int(text: str) -> int:
    if len(text.lstrip("-")) > MAX_INT_DIGITS:
        raise _Refused("out-of-range", "an integer has too many digits")
    return int(text)


def _parse(raw: bytes, policy: ReportPolicy) -> Any:
    if len(raw) > policy.max_report_read_bytes:
        raise _Refused("too-large", f"more than {policy.max_report_read_bytes} bytes")
    if _depth(raw) > MAX_DEPTH:
        raise _Refused("too-deep", f"nesting deeper than {MAX_DEPTH}")
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise _Refused("not-utf8", "not strict UTF-8") from error
    if text.startswith("﻿"):
        raise _Refused("not-utf8", "a byte order mark is not allowed")
    try:
        return json.loads(
            text,
            object_pairs_hook=_pairs,
            parse_float=_no_float,
            parse_constant=_no_constant,
            parse_int=_int,
        )
    except _Refused:
        raise
    except (ValueError, RecursionError) as error:
        raise _Refused("not-json", "not a JSON document") from error


class _Checker:
    def __init__(self) -> None:
        self.problems: list[Problem] = []

    def add(self, pointer: str, code: str, message: str) -> None:
        if len(self.problems) < MAX_PROBLEMS:
            self.problems.append(Problem(pointer, code, message))

    @property
    def full(self) -> bool:
        return len(self.problems) >= MAX_PROBLEMS

    def text(self, value: Any, field: Text, at: str) -> None:
        if type(value) is not str:
            self.add(at, "wrong-type", "expected a string")
            return
        if len(value) > field.cap:
            self.add(at, "too-long", f"more than {field.cap} code points")
            return
        if field.enum is not None and value not in field.enum:
            self.add(at, "not-in-enum", "not one of the allowed values")
            return
        compiled = _PATTERNS.get(field.kind)
        if compiled is not None and compiled.fullmatch(value) is None:
            self.add(at, "bad-pattern", f"not a valid {field.kind}")
            return
        is_path = field.kind == "path" or (field.kind == "root" and value != ".")
        if is_path and RepoPath.parse(value, field.cap) is None:
            self.add(at, "bad-path", "not a repository path")

    def walk(self, document: Any) -> None:
        """Iterative over an explicit stack: hostile input cannot reach the recursion limit."""
        work: list[tuple[Any, Field, str]] = [(document, REPORT, "")]
        while work and not self.full:
            value, field, at = work.pop()
            if isinstance(field, Text):
                self.text(value, field, at)
            elif isinstance(field, Integer):
                if type(value) is not int:
                    self.add(at, "wrong-type", "expected an integer")
                elif not field.low <= value <= field.high:
                    self.add(at, "out-of-range", f"outside {field.low}..{field.high}")
            elif isinstance(field, Flag):
                if type(value) is not bool:
                    self.add(at, "wrong-type", "expected true or false")
            elif isinstance(field, Maybe):
                if value is not None:
                    work.append((value, field.inner, at))
            elif isinstance(field, Seq):
                self._seq(value, field, at, work)
            elif isinstance(field, Row):
                if type(value) is not list or len(value) != len(field.items):
                    self.add(at, "wrong-type", f"expected an array of {len(field.items)}")
                else:
                    work.extend(
                        (item, sub, _pointer(at, i))
                        for i, (item, sub) in enumerate(zip(value, field.items, strict=True))
                    )
            elif isinstance(field, Record):
                self._record(value, field, at, work)
            else:
                self._table(value, field, at, work)

    def _seq(self, value: Any, field: Seq, at: str, work: list[tuple[Any, Field, str]]) -> None:
        if type(value) is not list:
            self.add(at, "wrong-type", "expected an array")
            return
        if len(value) > field.cap:
            self.add(at, "too-many", f"more than {field.cap} entries")
            return
        if field.order == "sorted-unique" and all(type(v) is str for v in value):
            if value != sorted(set(value)):
                self.add(at, "not-sorted", "entries are not sorted and unique")
        work.extend((item, field.item, _pointer(at, i)) for i, item in enumerate(value))

    def _record(
        self, value: Any, field: Record, at: str, work: list[tuple[Any, Field, str]]
    ) -> None:
        if type(value) is not dict:
            self.add(at, "wrong-type", "expected an object")
            return
        names = {name for name, _ in field.fields}
        for key in sorted(set(value) - names)[:MAX_PROBLEMS]:
            self.add(_pointer(at, key), "unknown-key", "not a field of this object")
        for name, sub in field.fields:
            if name not in value:
                self.add(_pointer(at, name), "missing-key", "required field")
            else:
                work.append((value[name], sub, _pointer(at, name)))

    def _table(self, value: Any, field: Table, at: str, work: list[tuple[Any, Field, str]]) -> None:
        if type(value) is not dict:
            self.add(at, "wrong-type", "expected an object")
            return
        if len(value) > field.cap:
            self.add(at, "too-many", f"more than {field.cap} keys")
            return
        for key, item in value.items():
            self.text(key, field.key, _pointer(at, key))
            work.append((item, field.value, _pointer(at, key)))


def _basis(label: str) -> Basis:
    return Basis[label.upper().replace("-", "_")]


def _bounded_length(total: int) -> int:
    return min(total, PATH_LIST_CAP)


class _Rules:
    """Cross-field rules (SCHEMA_GAPS); runs only on a structurally valid document."""

    def __init__(self, report: dict[str, Any], out: _Checker) -> None:
        self.r = report
        self.out = out
        cut = report["truncation"]
        self.changed_complete = "changed" not in cut
        self.ends = {c["path"] for c in report["changed"]} | {
            c["old_path"] for c in report["changed"] if c["old_path"] is not None
        }

    def run(self) -> None:
        self.status()
        self.order()
        self.affected()
        self.tests()
        self.graph()
        self.counts()
        self.truncation()
        self.risk()
        self.evidence()

    def evidence(self) -> None:
        for i, finding in enumerate(self.r["findings"]):
            for key, value in finding["evidence"]:
                words = _EVIDENCE_WORDS.get(key)
                number = key in _EVIDENCE_NUMBERS and _DIGITS.fullmatch(value) is not None
                if (words is not None and value not in words) or (
                    key in _EVIDENCE_NUMBERS and not number
                ):
                    at = _pointer(_pointer("/findings", i), "evidence")
                    self.out.add(at, "bad-evidence", f"{key} is a fixed word or a number")

    def status(self) -> None:
        if (self.r["status"] == "incomplete") != (self.r["risk"] is None):
            self.out.add("/risk", "status-mismatch", "risk is null exactly when incomplete")

    def order(self) -> None:
        keys: dict[str, Callable[[Any], Any]] = {
            "changed": lambda c: c["path"],
            "affected": lambda a: (a["hops"], a["path"]),
            "findings": lambda f: (f["code"], f["subject"], f["evidence"]),
            "changed_dependencies": lambda d: d["path"],
            "no_importing_test": lambda u: u["path"],
            "ambiguous_name_matches": lambda a: a["subject"],
            "conftest_scopes": lambda s: s["conftest"],
            "limitations": lambda entry: entry["code"],
        }
        for name, key in keys.items():
            seen = [key(item) for item in self.r[name]]
            if seen != sorted(seen) or len(set(map(repr, seen))) != len(seen):
                self.out.add(_pointer("", name), "not-sorted", "entries out of order or repeated")

    def _path_list(self, at: str, path: str, why: list[str], length: int) -> None:
        if len(why) != _bounded_length(length) or not why or why[0] != path:
            self.out.add(at, "bad-why", "a path starts at the record and has hops + 1 nodes")
        elif self.changed_complete and why[-1] not in self.ends:
            self.out.add(at, "bad-why", "a path ends at a changed file")

    def affected(self) -> None:
        for i, a in enumerate(self.r["affected"]):
            at = _pointer("/affected", i)
            self._path_list(_pointer(at, "why"), a["path"], a["why"], a["hops"] + 1)
            if len(a["origins"]) != _bounded_length(a["origin_count"]):
                self.out.add(_pointer(at, "origins"), "bad-count", "origins disagree with count")
            if self.changed_complete and not set(a["origins"]) <= self.ends:
                self.out.add(_pointer(at, "origins"), "bad-why", "origins are changed files")
            basis, why_basis = _basis(a["basis"]), _basis(a["why_basis"])
            stronger = basis > why_basis
            if basis < why_basis:
                self.out.add(_pointer(at, "basis"), "basis-order", "weaker than why_basis")
            strongest, hops = a["strongest_why"], a["strongest_hops"]
            if (strongest is None) != (hops is None) or stronger != (strongest is not None):
                self.out.add(
                    _pointer(at, "strongest_why"), "bad-why", "set exactly when basis is stronger"
                )
            elif strongest is not None:
                self._path_list(_pointer(at, "strongest_why"), a["path"], strongest, hops + 1)
            weak = why_basis is not Basis.CONFIRMED
            if weak != (a["limiting_edge"] is not None):
                self.out.add(
                    _pointer(at, "limiting_edge"), "bad-edge", "set exactly when why is weaker"
                )

    def tests(self) -> None:
        for i, t in enumerate(self.r["tests"]):
            at = _pointer("/tests", i)
            if t["relation"] in _IMPORT_RELATIONS:
                if t["hops"] is None:
                    self.out.add(_pointer(at, "hops"), "bad-why", "import relations have hops")
                    continue
                why = t["why"]
                if len(why) != _bounded_length(t["hops"] + 1) or not why or why[0] != t["path"]:
                    self.out.add(_pointer(at, "why"), "bad-why", "why starts at the test file")
                elif why[-1] != t["subject"]:
                    self.out.add(_pointer(at, "why"), "bad-why", "why ends at the subject")
            elif t["hops"] is not None or t["why"]:
                self.out.add(_pointer(at, "why"), "bad-why", "heuristic relations have no path")

    def graph(self) -> None:
        nodes, edges = self.r["graph"]["nodes"], self.r["graph"]["edges"]
        paths = [n["path"] for n in nodes]
        if paths != sorted(set(paths)):
            self.out.add("/graph/nodes", "not-sorted", "nodes are sorted by path, unique")
        keys = []
        for i, (src, dst, kind, _basis_label, _reasons, lines, line_count) in enumerate(edges):
            at = _pointer("/graph/edges", i)
            if src >= len(nodes) or dst >= len(nodes) or src == dst:
                self.out.add(at, "bad-edge", "endpoints index two different nodes")
            if line_count < len(lines) or lines != sorted(set(lines)):
                self.out.add(at, "bad-edge", "lines sorted, unique, at most line_count")
            keys.append((src, dst, kind))
        if keys != sorted(set(keys)):
            self.out.add("/graph/edges", "not-sorted", "edges by (src, dst, kind), unique")

    def counts(self) -> None:
        pairs = (
            ("changed_dependencies", "depends_on", "depends_on_count"),
            ("no_importing_test", "name_matches", "name_match_count"),
            ("ambiguous_name_matches", "candidates", "candidate_count"),
        )
        for name, items, total in pairs:
            for i, entry in enumerate(self.r[name]):
                if len(entry[items]) != _bounded_length(entry[total]):
                    self.out.add(_pointer(_pointer(f"/{name}", i), items), "bad-count", total)
        for i, node in enumerate(self.r["graph"]["nodes"]):
            at = _pointer("/graph/nodes", i)
            if len(node["modules"]) != _bounded_length(node["module_count"]):
                self.out.add(_pointer(at, "modules"), "bad-count", "module_count")
            if len(node["dynamic_sites"]) != _bounded_length(node["dynamic_site_count"]):
                self.out.add(_pointer(at, "dynamic_sites"), "bad-count", "dynamic_site_count")
        stats, cut = self.r["stats"], self.r["truncation"]
        if self.changed_complete:
            python = sum(1 for c in self.r["changed"] if c["is_python"])
            if (stats["changed_python"], stats["changed_other"]) != (
                python,
                len(self.r["changed"]) - python,
            ):
                self.out.add("/stats/changed_python", "bad-count", "changed counts")
        if "affected" not in cut:
            direct = sum(1 for a in self.r["affected"] if a["hops"] == 1)
            if (stats["direct"], stats["transitive"]) != (direct, len(self.r["affected"]) - direct):
                self.out.add("/stats/direct", "bad-count", "direct and transitive counts")
        for i, scope in enumerate(self.r["conftest_scopes"]):
            if len(scope["tests"]) > scope["count"]:
                self.out.add(_pointer("/conftest_scopes", i), "bad-count", "count")

    def truncation(self) -> None:
        for name, total in self.r["truncation"].items():
            parent, _, child = name.partition(".")
            held = self.r[parent][child] if child else self.r[parent]
            if len(held) >= total:
                self.out.add(_pointer("/truncation", name), "bad-count", "a cut list is shorter")
        hits = self.r["stats"]["diagnostics_by_code"].get("limit-hit", 0)
        if self.r["truncation"] and hits < 1:
            self.out.add("/truncation", "bad-count", "a cut is reported by limit-hit")

    def risk(self) -> None:
        risk = self.r["risk"]
        if risk is None:
            return
        factors, floors = risk["factors"], risk["floors"]
        if [f["id"] for f in factors] != [f.value for f in FactorId]:
            self.out.add("/risk/factors", "risk-arithmetic", "all six factors in fixed order")
        if [f["id"] for f in floors] != sorted(f.value for f in FloorId):
            self.out.add("/risk/floors", "risk-arithmetic", "both floors, by id")
        if sum(f["weight"] for f in factors) != 100:
            self.out.add("/risk/factors", "risk-arithmetic", "weights sum to 100")
        if sum(f["points"] for f in factors) != risk["pre_floor"]:
            self.out.add("/risk/pre_floor", "risk-arithmetic", "points sum to pre_floor")
        minimums = [f["minimum"] for f in floors if f["applied"]]
        if risk["score"] != min(100, max(0, risk["pre_floor"], *minimums)):
            self.out.add("/risk/score", "risk-arithmetic", "score is pre_floor raised by floors")
        policy = DEFAULT_RISK
        level = (
            "high"
            if risk["score"] >= policy.high_at
            else "medium"
            if risk["score"] >= policy.medium_at
            else "low"
        )
        if risk["level"] != level:
            self.out.add("/risk/level", "risk-arithmetic", "level follows the score")
        truncated = any(f["applied"] for f in floors if f["id"] == FloorId.ANALYSIS_TRUNCATED)
        if risk["lower_bound"] != truncated:
            self.out.add("/risk/lower_bound", "risk-arithmetic", "follows analysis-truncated")
        for i, factor in enumerate(factors):
            at = _pointer("/risk/factors", i)
            if len(factor["subjects"]) != _bounded_length(factor["subject_count"]):
                self.out.add(at, "bad-count", "subject_count")
            if any(_DIGITS.fullmatch(value) is None for value in factor["detail"].values()):
                self.out.add(_pointer(at, "detail"), "bad-detail", "details are numbers")
            flags = factor["id"] == FactorId.STRUCTURAL_FLAGS.value
            if flags and not set(factor["subjects"]) <= set(FLAG_NAMES):
                self.out.add(_pointer(at, "subjects"), "bad-flag", "subjects are flag names")


def check(raw: bytes, policy: ReportPolicy = DEFAULT_REPORT) -> Result:
    """Validate report.json bytes. Never raises; the report is returned only when valid."""
    try:
        try:
            document = _parse(raw, policy)
        except _Refused as refused:
            return Result(None, (Problem("", refused.code, refused.message),))
        checker = _Checker()
        checker.walk(document)
        if not checker.problems:
            _Rules(document, checker).run()
        if checker.problems:
            return Result(None, tuple(checker.problems))
        return Result(document, ())
    except Exception:  # never raise on hostile input; nothing from it reaches the message
        return Result(None, (Problem("", "internal-error", "the validator failed"),))
