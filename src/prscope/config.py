"""Configuration: `[tool.prscope]` from the merge-base's pyproject.toml (ADR-0010, A7).

Strict but never fatal. The bytes come from the git layer (never from a checkout). They
are size-capped by ``max_config_bytes`` before ``tomllib``, and a decode, encoding or
nesting failure is one ``config-unreadable`` warning: defaults are used. Every key is
checked on its own. An unknown key, a wrong type (``bool`` and floats are never integers),
a value out of range or a fixed value is one ``config-invalid`` warning naming the key
path, and that key keeps its default. ``risk.weights`` is all or nothing: it must name the
six factors with integers >= 0 summing to exactly 100, or the whole table is rejected and
never renormalised. Key names in diagnostics are capped at 128 code points (ADR-0010).

Configurable: ``source_roots``, ``projects``, ``test_patterns``, ``exclude``,
``max_file_bytes``, ``max_conftest_tests`` and ``[tool.prscope.risk]``'s weights,
saturation points and flag points. Fixed, so rejected here: the followed bases (ADR-0006),
the level thresholds, the floors and the factor list (RISK_MODEL §8).

Pure: bytes in, a validated configuration out. Parsing TOML runs nothing.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Literal, cast

from prscope.analysis.roots import DEFAULT_ROOTS, Project, RootsConfig
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.policy import (
    DEFAULT_INDEX,
    DEFAULT_INGEST,
    DEFAULT_RELATED,
    DEFAULT_RISK,
    DEFAULT_ROLES,
    FACTOR_NAMES,
    FLAG_NAMES,
    MAX_CONFTEST_TESTS,
    IndexPolicy,
    IngestPolicy,
    RelatedTestPolicy,
    RiskPolicy,
    RolePolicy,
)

Source = Literal["defaults", "merge-base:pyproject.toml", "commit:pyproject.toml", "cli"]
MAX_KEY_LENGTH = 128  # code points of a key path in a diagnostic (ADR-0010)
MAX_LIST_ITEMS = 1_024  # entries of one configured list
MAX_ROOTS = 64  # roots in one list, and projects (ADR-0029: report.json shows them)
MAX_PROJECT_NAME = 128  # code points; a longer name is refused, never cut (ADR-0029)
MAX_SATURATION = 1_000_000


@dataclass(frozen=True, slots=True)
class Config:
    source: Source
    roots: RootsConfig = DEFAULT_ROOTS
    roles: RolePolicy = DEFAULT_ROLES
    index: IndexPolicy = DEFAULT_INDEX
    ingest: IngestPolicy = DEFAULT_INGEST
    related: RelatedTestPolicy = DEFAULT_RELATED
    risk: RiskPolicy = DEFAULT_RISK
    diagnostics: tuple[Diagnostic, ...] = ()  # config-invalid and config-unreadable, sorted


DEFAULT_CONFIG = Config("defaults")


class _Invalid(Exception):
    """A value that fails its check; the key keeps its default."""


def _int(value: object, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise _Invalid
    return value


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > MAX_LIST_ITEMS:
        raise _Invalid
    if not all(isinstance(item, str) and item for item in value):
        raise _Invalid
    return tuple(value)


def _root(value: str) -> str:
    parts = value.split("/")
    if value.startswith("/") or "\\" in value or any(p in ("", "..") for p in parts):
        raise _Invalid
    return value


def _roots(value: object) -> tuple[str, ...]:
    roots = _strings(value)
    if len(roots) > MAX_ROOTS:
        raise _Invalid
    return tuple(_root(item) for item in roots)


def _projects(value: object) -> tuple[Project, ...]:
    if not isinstance(value, list) or len(value) > MAX_ROOTS:
        raise _Invalid
    found = []
    for item in value:
        if not isinstance(item, dict) or set(item) != {"name", "roots"}:
            raise _Invalid
        name = item["name"]
        if not isinstance(name, str) or not name or len(name) > MAX_PROJECT_NAME:
            raise _Invalid
        found.append(Project(name, _roots(item["roots"])))
    try:
        RootsConfig(projects=tuple(found))
    except ValueError as error:
        raise _Invalid from error
    return tuple(found)


def _patterns(value: object) -> tuple[str, ...]:
    patterns = _strings(value)
    try:
        RolePolicy(test_patterns=patterns)
    except ValueError as error:
        raise _Invalid from error
    return patterns


def _weights(value: object) -> tuple[tuple[str, int], ...]:
    if not isinstance(value, dict) or set(value) != set(FACTOR_NAMES):
        raise _Invalid
    weights = tuple((name, _int(value[name], 0, 100)) for name in FACTOR_NAMES)
    if sum(points for _, points in weights) != 100:
        raise _Invalid
    return weights


def _key(path: str) -> str:
    return path[:MAX_KEY_LENGTH]


class _Reader:
    """Applies one table's keys through their checks, collecting a diagnostic per failure."""

    def __init__(self) -> None:
        self.notes: list[Diagnostic] = []

    def invalid(self, path: str) -> None:
        self.notes.append(Diagnostic.of(Code.CONFIG_INVALID, detail=_key(path)))

    def take(
        self,
        table: Mapping[str, object],
        checks: Mapping[str, Callable[[object], object]],
        prefix: str = "",
    ) -> dict[str, object]:
        found: dict[str, object] = {}
        for name in sorted(table):
            check = checks.get(name)
            if check is None:
                self.invalid(f"{prefix}{name}")
                continue
            try:
                found[name] = check(table[name])
            except _Invalid:
                self.invalid(f"{prefix}{name}")
        return found


def _flag_points(reader: _Reader, value: object, base: RiskPolicy) -> tuple[tuple[str, int], ...]:
    if not isinstance(value, dict):
        raise _Invalid
    points = dict(base.flag_points)
    checks = {name: (lambda v: _int(v, 0, 100)) for name in FLAG_NAMES}
    points.update(cast("dict[str, int]", reader.take(value, checks, "risk.flag_points.")))
    return tuple((name, points[name]) for name in FLAG_NAMES)


def _saturation(value: object) -> int:
    return _int(value, 1, MAX_SATURATION)


def _risk_checks(reader: _Reader) -> dict[str, Callable[[object], object]]:
    """`[tool.prscope.risk]`'s keys and the check each value passes."""
    return {
        "weights": _weights,
        "direct_saturation": _saturation,
        "reach_min_denominator": _saturation,
        "reach_saturation_percent": lambda v: _int(v, 1, 100),
        "breadth_saturation": _saturation,
        "test_gap_saturation": _saturation,
        "flag_points": lambda v: _flag_points(reader, v, DEFAULT_RISK),
    }


def _risk(reader: _Reader, value: object) -> RiskPolicy:
    if not isinstance(value, dict):
        raise _Invalid
    checks = _risk_checks(reader)
    # Each value passed its check, so RiskPolicy only re-checks what spans keys.
    return replace(DEFAULT_RISK, **cast("dict[str, Any]", reader.take(value, checks, "risk.")))


def _table(data: bytes, ingest: IngestPolicy) -> dict[str, object] | Diagnostic:
    """The whole document, or the reason it cannot be read (ADR-0010)."""
    if len(data) > ingest.max_config_bytes:
        return Diagnostic.of(Code.CONFIG_UNREADABLE, detail="max_config_bytes")
    try:
        return tomllib.loads(data.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, RecursionError, MemoryError) as error:
        return Diagnostic.of(Code.CONFIG_UNREADABLE, detail=type(error).__name__)


def _prscope(document: Mapping[str, object]) -> object:
    tool = document.get("tool")
    return tool.get("prscope") if isinstance(tool, dict) else None


def _checks(reader: _Reader, ingest: IngestPolicy) -> dict[str, Callable[[object], object]]:
    """`[tool.prscope]`'s keys and the check each value passes."""
    return {
        "source_roots": _roots,
        "projects": _projects,
        "test_patterns": _patterns,
        "exclude": _strings,
        "max_file_bytes": lambda v: _int(v, 1, ingest.max_total_parse_bytes),
        "max_conftest_tests": lambda v: _int(v, 1, MAX_CONFTEST_TESTS),
        "risk": lambda v: _risk(reader, v),
    }


# The accepted keys, taken from the checks load() applies, so a list made from them (the
# site's configuration page) cannot name a key the loader refuses or miss one it reads.
CONFIG_KEYS: tuple[str, ...] = tuple(sorted(_checks(_Reader(), DEFAULT_INGEST)))
RISK_KEYS: tuple[str, ...] = tuple(sorted(_risk_checks(_Reader())))


def load(data: bytes | None, source: Source, ingest: IngestPolicy = DEFAULT_INGEST) -> Config:
    """The configuration in ``data`` (a pyproject.toml), over the policy defaults."""
    if data is None:
        return DEFAULT_CONFIG
    document = _table(data, ingest)
    if isinstance(document, Diagnostic):
        return Config("defaults", diagnostics=(document,))
    table = _prscope(document)
    if table is None:
        return DEFAULT_CONFIG
    reader = _Reader()
    if not isinstance(table, dict):
        reader.invalid("tool.prscope")
        return Config("defaults", diagnostics=tuple(reader.notes))
    found = reader.take(table, _checks(reader, ingest))
    # Each value below already passed the check registered for its key above.
    roots = RootsConfig(
        source_roots=cast("tuple[str, ...] | None", found.get("source_roots")),
        projects=cast("tuple[Project, ...]", found.get("projects", ())),
    )
    patterns = cast("tuple[str, ...]", found.get("test_patterns", DEFAULT_ROLES.test_patterns))
    exclude = cast("tuple[str, ...]", found.get("exclude", DEFAULT_INDEX.exclude))
    file_bytes = cast(int, found.get("max_file_bytes", ingest.max_file_bytes))
    conftest = cast(int, found.get("max_conftest_tests", DEFAULT_RELATED.max_conftest_tests))
    return Config(
        source=source,
        roots=roots,
        roles=replace(DEFAULT_ROLES, test_patterns=patterns),
        index=replace(DEFAULT_INDEX, exclude=exclude),
        ingest=replace(ingest, max_file_bytes=file_bytes),
        related=replace(DEFAULT_RELATED, max_conftest_tests=conftest),
        risk=cast(RiskPolicy, found.get("risk", DEFAULT_RISK)),
        diagnostics=tuple(sorted(reader.notes, key=Diagnostic.sort_key)),
    )


def _flat(table: object) -> dict[str, object] | None:
    """`[tool.prscope]` with `risk` one level flattened, for comparing two snapshots."""
    if not isinstance(table, dict):
        return None
    flat: dict[str, object] = {}
    for name, value in table.items():
        if name == "risk" and isinstance(value, dict):
            flat.update({f"risk.{key}": item for key, item in value.items()})
        else:
            flat[name] = value
    return flat


def changed_keys(
    base: bytes | None, head: bytes | None, ingest: IngestPolicy = DEFAULT_INGEST
) -> tuple[str, ...]:
    """The `[tool.prscope]` keys that differ between the merge-base and head (A7), sorted
    and capped; ``("tool.prscope",)`` when one side cannot be read and the bytes differ."""
    sides: list[dict[str, object]] = []
    for data in (base, head):
        if data is None:
            sides.append({})
            continue
        document = _table(data, ingest)
        if isinstance(document, Diagnostic):
            return () if base == head else ("tool.prscope",)
        sides.append(_flat(_prscope(document)) or {})
    old, new = sides
    keys = {key for key in {*old, *new} if old.get(key) != new.get(key)}
    return tuple(sorted(_key(key) for key in keys))
