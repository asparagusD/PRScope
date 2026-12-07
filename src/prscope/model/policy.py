"""The policy: every limit and weight PRScope uses (DATA_MODEL.md §10, honest-impact 9).

C3.1 adds the ingest part, the values the git layer needs before any file is parsed. Later
chunks add parsing, resolution, scoring and report values to this module, never elsewhere.
Values marked "fixed" change only through an ADR; "configurable" values are overridden from
``[tool.prscope]`` at the merge-base in C7.5 (ADR-0010).
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import IntEnum
from fnmatch import fnmatchcase

from prscope.model.basis import Basis


@dataclass(frozen=True, slots=True)
class IngestPolicy:
    # Larger blobs get `too-large` and are never read; the size comes from `ls-tree -l`.
    # Configurable. ADR-0009 (D9) and SPEC §5 F2; A24.
    max_file_bytes: int = 1_000_000
    # Python files kept per snapshot, dropped beyond it in ADR-0007 order with
    # `too-many-files`. ADR-0007 (D7), ADR-0009 (D9); A24.
    max_files: int = 20_000
    # Bytes parsed per snapshot; the rest is `not-analysed` with `limit-hit`.
    # ADR-0007 (D7), ADR-0009 (D9); A24.
    max_total_parse_bytes: int = 200_000_000
    # Longer paths get `path-rejected`; also the cap on every path in report.json.
    # ADR-0011 (D11).
    max_path_length: int = 1_024
    # Each git call is killed after this many seconds and the analysis is `incomplete`.
    # ADR-0002 (D2).
    git_timeout_seconds: int = 60
    # Whole lifetime of one snapshot's cat-file reader; each read also gets at most
    # git_timeout_seconds. ADR-0019.
    git_batch_seconds: int = 600
    # Characters of git's first stderr line kept, as printable ASCII, in a GitError; stderr
    # is never echoed raw. ADR-0018.
    git_error_excerpt_chars: int = 200
    # Longer revision names are refused before git runs. Fixed. ADR-0018.
    max_revision_length: int = 256
    # `-M50%`: git's default similarity threshold, named by SPEC §5 F1. Fixed. ADR-0003 (D3).
    rename_similarity: int = 50
    # Bytes of pyproject.toml read for configuration, checked before tomllib: the tomllib
    # docs recommend limiting untrusted input. Fixed. ADR-0010 (D10).
    max_config_bytes: int = 262_144
    # `-l1000`: git's documented default, explicit so user config cannot change results;
    # a hit gives `rename-limit-hit`. Fixed. ADR-0003 (D3).
    rename_limit: int = 1_000

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")
        if self.rename_similarity > 100:
            raise ValueError("rename_similarity is a percentage")


DEFAULT_INGEST = IngestPolicy()


@dataclass(frozen=True, slots=True)
class ParsePolicy:
    """Limits on one parsed file (DATA_MODEL §10)."""

    # Import statements counted per file, before duplicates merge; beyond it the file is
    # `too-many-imports` and not analysed. Real files have under 200. ADR-0009 (D9); A24.
    max_imports_per_file: int = 5_000
    # Deepest syntax tree walked, counted iteratively from the module (depth 0); deeper is
    # `too-deep`. Below CPython's own ceiling on every supported version and call depth, so
    # the verdict is the same everywhere: 3.11 parses about 3 x (recursion limit - stack
    # depth) levels, 2,985 from a shallow stack; 3.12 2,995; 3.14 5,966 or more. ADR-0022.
    max_ast_depth: int = 1_000

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")


DEFAULT_PARSE = ParsePolicy()


@dataclass(frozen=True, slots=True)
class RolePolicy:
    """Which `.py` files are tests (SPEC §5 F4, DATA_MODEL §10, ADR-0008).

    A pattern is either ``<dir>/**``, meaning some parent directory is named ``<dir>``, or a
    file-name glob such as ``test_*.py``. Configurable in C7.5 (ADR-0010).
    """

    # `tests.py` is Django's startapp layout (ADR-0025).
    test_patterns: tuple[str, ...] = ("test_*.py", "*_test.py", "tests.py", "tests/**", "test/**")
    # Test-support files: role `test`, never a source module (SPEC §5 F4, A3).
    support_names: tuple[str, ...] = ("conftest.py",)

    def __post_init__(self) -> None:
        for pattern in self.test_patterns:
            directory = pattern.removesuffix("/**")
            if not pattern or "/" in directory or directory in ("", ".", "..", "**"):
                raise ValueError("a test pattern is a file-name glob or '<dir>/**'")


DEFAULT_ROLES = RolePolicy()


# The most test files one changed conftest.py may list, in configuration and in report.json
# (ADR-0029); fixed.
MAX_CONFTEST_TESTS = 1_000


@dataclass(frozen=True, slots=True)
class RelatedTestPolicy:
    """Caps on the test mapping (DATA_MODEL §10, A12, ADR-0008)."""

    # Test files listed for one changed conftest.py; the count keeps the total, and a cut
    # gives `limit-hit` (detail `max_conftest_tests`). Configurable. ADR-0008 (D8).
    max_conftest_tests: int = 200

    def __post_init__(self) -> None:
        value = self.max_conftest_tests
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("max_conftest_tests must be an integer")
        if not 1 <= value <= MAX_CONFTEST_TESTS:
            raise ValueError("max_conftest_tests is 1 to MAX_CONFTEST_TESTS (ADR-0029)")


DEFAULT_RELATED = RelatedTestPolicy()


# RISK_MODEL §3, in its fixed order; the policy keys of `weights` and `flag_points`.
FACTOR_NAMES = (
    "direct_reach",
    "transitive_reach",
    "hub_position",
    "change_breadth",
    "test_gap",
    "structural_flags",
)
FLAG_NAMES = (
    "import_no_longer_resolves",
    "init_changed_with_dependents",
    "init_changed_active",
    "packaging_changed",
    "parse_failed_in_change",
    "dynamic_import_in_change",
)


def _non_negative_ints(pairs: tuple[tuple[str, int], ...], names: tuple[str, ...]) -> bool:
    return [n for n, _ in pairs] == list(names) and all(
        type(v) is int and v >= 0
        for _, v in pairs  # bool and float are not ints
    )


@dataclass(frozen=True, slots=True)
class RiskPolicy:
    """Potential change impact: weights, saturation points and flag points (RISK_MODEL §3,
    §8; DATA_MODEL §10). Every value is configurable from `[tool.prscope.risk]` (C7.5);
    the level thresholds, floors, factor list and followed bases are fixed. ADR-0009,
    ADR-0016 (D9)."""

    # Maximum points per factor, in FACTOR_NAMES order; they sum to exactly 100.
    weights: tuple[tuple[str, int], ...] = (
        ("direct_reach", 25),
        ("transitive_reach", 20),
        ("hub_position", 15),
        ("change_breadth", 10),
        ("test_gap", 15),
        ("structural_flags", 15),
    )
    # Direct reach saturates at 6 log steps: a reviewer cannot check more by hand.
    direct_saturation: int = 32
    # Transitive reach: the share's denominator is at least this many source modules...
    reach_min_denominator: int = 40
    # ...and the share is full at this percent of it.
    reach_saturation_percent: int = 25
    # Change breadth saturates at 5 log steps: mechanical sweeps do not dominate.
    breadth_saturation: int = 16
    # Untested changed modules at full points (SPEC §5 F5's untested cap of 3 x 5).
    test_gap_saturation: int = 3
    # Points per structural flag present, in FLAG_NAMES order (RISK_MODEL §3.6).
    flag_points: tuple[tuple[str, int], ...] = (
        ("import_no_longer_resolves", 8),
        ("init_changed_with_dependents", 5),
        ("init_changed_active", 8),
        ("packaging_changed", 4),
        ("parse_failed_in_change", 5),
        ("dynamic_import_in_change", 3),
    )

    # Flag points at which structural flags saturate. Fixed (RISK_MODEL §3, "min(15, ...)").
    flag_saturation: int = 15
    # Level thresholds: medium from this score, high from the next. Fixed (SPEC §5 F5).
    medium_at: int = 30
    high_at: int = 60
    # The minimum score of each applied floor, at the medium level. Fixed (RISK_MODEL §4).
    floor_minimum: int = 30

    def __post_init__(self) -> None:
        if not 0 < self.medium_at < self.high_at <= 100 or self.floor_minimum > 100:
            raise ValueError("0 < medium_at < high_at <= 100, and floors are scores")
        if not _non_negative_ints(self.weights, FACTOR_NAMES):
            raise ValueError("weights name the six factors in order, as integers >= 0")
        if sum(v for _, v in self.weights) != 100:
            raise ValueError("weights sum to exactly 100")
        if not _non_negative_ints(self.flag_points, FLAG_NAMES):
            raise ValueError("flag_points name the six flags in order, as integers >= 0")
        for name in (
            "flag_saturation",
            "floor_minimum",
            "direct_saturation",
            "reach_min_denominator",
            "reach_saturation_percent",
            "breadth_saturation",
            "test_gap_saturation",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.reach_saturation_percent > 100:
            raise ValueError("reach_saturation_percent is at most 100")

    def weight(self, factor: str) -> int:
        return dict(self.weights)[factor]

    def points_for(self, flag: str) -> int:
        return dict(self.flag_points)[flag]


DEFAULT_RISK = RiskPolicy()


@dataclass(frozen=True, slots=True)
class IndexPolicy:
    """Files never indexed or parsed (DATA_MODEL §10 `exclude`, SPEC §5 F2, ADR-0004).

    ``exclude_dirs`` are globs matched against each parent directory name;
    ``exclude`` holds configured globs matched against the whole path (C7.5, ADR-0010).
    """

    exclude_dirs: tuple[str, ...] = (
        ".git",
        ".venv",
        "venv",
        "env",
        ".tox",
        ".nox",
        "build",
        "dist",
        "node_modules",
        "__pycache__",
        "*.egg-info",
    )
    exclude: tuple[str, ...] = ()

    def excluded(self, path: str) -> bool:
        *parents, _ = path.split("/")
        if any(fnmatchcase(part, glob) for part in parents for glob in self.exclude_dirs):
            return True
        return any(fnmatchcase(path, glob) for glob in self.exclude)


DEFAULT_INDEX = IndexPolicy()


@dataclass(frozen=True, slots=True)
class GraphPolicy:
    """Limits of the graph stage (DATA_MODEL §10)."""

    # Candidate paths kept on one `possibly-internal` diagnostic, sorted; the match count
    # says how many there were. Fixed. ADR-0015.
    max_possibly_internal_candidates: int = 20
    # `roots-suspect` when at least this many source modules have 0 internal import edges:
    # below it, no internal import is plausible. Fixed. ADR-0004 (D4).
    roots_suspect_min_modules: int = 20
    # `roots-suspect` from strong `possibly-internal` matches (files importing a strongly
    # matched top-level name): at least 1, and at least this many... Fixed. ADR-0015 (D4).
    possibly_internal_min_count: int = 20
    # ...or at least this percent of the internal import edges, in integer arithmetic.
    possibly_internal_min_percent: int = 10

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")
        if self.possibly_internal_min_percent > 100:
            raise ValueError("possibly_internal_min_percent is at most 100")


DEFAULT_GRAPH = GraphPolicy()


@dataclass(frozen=True, slots=True)
class BlastPolicy:
    """What the blast-radius traversal follows (DATA_MODEL §10, ADR-0006)."""

    # Edge bases the reverse traversal follows, strongest first. Heuristic links are never
    # traversed (honest-impact 4) and no edge is not-analysed, so only confirmed and
    # conditional may appear. There is no hop cap (`max_hops`: none): a cap would hide real
    # dependents. Fixed. ADR-0006 (D6).
    follow_bases: tuple[Basis, ...] = (Basis.CONFIRMED, Basis.CONDITIONAL)
    # File-name globs whose change gives `packaging-changed`: the roots or dependencies may
    # move. Matched on the file name at any depth. A changed conftest.py is left to the test
    # mapping (C7). Fixed. DATA_MODEL §6; tox.ini added in C6.4.
    packaging_files: tuple[str, ...] = (
        "MANIFEST.in",
        "pyproject.toml",
        "requirements*.txt",
        "setup.cfg",
        "setup.py",
        "tox.ini",
    )

    def __post_init__(self) -> None:
        bases = self.follow_bases
        if (
            not bases
            or list(bases) != sorted(set(bases), reverse=True)
            or not set(bases) <= {Basis.CONFIRMED, Basis.CONDITIONAL}
        ):
            raise ValueError("follow_bases is a non-empty, strongest-first subset of edge bases")


DEFAULT_BLAST = BlastPolicy()


@dataclass(frozen=True, slots=True)
class ReportPolicy:
    """Caps on what report.json carries (DATA_MODEL §10, ADR-0011)."""

    # Affected records kept in report.json, nearest first; beyond it a `limit-hit`
    # diagnostic (detail `max_report_affected`). ADR-0011 (D11).
    max_report_affected: int = 5_000
    # Nodes of the report's graph, the subgraph induced on the changed files and the
    # affected modules: changed files first, then affected modules by (hops, path);
    # `truncated` is set when the cap cuts it. ADR-0011 (D11).
    report_graph_node_cap: int = 2_000
    # Edges of the report's graph, those between the nearest kept nodes first. ADR-0011.
    report_graph_edge_cap: int = 10_000
    # Source lines kept per edge in report.json; `line_count` keeps the total. ADR-0011.
    max_lines_per_edge: int = 20
    # Test relations and diagnostics kept in report.json, in their order (DATA_MODEL §10).
    max_report_tests: int = 5_000
    max_report_diagnostics: int = 2_000
    # Every other top-level list of report.json (ADR-0029). Each cut is recorded in the
    # report's `truncation` with the true total, and a `limit-hit` names the list.
    max_report_list: int = 5_000
    # The writer's budget, measured on the exact bytes it writes; past it, lists are cut in
    # ADR-0029's order. Fixed.
    max_report_bytes: int = 16_000_000
    # What a reader of report.json accepts, checked before parsing (the artifact's
    # decompressed cap, DATA_MODEL §10). Fixed.
    max_report_read_bytes: int = 20_000_000

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")


DEFAULT_REPORT = ReportPolicy()


@dataclass(frozen=True, slots=True)
class CommentPolicy:
    """The Markdown comment's caps (SPEC §5 F6, DATA_MODEL §10, ADR-0011). Fixed."""

    # UTF-8 bytes of the whole comment; past it, rows leave the longest list first (by
    # rendered bytes, ties by section order). The never-trimmed parts stay. ADR-0011 (D11).
    comment_byte_budget: int = 60_000
    # Rows shown before a list collapses into <details>. SPEC §5 F6.
    max_items_inline: int = 10
    # Rows inside one list's <details>; then "… and N more". DATA_MODEL §10 (D11).
    max_items_listed: int = 500
    # The Mermaid mini-graph is drawn only when the report graph has 1 to this many nodes.
    # Safe-to-cut item 4. DATA_MODEL §10 (D13).
    mermaid_node_cap: int = 25
    # Code points of a path shown in the comment; a longer path keeps its start and end
    # around "…" (report.json keeps it whole).
    max_path_display: int = 120
    # Bytes PRScope appends to the job summary in one step; checked: "each step is
    # restricted to a maximum size of 1MiB" (workflow commands page). DATA_MODEL §10 (D12).
    summary_byte_budget: int = 1_000_000

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")


DEFAULT_COMMENT = CommentPolicy()


@dataclass(frozen=True, slots=True)
class PublishPolicy:
    """What the publish job accepts from another run (DATA_MODEL §10, ADR-0012, ADR-0017).
    Fixed."""

    # The artifact zip as downloaded, at most this many bytes (declared sizes ignored).
    artifact_max_bytes: int = 25_000_000
    # Entries in that zip; more is refused.
    artifact_max_entries: int = 4
    # GitHub returns at most 3,000 files for a pull request (checked, REST pulls page); a
    # list that reaches it cannot prove the protected paths are untouched (ADR-0017).
    max_pr_files: int = 3_000
    # The triggering event's JSON (GITHUB_EVENT_PATH), read at most this many bytes.
    max_event_bytes: int = 10_000_000
    # Seconds a comment write may wait before a retry (5xx backoff or a rate limit); a longer
    # wait gives up instead, so an older run never writes after a newer one. ADR-0060.
    max_write_wait_seconds: int = 10

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field.name} must be a positive integer")


DEFAULT_PUBLISH = PublishPolicy()


class ExitCode(IntEnum):
    """Every exit code of the CLI (SPEC §6, A17, A23, ADR-0030). Only `gate` reads the score."""

    OK = 0
    INTERNAL_ERROR = 1  # unexpected failure; analyze first writes an incomplete report (A21)
    USAGE = 2  # invalid arguments, commit ids or files
    INVALID_REPORT = 3  # render, validate and gate refuse a report.json the validator rejects
    THRESHOLD_REACHED = 4  # gate only: the owner's --fail-on level was reached (ADR-0030)
