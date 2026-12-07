# Data model and report contract

Status: design, C1.3. These are type sketches; the real types land in `src/prscope/model/` in C3.1 and must match this file. All dataclasses are `@dataclass(frozen=True, slots=True)`: immutable values can be shared between stages without defensive copies, and slots keep 5,000-file graphs small. Collections inside them are tuples, sorted as stated, never lists, sets or dicts (HC4). Citations: `SPEC §n`, amendments `A<n>` ([SPEC_AMENDMENTS.md](../SPEC_AMENDMENTS.md)), hard constraints `HC<n>` (CLAUDE.md), resolution rules `IR §n` ([IMPORT_RESOLUTION.md](IMPORT_RESOLUTION.md)).

**Naming.** JSON keys, factor ids and policy names are `snake_case`, and enum values are `kebab-case`. Python enums are `StrEnum`, whose values are exactly the JSON strings.

## 1. Primitive values

```python
@dataclass(frozen=True, slots=True)
class RepoPath:
    value: str            # "src/app/api/users.py"
    @classmethod
    def parse(cls, raw: bytes | str, max_len: int) -> "RepoPath | None": ...
```
`RepoPath.parse` is the only constructor. It accepts a repo-relative POSIX path that:
- decodes as UTF-8 (git paths are bytes);
- is non-empty and at most `max_path_length` code points long;
- has no leading `/`, no `\`, no NUL or other C0 control character, no empty segment, and no `.` or `..` segment.

Anything else returns `None`, and the caller records `path-rejected` (SPEC §10.6, static-only 10). Paths are compared and sorted by their `str` value (code-point order). A path is never a format string and never touches the filesystem.

```python
@dataclass(frozen=True, slots=True)
class Sha:
    hex: str              # 40 (SHA-1) or 64 (SHA-256) lowercase hex chars
```
A `Sha` is built only from `^[0-9a-f]{40}$|^[0-9a-f]{64}$` (SPEC §10.5), after `rev-parse --verify <x>^{commit}` (static-only 7). Displays use the first 7 characters.

## 2. Changes

```python
class ChangeKind(StrEnum): ADDED="added"; MODIFIED="modified"; DELETED="deleted"; RENAMED="renamed"; TYPE_CHANGED="type-changed"
class Role(StrEnum):       SOURCE="source"; TEST="test"; OTHER="other"

@dataclass(frozen=True, slots=True)
class ChangedFile:
    path: RepoPath                # path at head; the old path for deletions
    old_path: RepoPath | None     # renames only
    kind: ChangeKind
    is_python: bool               # path or old_path ends in .py (SPEC §5 F1 filter)
    role: Role
    lines_added: int | None       # from --numstat; "-" (binary, or steered by attributes) is None with `numstat-unknown` (ADR-0002)
    lines_removed: int | None
```
- **Git status mapping.** `A`, `M`, `D` and `R` map as SPEC §5 F1 says. A copy (`C`) is `added`. A type change (`T`) is its own kind, so a file turning into a symlink is visible as such (A30).
- **Why a `role`.** It lets the explorer and the counts split source from tests without re-running the classifier.
- **Who decides `role`.** One pure function, `analysis.classify.role(path, policy)`, decides from the path and the `test_patterns` policy only (SPEC §5 F4), never from file contents:
  - `conftest.py` is `test`;
  - a non-`.py` file is `other`.
- **Order.** By `path`.

## 3. Diagnostics

```python
class Severity(StrEnum): INFO="info"; WARNING="warning"; ERROR="error"

@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str                 # from the closed list below
    severity: Severity
    path: RepoPath | None
    line: int | None
    detail: str               # fixed vocabulary per code, never analysed text
```
A diagnostic is a problem with the analysis, not with the PR. `detail` is chosen from a fixed per-code vocabulary or is a number. The one exception is `config-invalid`, whose detail is the TOML key path: untrusted, capped at 128 code points and escaped by every renderer (ADR-0010). It never contains source text or exception messages, because a `SyntaxError` message can quote the source (static-only 9). Order: `(path or "", line or 0, code, detail)`.

| Stage | Codes (severity) |
|---|---|
| context, git | `shallow-history` (error: merge-base not found), `ignored-status` (info), `path-rejected` (warning), `symlink-skipped` (info), `submodule-skipped` (info), `too-large` (warning), `too-many-files` (warning), `multiple-merge-bases` (info), `numstat-unknown` (info), `rename-limit-hit` (warning), `partial-clone` (error) |
| config | `config-invalid` (warning, detail = key path), `config-unreadable` (warning), `bad-root` (warning), `roots-suspect` (warning) (detail `no-internal-edges`, `nested-src` or `possibly-internal`; one per reason, no path). Config problems are listed first in Limitations and named in the summary line (ADR-0010) |
| parse | `syntax-error` (detail `SyntaxError`, `IndentationError` or `TabError`; line kept, text never), `null-bytes` (checked before parsing, so 3.11 and 3.12+ agree), `decode-error` (`UnicodeDecodeError`, `LookupError` for an unknown declared codec, or `SyntaxError` for a BOM that contradicts the declaration), `too-deep` (the parser's `RecursionError`, `MemoryError` or `OverflowError`, or `max_ast_depth`; for files deeper than CPython's ceiling the detail names that Python's exception, A16), `out-of-memory` (reserved; the parser's `MemoryError` is `too-deep`, C4.2), `too-many-imports` (all warning, detail = exception type or limit). A parser exception outside these is `internal-error` for that file only |
| resolve (IR §11) | `unresolved-internal`, `unresolved-relative` (detail `beyond-top`, `no-package` or `not-importable`), `ambiguous-module`, `other-project` (warning); `shadows-stdlib`, `shadowed-module`, `namespace-open`, `possibly-internal` (ADR-0015), `dynamic-import` (info). Reserved, defined in model/diagnostics.py and never emitted (C13.4): `not-importable`, `excluded-target`, `shadows-dependency` (info) |
| tests | `name-match-ambiguous` (info, ADR-0008) |
| pipeline | `limit-hit` (warning, detail = policy name; the score becomes a lower bound, ADR-0009), `internal-error` (error, the report is `incomplete`, A21) |

## 4. Parsing

`src/prscope/model/imports.py` (ADR-0020, which replaced the `Parsed | NotParsed` sketch).

```python
class ImportForm(StrEnum):    IMPORT="import"; FROM="from"; STAR="star"; DYNAMIC_LITERAL="dynamic-literal"
class ImportContext(StrEnum): TOP_LEVEL="top-level"; TYPE_CHECKING="type-checking"; GUARDED="guarded"; FUNCTION_LOCAL="function-local"; LAZY="lazy"   # LAZY: ADR-0024

@dataclass(frozen=True, slots=True)
class ImportRecord:
    form: ImportForm
    module: str | None            # dotted text after `import`/`from`; None only for a relative `from . import x` or `from . import *`
    names: tuple[str, ...]        # FROM only: imported names in source order; () for IMPORT, STAR, DYNAMIC_LITERAL
    level: int                    # 0 absolute, n leading dots
    line: int
    context: tuple[ImportContext, ...]  # one context from the extractor (ADR-0021); the model also accepts sorted, unique tags
    package: str | None = None    # relative DYNAMIC_LITERAL only: the literal `package=` anchor

@dataclass(frozen=True, slots=True)
class FileFlags:  dynamic_sites: tuple[int, ...] = (); is_effectively_empty: bool = False; bindings: tuple[str, ...] = ()
@dataclass(frozen=True, slots=True)
class ParseOutcome:  imports: tuple[ImportRecord, ...]; flags: FileFlags; diagnostics: tuple[Diagnostic, ...]; analysed: bool
```
- **What a record holds.** An `ImportRecord` is only what the syntax says (IR §4 step 1). Resolution comes later, so parsing stays independent of roots and configuration and can be cached by blob id across both snapshots (A6). For that reason the outcome holds no path, and its diagnostics have `path=None` until the outcome is bound to a file.
- **Basis.** `basis_of(form, context)` and `reasons_of(form, context)` give an edge's starting basis and reasons (IR §8). `(TOP_LEVEL,)` with a static form is `confirmed`; each tag adds its reason (`function-local` → `local`), and `DYNAMIC_LITERAL` adds `dynamic-literal`. The resolver may only add `ambiguous` or `attribute-or-submodule`.
- **Dynamic imports.** Literal calls become `DYNAMIC_LITERAL` records. `FileFlags.dynamic_sites` holds the lines of non-literal calls, and `has_unresolvable_dynamic_import` is true when there is one (IR §8).
- **Empty `__init__`.** `is_effectively_empty`: the body is empty or a docstring alone (comments are not in the tree). It is computed for every file, so the outcome stays independent of the path; readers use it for `__init__.py`. False whenever it is not known.
- **Bindings.** `bindings` holds the names the module binds at module scope (assignment, def, class or import target), including inside module-level blocks, sorted. The resolver reads them for `__init__.py` (IR §10, `attribute-or-submodule`). Names behind a star import are not seen.
- **Failure.** `analysed` is false exactly when the outcome holds one diagnostic from `PARSE_FAILURE_CODES`: the §3 parse row, plus `internal-error` when the parser itself fails on that blob (C4.5). Size and budget skips (`too-large`, `limit-hit`) are not outcomes. Such an outcome has no imports and default flags.
- **Order.** `imports` by `(line, module or "", form, names, level, package or "", context)`, which is total. `dynamic_sites` are ascending and unique.

## 5. Basis, edges and the graph

```python
class Basis(IntEnum):   # higher is stronger; JSON uses the names below
    NOT_ANALYSED = 0    # "not-analysed"
    HEURISTIC    = 1    # "heuristic"
    CONDITIONAL  = 2    # "conditional"
    CONFIRMED    = 3    # "confirmed"
class EdgeKind(StrEnum): IMPORT="import"; PACKAGE_INIT="package-init"
class Reason(StrEnum):   TYPE_CHECKING="type-checking"; GUARDED="guarded"; LOCAL="local"; LAZY="lazy"; AMBIGUOUS="ambiguous"; DYNAMIC_LITERAL="dynamic-literal"; ATTRIBUTE_OR_SUBMODULE="attribute-or-submodule"

@dataclass(frozen=True, slots=True)
class Edge:
    src: RepoPath; dst: RepoPath
    kind: EdgeKind
    basis: Basis                 # CONFIRMED or CONDITIONAL only
    reasons: tuple[Reason, ...]  # sorted, unique; () iff CONFIRMED
    lines: tuple[int, ...]       # sorted, unique source lines
```
- **Basis is ordered** so that "weakest" is `min()`. **A path is as strong as its weakest edge:** `basis(path) = min(e.basis for e in path)` (A4, honest-impact 3). No operation raises a basis. Merging statements into one edge (IR §4 step 6) takes the strongest *evidence* for that one edge and is not a path operation.
- **`HEURISTIC` never appears on an `Edge`.** Naming links live only in `TestImpact`, so they cannot be traversed (honest-impact 4).
- **`NOT_ANALYSED` belongs to nodes**, as `NodeInfo.status`. An unparsed file has no outgoing edges, and the report says so.
- The `kind` field is an addition to the brief's fields. It carries A5 package-init tagging.

```python
@dataclass(frozen=True, slots=True)
class NodeInfo:
    path: RepoPath; modules: tuple[str, ...]; role: Role; is_init: bool
    status: Literal["parsed", "not-analysed", "ghost"]
    flags: FileFlags = FileFlags()   # the parse's flags (dynamic sites, effectively empty, bindings); empty unless parsed

@dataclass(frozen=True, slots=True)
class DepGraph:
    nodes: tuple[NodeInfo, ...]                         # sorted by path
    forward: tuple[tuple[RepoPath, tuple[Edge, ...]], ...]   # by src; edges by dst
    reverse: tuple[tuple[RepoPath, tuple[Edge, ...]], ...]   # by dst; edges by src
```
`DepGraph` lives in `model/graph.py` and is built by `analysis/graph.py` (C5.4). Its methods are `edges_from`, `edges_to`, `imports_of`, `importers_of`, `fan_in` and `fan_out` (distinct files, optionally by edge kind), `components` (strongly connected components of more than one file, found iteratively) and `subgraph` (induced on a node set). These are path-keyed adjacency lists, as in SPEC §6, stored as sorted tuples. Stages that need lookups build a `dict` locally from these sorted tuples, so iteration order never leaks into output. Ghost nodes (SPEC §9) have `status="ghost"`.

## 6. Impact

```python
@dataclass(frozen=True, slots=True)
class Affected:
    path: RepoPath
    hops: int                       # ≥ 1; minimum over all followed paths
    why: tuple[RepoPath, ...]       # path[0] == self … path[-1] == a changed file
    why_edges: tuple[Edge, ...]     # the edge taken at each step of `why` (C6.2): gives the limiting edge and its notes
    why_basis: Basis                # the weakest edge on `why`, stored by the traversal
    basis: Basis                    # best path basis: max over followed paths of each path's weakest edge (ADR-0006)
    strongest_why: tuple[RepoPath, ...] | None   # set only when the strongest path is not `why`
    origins: tuple[RepoPath, ...]   # every changed file reachable from here, sorted
    package_init_only: bool         # every followed path uses a package-init edge (A5, ADR-0005)
    type_checking_only: bool        # every followed path uses an edge whose only reason is type-checking (ADR-0006)
```
- **Which path `why` shows.** Among the shortest paths, the one with the strongest basis, then the lexicographically smallest sequence. This is a refinement of SPEC §5 F3's tie-break. `basis` reports the strongest evidence for the node. It combines paths and upgrades none (ADR-0006). When a longer path is stronger, `strongest_why` shows it. `package_init_only` and `type_checking_only` nodes are listed but not scored (ADR-0009).
- **Derived from `why_edges`** (C6.2). `why_basis` is the weakest edge on `why`, stored by the traversal (C6.G: recomputing it per record made a 5,000-module chain quadratic; the oracles check it against the edges); `basis` is never weaker, and `strongest_why` is set exactly when it is stronger. `limiting_edge` is the first edge on `why` at `why_basis`, when that is below confirmed ("type-checking import at users.py:4"). `why_notes` are the sorted reasons on `why`, plus `package-init` when a step is a package-init edge. Between one importer and one imported file the step is the strongest followed edge, an `import` edge before a `package-init` edge of the same basis.
- **Who is excluded.** Changed files are never `Affected`. Test files are reported as `TestImpact`, not `Affected` (A3).
- **Origins and the split (C6.4).** The traversal starts from the changed Python files present at head and the ghosts of deleted, renamed-away and type-changed ones (ADR-0007); changed test files are origins too. `BlastRadius` holds `origins`, `affected` (source modules only), `test_dependents` (the test and test-support files reached, for the test mapping) and `changed`: one `ChangedDependency(path, depends_on)` per changed file that reaches other changed files, since it is never listed as affected.
- **Order.** By `(hops, path)` (SPEC §5 F3).

```python
class Relation(StrEnum): IMPORTS_CHANGED="imports-changed"; IMPORTS_AFFECTED="imports-affected"; NAME_MATCH="name-match"   # a changed conftest.py is a ConftestScope entry (C7.2)

@dataclass(frozen=True, slots=True)
class TestImpact:
    path: RepoPath                  # the test file
    relation: Relation
    basis: Basis                    # graph basis for imports-*; HEURISTIC for name-match
    subject: RepoPath               # imports-*: the changed module at the end of `why`; heuristics: the matched module, or the changed conftest.py
    via: RepoPath | None            # imports-affected: the next node on `why` (SPEC §5 F4 "via Y")
    hops: int | None                # imports-*: the test's blast-radius hops; None for heuristics (C7.1)
    why: tuple[RepoPath, ...]       # imports-*: the test's shortest path to `subject`; () for heuristics (C7.1)
```
- **Import relations come from the traversal (C7.1).** Each test or test-support file in `BlastRadius.test_dependents` gives one record: `imports-changed` at 1 hop, `imports-affected` beyond, with that record's `why`, hops and best path basis. A test reached only through a type-checking import is `conditional`. `subject` is the changed file its `why` ends at; the other changed files it reaches are in its blast-radius `origins`.
- **One entry per `(path, relation, subject)`.** A test that already depends on a changed module by import is never also listed as its name match: it appears once, with its import relation (C7.2).
- **Name match (C7.2, ADR-0008).** For each live changed source module `foo.py` other than an `__init__.py`: unchanged test files named `test_foo.py` or `foo_test.py` in the same project. Those whose directory, with test directory names such as `tests` removed, equals the module's package path are preferred. One mirrored candidate, or else one candidate for a stem no other source module of the project has, gives `name-match` (basis `heuristic`). Otherwise the candidates are one `AmbiguousNameMatch(subject, candidates)` entry and a `name-match-ambiguous` diagnostic, and no relation is claimed.

```python
@dataclass(frozen=True, slots=True)
class ConftestScope:                # A12: one entry per changed conftest.py
    conftest: RepoPath
    directory: str                  # "" at the repository root; pytest scopes the conftest to this subtree
    tests: tuple[RepoPath, ...]     # unchanged test files below it, sorted, the first max_conftest_tests
    count: int                      # all of them; a cut gives limit-hit (detail max_conftest_tests)

@dataclass(frozen=True, slots=True)
class Unmapped:                     # one row of no_importing_test (ADR-0008), the test-gap input
    path: RepoPath                  # a live changed source module no test reaches through only __init__ hops
    name_matches: tuple[RepoPath, ...]   # shown beside it; a name match never maps it

@dataclass(frozen=True, slots=True)
class TestMapping:
    relations: tuple[TestImpact, ...]; ambiguous: tuple[AmbiguousNameMatch, ...]; conftest: tuple[ConftestScope, ...]
    no_importing_test: tuple[Unmapped, ...]; no_related_test: tuple[RepoPath, ...]; diagnostics: tuple[Diagnostic, ...]
```
- **`no_related_test`** (informational): changed and affected source modules that no test file reaches through followed edges and no unambiguous name match names. For SPEC §2 it is exactly `admin.py` and `main.py`.
- **Order.** By `(path, relation, subject)`, with relations strongest first (`imports-changed`, `imports-affected`, `name-match`), not alphabetical.

```python
@dataclass(frozen=True, slots=True)
class Finding:
    code: str; severity: Literal["info", "notice"]
    subject: RepoPath
    evidence: tuple[tuple[str, str], ...]   # sorted (key, value) pairs from a fixed key vocabulary
```
A finding is a fact about the change, unlike a diagnostic, which is about the analysis. Order: `(code, subject)`, then evidence. Evidence values are fixed words or integers of at most 64 code points, except `module`, `package` and `target`, which are names and paths capped by `max_path_length`. The starting codes are:

| Code | Raised when | Evidence keys |
|---|---|---|
| `import-no-longer-resolves` | an import resolved internally at the merge-base and does not resolve internally at head, whatever the cause (ADR-0007). If the PR changed roots, the evidence adds `roots_changed` and the floor does not apply | `module`, `line`, `target`, `roots_changed` |
| `import-dropped-in-change` (info) | a changed file imported a repository file D at the merge-base and no longer does; following D's rename counts as kept | `module`, `target`, `roots_changed` |
| `config-changed-in-pr` | `[tool.prscope]` differs between merge-base and head (A7) | `keys` |
| `init-changed` | a changed `__init__.py` has source dependents (C6.4) | `dependents`, `package_init_only` (those reaching it only through package-init edges), `package` |
| `packaging-changed` | a file named like `pyproject.toml`, `setup.py`, `setup.cfg`, `MANIFEST.in`, `requirements*.txt` or `tox.ini` changed, at any depth (the roots may move; policy `packaging_files`) | `file` (the matching `packaging_files` pattern, such as `requirements*.txt`) |
| `parse-failed-in-change` | a changed Python file is not analysed at head; its dependents are still found, since their edges come from their own parses | `diagnostic`, `dependents` |
| `dynamic-import-in-change` | a changed Python file has imports with computed names (C6.4; RISK_MODEL's `dynamic_import_in_change`) | `line` (the first), `sites` |

## 7. Potential change impact (score)

```python
@dataclass(frozen=True, slots=True)
class RiskFactor:
    id: str            # policy factor id, e.g. "direct_reach" (RISK_MODEL.md §3)
    raw: int           # the factor's main count (direct, A, below, |C|, u, flag points); hub's fan-in is in `detail`
    normalised: int    # display only: num * 1000 // den (RISK_MODEL.md §2)
    weight: int        # the factor's maximum points; the six weights sum to 100
    points: int        # weight * num // den, from the exact fraction
    saturation: int    # the raw value at which the factor reaches full points (shown as its cap)
    reason: str        # fixed template id, e.g. "direct-reach"; renderers own the wording
    detail: tuple[tuple[str, str], ...]   # sorted inputs for the reason string (N, conditional count, …)
    subjects: tuple[str, ...]  # the hub module, the untested modules, or the flags present (C7.4); paths are escaped by each renderer
    num: int; den: int         # the exact fraction (C7.5); points == weight * num // den and normalised == num * 1000 // den are checked; shown by `prscope explain-risk`, not written to report.json

@dataclass(frozen=True, slots=True)
class Floor:  id: str; applied: bool; minimum: int; minimum_level: str   # ids: analysis-truncated, import-no-longer-resolves (ADR-0009); applied only when a source module changed

@dataclass(frozen=True, slots=True)
class Risk:   score: int; level: Literal["low", "medium", "high"]; pre_floor: int; factors: tuple[RiskFactor, ...]; floors: tuple[Floor, ...]
              lower_bound: bool                                    # analysis-truncated applied
              note: Literal["no-python-source-change"] | None      # RISK_MODEL §2: nothing scored (C7.4)
```
- **Raw values first (C7.3).** `analysis/risk.py` `measure(RiskInputs, DepGraph) -> RawFactors` computes the six raw values before any weight: each `RawFactor(id, raw, inputs, subjects)` carries the integer counts it came from (`direct`, `conditional`, `package_init_only`, `type_checking_only`; `affected`, `population`, `denominator`, `through_package_init`, `package_init_only`, `type_checking_only`; `also_changed`, `below`, `fan_in`, `others`, `population`; `changed`, `deleted`, `renamed`; `untested`, `live`; one entry per flag present with its points) and its subjects (the hub module, the untested modules, the flags in RISK_MODEL §3.6 order). `RiskInputs` is the report so far: changes, blast radius, test mapping, findings, the merge-base source population (ghosts included) and the actively changed `__init__` files (ADR-0016). C7.4 turns them into `RiskFactor`s.
- **Integers only.** There are no floats anywhere in the report, which removes any question of float formatting differences between Python builds (HC4). The class name `Risk` is internal. Every output calls it "potential change impact" (A15).
- **The arithmetic** (saturation, floors) is in RISK_MODEL.md (C1.4), and the values are in §10.
- **Order.** `factors` follow the policy's factor order, which is fixed (SPEC §5 F5 table order). `floors` are ordered by `id`.

## 8. The report (`report.json`, schema 1.1)

```text
{
  "schema_version": "1.1",
  "status": "complete" | "incomplete",                          (A21)
  "tool": { "name": "prscope", "version": str, "python": "3.13.x", "git": str }, (A16, ADR-0001)
  "pull_request": { "repository": str?, "number": int?,
                    "base": sha, "head": sha, "merge_base": sha?, "behind_base": int? },   (null: no shared history)
  "config": { "source": "merge-base:pyproject.toml" | "defaults" | "cli",   (cli: local `--config FILE`, never its path)
              "changed_in_pr": bool, "changed_keys": [str],
              "roots": [str], "projects": [str] },          (pre-mortem 1: shown in the footer)
  "stats": { "python_files": int, "parsed": int, "not_analysed": int,
             "diagnostics_by_code": {code: int}, "python_source_changed": bool,
             "modules": int, "edges_by_basis": {basis: int}, "unresolved_imports": int, "cycles": int,
             "edges": int, "changed_python": int, "changed_other": int,
             "direct": int, "transitive": int, "package_init_only": int,
             "related_tests": int, "no_importing_test": int, "no_related_test": int },
  "changed":   [ChangedFile],     "affected": [Affected],     (with why_basis; why_edges stay in graph)
  "changed_dependencies": [ { "path", "depends_on": [path] } ],   (C6.4)
  "tests":     [TestImpact],      "no_related_test": [path],   (ADR-0008)
  "no_importing_test": [ { "path", "name_matches": [path] } ],    (C7.2: the test-gap input)
  "ambiguous_name_matches": [ { "subject", "candidates": [path] } ],
  "conftest_scopes": [ { "conftest", "directory", "tests": [path], "count" } ],   (A12)
  "findings":  [Finding],         "risk": Risk | null,
  "graph": { "nodes": [NodeInfo], "edges": [[src_index, dst_index, kind, basis, reasons, lines, line_count]], "truncated": bool },  (ADR-0011)
  "limitations": [ { "code": str, "count": int } ],
  "diagnostics": [Diagnostic]
}
```
- **As built (skeleton 0.6, C7).** `tests` holds `TestImpact` records (`path`, `relation`, `basis`, `subject`, `via`, `hops`, `why`); `risk` holds `score`, `level`, `pre_floor`, `lower_bound`, `note`, the six `factors` in RISK_MODEL §3 order (`id`, `raw`, `normalised`, `weight`, `points`, `saturation`, `reason`, `detail` as an object of strings, `subjects`) and both `floors` by id (`id`, `applied`, `minimum`, `minimum_level`). Edge reasons may include `lazy` (ADR-0024). `risk` is null exactly when `status` is `incomplete`: base and head share no history, or the analysis stopped on an internal error (A21).
- **Configuration as built (0.7, C7.5).** `config.roots` are the head layout's shared roots, `.` last; `changed_keys` are the `[tool.prscope]` keys whose values differ between the merge-base and head (`risk.*` one level deep), or `tool.prscope` when one side cannot be read; `config-changed-in-pr` carries their count as `keys`. Configurable keys: `source_roots`, `projects`, `test_patterns`, `exclude`, `max_file_bytes`, `max_conftest_tests` and `[tool.prscope.risk]` (`weights`, `direct_saturation`, `reach_min_denominator`, `reach_saturation_percent`, `breadth_saturation`, `test_gap_saturation`, `flag_points`). Anything else, including the fixed followed bases and level thresholds, is `config-invalid`.
- **Bounded path lists (ADR-0028, C8.1).** In affected and test records, `why`, `strongest_why` and `origins` hold at most 32 entries (a schema constant). A longer path keeps its first and last 16 nodes; `hops` and the new `strongest_hops` give the full lengths, `origin_count` gives the total of origins, and `limiting_edge` names the weakest edge of `why` when it is weaker than confirmed. The canonical writer also enforces a whole-report byte budget, with records in (hops, path) order and `limit-hit` when it cuts.
- **Schema 1.1 as built (C8.1, C8.3).** The field table in `model/report_schema.py` is the contract; `src/prscope/reporting/report.schema.json` is generated from it (`tools/report_schema.py`, drift-checked). Beyond the outline above: `pull_request.repository` and `number` (from the workflow; null in local runs); `status` is `complete` when a merge-base was found and the analysis finished, and `incomplete` otherwise (A21); `limitations` are `{code, count}`; affected records gain `limiting_edge`, `strongest_hops` and `origin_count`; `changed_dependencies[].depends_on_count`, `no_importing_test[].name_match_count`, `ambiguous_name_matches[].candidate_count`, factor `subject_count`, and graph nodes `module_count` and `dynamic_site_count` give totals beside lists capped at 32; `truncation` maps each list the writer cut to its true total (ADR-0029). Schema 1.1 (C8.3, before any release of 1.0) adds `affected[].why_notes`: the sorted reasons on the why-path's edges and `package-init` when it passes a package `__init__`, so renderers that read only report.json can name a conditional basis. `reporting/validate.py` checks a report against the table and the cross-field rules (`SCHEMA_GAPS`); `prscope validate FILE` exposes it.
- **No title.** `pull_request.title` is never carried (A25, accepted in ADR-0011).
- **`risk` is `null`** only when `status` is `incomplete`. A PR with no Python source change carries a zero score, and the renderers print "No Python source module changed; no impact was scored" in place of the factor table (RISK_MODEL.md §2).
- **`limitations`** always contains `static-only`, `dynamic-not-traced`, `python-version` (ADR-0001), `merge-base-only` (ADR-0003; its count is `pull_request.behind_base`) and `unsupported-imports` (IR §10), plus one entry per diagnostic code present, with its count (SPEC §5 F6 item 9, HC3). The renderers own the sentences, so the report carries no prose.
- **`graph`** is the subgraph around the change, capped by policy (§10). `truncated` says whether the cap cut it.

**Untrusted strings.** Every untrusted string comes from the repository or the event, is length-capped and is escaped by each renderer (A14). The validator rejects a report that breaks any cap.

| Field | Source | Cap |
|---|---|---|
| any `path`, `why[]`, `strongest_why[]`, `subject`, `via`, `no_related_test[]` | repository tree | `max_path_length` (1,024 code points) |
| `NodeInfo.modules[]`, evidence `module` | derived from paths | 1,024 |
| `pull_request.repository` | `GITHUB_REPOSITORY` | 140, must match `^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$` |
| `config.changed_keys[]` | configuration TOML keys | 128 each, at most 64 |
| evidence values other than `module`, `package` and `target` | fixed vocabularies or integers | 64 |

All caps count Unicode code points (ADR-0011). Everything else is an enum, an integer, a SHA or a version string that PRScope generated. **Every list's order** is given in §2–§7, with these additions: `no_related_test` by path, `graph.nodes` by path, `graph.edges` by `(src, dst, kind)`, endpoints by index into `graph.nodes`, `lines` capped at `max_lines_per_edge`, `limitations` by `code`, and `changed_keys` sorted. The canonical JSON writer (`reporting/report_json.py`) uses `sort_keys=True`, `ensure_ascii=False`, `indent=2`, `allow_nan=False`, LF and a final newline (HC4); ADR-0029 kept the indent over compact separators so goldens stay reviewable, and measures the byte budget on these exact bytes. These options were checked with context7 `/python/cpython`, `json.dumps`.

## 9. Schema versions

`schema_version` is `MAJOR.MINOR`.
- **Compatible (minor).** Adding an optional field, or adding a value to an enum that renderers treat as "other". An older reader cannot validate the new fields, because validation is strict and rejects unknown fields (actions-security 3). So a minor bump still requires readers of that minor version or newer.
- **Breaking (major).** Removing or renaming a field, changing a type or meaning, tightening a cap, or changing an ordering rule.
- **Readers today.** The schema's `schema_version` enum is exactly `"1.1"`, so a report of any other version is invalid. `prscope publish-run` treats it as no valid artifact and posts the trusted "no analysis" notice (ADR-0017); `prscope publish`, `render`, `validate` and `gate` exit 3. Both actions are normally pinned to the same SHA, so this happens only when a user pins them apart.
- **Explorer.** It embeds the JSON produced by the same build, so the versions match. Opened with a report of another version, it shows no data and says: "It was written with report format X.Y. This page reads format 1.x, so it shows nothing rather than guess. Open the report with the explorer from a newer PRScope, or read the pull request comment, which shows the latest run that finished." (`web/src/explorer/PageState.svelte`).
- **Site demo.** It is regenerated from a fresh report on every site build (C11).

## 10. The policy table

Every limit and weight of the analysis and the renderers lives in `prscope/model/policy.py` (honest-impact 9), with three exceptions: the report's schema constants in `model/report_schema.py` (`PATH_LIST_CAP` 32 and the string caps, ADR-0028, ADR-0029), `MAX_CHANGED_KEYS` 64 in `model/report.py`, and the explorer's aggregation threshold in `web/src/plot/layout.ts`.
- **Overrides.** "Configurable" values can be overridden from `[tool.prscope]` in the configuration snapshot (A7). Each override is type- and range-checked, and an invalid one falls back to the default with `config-invalid` (SPEC §5 F5).
- **Fixed values** change only through an ADR.
- **Owner.** The decision named in the last column owns each value, and C1.6 confirms or changes the defaults.

| Name | Default | Controls | Why this value | Owner |
|---|---|---|---|---|
| `max_file_bytes` | 1,000,000 (configurable) | larger blobs get `too-large` and are not read | SPEC §5 F2; checked from the `ls-tree -l` size before any read | D9, A24 |
| `max_files` | 20,000 Python files per snapshot | beyond this, files are dropped in ADR-0007 order (changed, then present at the merge-base, then added; each by path) with `too-many-files` | 4× the 5,000-module budget, and bounds memory | D7, D9, A24 |
| `max_total_parse_bytes` | 200,000,000 per snapshot, in ADR-0007 order | stops parsing; the rest is `not-analysed` with `limit-hit` | a hostile PR full of 1 MB files | D7, D9, A24 |
| `max_imports_per_file` | 5,000 | `too-many-imports`; the file is `not-analysed` | real files have under 200 | D9, A24 |
| `max_ast_depth` | 1,000 (checked iteratively, module = depth 0) | `too-deep` with detail `max_ast_depth` | a long `+` chain of a few hundred terms stays analysed; below CPython's own ceiling on every supported version and call depth (3.11 about 2,985 from a shallow stack, less from a deep one), so the verdict does not depend on where the parse runs | ADR-0022 |
| `max_path_length` | 1,024 code points | `path-rejected` | longer than any real path; bounds every table cell | D11 |
| `git_timeout_seconds` | 60 per git call | the git runner kills the call; the analysis is `incomplete` | `cat-file --batch` on 5,000 blobs takes seconds | D2 |
| `git_batch_seconds` | 600 (fixed) | the whole life of one snapshot's `cat-file --batch` reader; each read also gets at most `git_timeout_seconds` | a 5,000-module snapshot reads in seconds; a stalled git cannot hold the job | ADR-0019 |
| `git_error_excerpt_chars` | 200 (fixed) | characters of git's first stderr line kept, as printable ASCII, in a git error; stderr is never echoed raw | enough to tell errors apart, too short to carry a file | ADR-0018 |
| `max_revision_length` | 256 (fixed) | longer revision names are refused before git runs | longer than any real ref name or `name~n^{commit}` | ADR-0018 |
| `rename_similarity` | 50% (fixed) | `-M50%` | git's default, the value SPEC §5 F1 names | D3 |
| `rename_limit` | 1,000 (fixed) | `-l1000`; a hit gives `rename-limit-hit` | git's documented default, made explicit so user config cannot change results | D3 |
| `roots_suspect_min_modules` | 20 | when `roots-suspect` can fire | below this, 0 internal edges is plausible | D4 |
| `max_config_bytes` | 262,144 | larger `pyproject.toml` gives `config-unreadable` | tomllib docs recommend limiting untrusted input | D10 |
| `test_patterns` | `test_*.py`, `*_test.py`, `tests.py`, `tests/**`, `test/**`; `conftest.py` is support (configurable) | `Role.TEST` | SPEC §5 F4; `tests.py` is Django's startapp layout (A34) | D8, ADR-0025 |
| `exclude` | `.git`, `.venv`, `venv`, `env`, `.tox`, `.nox`, `build`, `dist`, `node_modules`, `__pycache__`, `*.egg-info`, plus configured globs | not indexed, not parsed | SPEC §5 F2 | D4 |
| `follow_bases` | `confirmed`, `conditional` (fixed) | which edges blast radius traverses | heuristic links are never traversed (honest-impact 4); `conditional` is real code | D6 |
| `max_hops` | none (fixed) | traversal depth | a cap would hide real dependents; the list caps below bound the output | D6 |
| weights | direct_reach 25, transitive_reach 20, hub_position 15, change_breadth 10, test_gap 15, structural_flags 15 (configurable, must sum to 100) | points per factor | RISK_MODEL.md §3, §6 | D9 |
| `direct_saturation` | 32 (configurable) | direct reach saturates at 6 log steps | a reviewer cannot check more by hand | D9 |
| `reach_min_denominator`, `reach_saturation_percent` | 40, 25 (configurable) | transitive reach share | tiny repositories don't saturate; a quarter of the repository is full reach | D9 |
| `breadth_saturation` | 16 (configurable) | change breadth saturates at 5 log steps | mechanical sweeps don't dominate | D9 |
| `test_gap_saturation` | 3 (configurable) | test gap saturates | matches SPEC §5 F5's untested cap of 3 × 5 | D9 |
| `flag_points` | `import_no_longer_resolves` 8, `init_changed_with_dependents` 5, `init_changed_active` 8, `packaging_changed` 4, `parse_failed_in_change` 5, `dynamic_import_in_change` 3; total capped at 15 (configurable) | structural flags | RISK_MODEL.md §3.6 | D9 |
| level thresholds | medium ≥ 30, high ≥ 60 (fixed; `medium_at`, `high_at`) | level | SPEC §5 F5: fixed | D9 |
| `flag_saturation` | 15 (fixed) | structural flags reach full points at this many flag points | RISK_MODEL §3: `min(15, Σ)/15` | D9 |
| `floor_minimum` | 30 (fixed) | the minimum of each applied floor | RISK_MODEL §4 | D9 |
| floor `import-no-longer-resolves` | at least 30, medium (fixed) | applies when any import no longer resolves, except findings caused by roots changed in the PR | the clearest potential impact we can see; RISK_MODEL.md §4 | D9 |
| floor `analysis-truncated` | at least 30, medium (fixed) | applies when a limit dropped or skipped nodes, or a changed file lies under a strongly matched `possibly-internal` directory (ADR-0015); the score is then a lower bound | no confident LOW from a cut analysis | D9 |
| `comment_byte_budget` | 60,000 UTF-8 bytes | the truncation in SPEC §5 F6 | bytes are never fewer than characters; GitHub's 65,536 is not in its docs and is not verified (C13.2) | D11 |
| `max_lines_per_edge` | 20 | lines kept per edge in report.json (plus `line_count`) | bounds report size at the graph caps | D11 |
| `max_report_list` | 5,000 (fixed) | every other top-level list of report.json; a cut is recorded in `truncation` with the true total and a `limit-hit` naming the list | ADR-0029 | D11 |
| `max_report_bytes`, `max_report_read_bytes` | 16,000,000 and 20,000,000 bytes (fixed) | the writer's budget on its exact bytes, cutting the graph whole and then lists in ADR-0029's order by binary search; what a reader accepts, before parsing | ADR-0029 | D11 |
| `max_report_affected`, `max_report_tests`, `max_report_diagnostics` | 5,000, 5,000, 2,000 | list lengths in report.json; beyond them a `limit-hit` diagnostic. The score is computed before the caps, from every record, so a cap does not make it a lower bound (C7.4) | the worst-case report size is computed from these (ADR-0011) | D11 |
| `max_conftest_tests` | 200 per changed `conftest.py` (configurable 1–1,000, ADR-0029) | test files listed in one `ConftestScope` entry (A12) | a large suite would otherwise drown the test section | D8 |
| `possibly_internal_min_count`, `possibly_internal_min_percent` | 20, 10 | when strong matches (directories with `.py` files, in either snapshot) raise `roots-suspect`; requires at least 1 match, integer percent (ADR-0015) | a few look-alikes are normal; many mean wrong roots | D4 |
| `max_possibly_internal_candidates` | 20 (fixed) | candidate paths kept on one `possibly-internal` diagnostic, sorted; the match count gives the total | ADR-0015's cap | D4 |
| `summary_byte_budget` | 1,000,000 bytes | job summary truncation | checked: "each step is restricted to a maximum size of 1MiB" (workflow commands page) | D12 |
| `max_items_inline` | 10 (fixed) | rows before `<details>` | SPEC §5 F6 | D11 |
| `max_items_listed` | 500 per list | rows inside `<details>`; then "… and N more (see the full report)" | keeps worst cases under the byte budget | D11 |
| `max_path_display` | 120 code points (fixed) | paths shown in the comment keep their start and end around … ; report.json keeps them whole | a table cell stays readable; C8.2 | D11 |
| `mermaid_node_cap` | 25 | the optional mini-graph in the comment; omitted above it | readable in a comment column; safe-to-cut item 4 | D13 |
| `report_graph_node_cap` | 2,000 nodes, 10,000 edges | `graph` in report.json; `truncated` set | bounds the artifact and the explorer | D11 |
| `explorer_aggregate_above` | 300 nodes (`maxMarks` in `web/src/plot/layout.ts`, not in policy.py) | the explorer aggregates packages hierarchically above this | readable plot at laptop size | D14, ADR-0014 |
| `artifact_max_bytes` | 25,000,000 bytes compressed, at most 4 entries; `report.json` decompressed ≤ 20,000,000 bytes, streamed | the publish job rejects larger or extra files and never trusts declared sizes | report plus explorer at the caps above, with margin | D12 |
| `max_pr_files` | 3,000 (fixed) | a PR file list that reaches it gets only the protected-paths notice | GitHub returns at most 3,000 files for a PR (REST pulls page), so a full list cannot show the protected paths are untouched | ADR-0017 |
| `max_event_bytes` | 10,000,000 bytes (fixed) | bytes of `GITHUB_EVENT_PATH` read by the publish job | bounds an untrusted input | ADR-0017 |
| `max_write_wait_seconds` | 10 (fixed) | longest wait before a comment-write retry; a longer wait gives up | an older run never writes after a newer one | ADR-0060 |
| `packaging_files` | `MANIFEST.in`, `pyproject.toml`, `requirements*.txt`, `setup.cfg`, `setup.py`, `tox.ini` (fixed) | file names whose change gives `packaging-changed` | the roots or dependencies may move | §6 |
| `support_names` | `conftest.py` (fixed) | test-support files: role `test`, never source | SPEC §5 F4, A3 | D8 |

## 11. Worked example

**Repository** (SPEC §2 plus one import). `pyproject.toml` at the merge-base has `[tool.prscope] source_roots = ["src"]`.
```text
src/auth.py            (no internal imports)
src/users.py           from auth import verify_token
src/payments.py        from auth import require_login
src/admin.py           import auth                  (line 1)
                       import notifications         (line 2)
src/notifications.py   import smtplib
src/main.py            from users import get_user
tests/test_auth.py     from auth import verify_token
tests/test_users.py    from users import get_user
tests/test_payments.py from payments import charge
```
**Pull request:** it modifies `src/auth.py` (+80 / −40) and deletes `src/notifications.py` (25 lines). The SHAs and line counts are illustrative; the `worked-example` fixture checks every other value up to the blast radius (`tests/integration/test_worked_example.py`, C6.5): merge-base `9a8b7c6d…` (`9a8b7c6`), head `5d6e7f80…` (`5d6e7f8`), event base `1a2b3c4d…`.

| Stage | Value |
|---|---|
| context | `Sha` ×3 validated; `merge_base = 9a8b7c6…`; config from `merge-base:pyproject.toml`, roots `["src", "."]`, `changed_in_pr = false` |
| changes | `ChangedFile(src/auth.py, None, modified, py, source, 80, 40)`, `ChangedFile(src/notifications.py, None, deleted, py, source, 0, 25)` |
| snapshots | head: 8 `.py` blobs + `pyproject.toml`; merge-base: the same plus `src/notifications.py`. No symlinks, nothing oversize |
| parse | head: 8 analysed `ParseOutcome`s. Merge-base: only the 2 changed files are parsed (ADR-0007), through the same blob-keyed cache; nothing else is read there. `admin.py` gives `ImportRecord(import, "auth", (), 0, 1, ())` and `ImportRecord(import, "notifications", (), 0, 2, ())` |
| index | head names under `src`: `admin auth main payments users`; under `.`: `src.*`, `tests.*`. Ghost: `notifications → src/notifications.py` (from the merge-base) |
| resolve | `admin:2 notifications`: not in the head index, but a ghost, so internal. `smtplib`: standard library (base file only). Everything else as in SPEC §2 |
| graph (head + ghost) | `admin→auth`, `admin→notifications(ghost)`, `main→users`, `payments→auth`, `users→auth`, `tests/test_auth→auth`, `tests/test_payments→payments`, `tests/test_users→users`. All `import`, `confirmed`. 8 edges |
| merge-base data (ADR-0007) | merge-base versions of the 2 changed files are parsed. `auth.py` dropped no imports, and `notifications.py` is deleted. `admin` still imports `notifications`, which resolved at the merge-base and not at head |
| blast radius | seeds `auth`, `notifications` (hops 0). Hop 1: `admin` (from both), `payments`, `users`, `tests/test_auth`. Hop 2: `main`, `tests/test_payments`, `tests/test_users` |
| affected | `admin` (1, why `[admin, auth]`, the tie-break picks `auth` over `notifications`, origins `[auth, notifications]`), `payments` (1), `users` (1), `main` (2, why `[main, users, auth]`). All `confirmed`, none package-init-only |
| test impact | `test_auth` imports-changed `auth` (it imports `auth`, so no name match is listed for it, §6); `test_payments` imports-affected `auth` via `payments`; `test_users` imports-affected `auth` via `users` |
| untested (ADR-0008) | `no_importing_test`: changed live source modules no test imports: none (`test_auth` imports `auth`) = 0. `no_related_test` (information): changed and affected modules with no related test: `admin`, `main` = 2. The deleted module is not counted |
| findings | `import-no-longer-resolves` on `src/admin.py` (`line` 2, `module` notifications, `target` src/notifications.py) |
| score (RISK_MODEL.md) | N = 6 (the union of merge-base source nodes and ghosts). Direct reach 3 → 2/6 steps → 8; transitive reach A = 4, D = 40 → 16/40 → 8; hub position: `auth` has fan-in 3, above all 5 others → 15; change breadth 2 → 2/5 → 4; test gap 0 (`auth` is imported by `test_auth`; the deleted module is not counted) → 0; flags: no-longer-resolves 8 → 8. **Sum 43 → medium**. The floor holds and changes nothing |

**`report.json` fragment.** Verbatim values from `tests/golden/worked-example/report.json`; the golden's commit ids and line counts are the fixture's, not the illustrative ones above. The file is two-space-indented canonical JSON (§8); it is shortened here: one record per line, and only the first affected record.
```json
{
  "schema_version": "1.1", "status": "complete",
  "stats": {"changed_other": 0, "changed_python": 2, "cycles": 0, "diagnostics_by_code": {}, "direct": 3, "edges": 8, "edges_by_basis": {"conditional": 0, "confirmed": 8}, "modules": 8, "no_importing_test": 0, "no_related_test": 2, "not_analysed": 0, "package_init_only": 0, "parsed": 8, "python_files": 8, "python_source_changed": true, "related_tests": 3, "transitive": 1, "unresolved_imports": 0},
  "affected": [ {"basis": "confirmed", "hops": 1, "limiting_edge": null, "origin_count": 2, "origins": ["src/auth.py", "src/notifications.py"], "package_init_only": false, "path": "src/admin.py", "strongest_hops": null, "strongest_why": null, "type_checking_only": false, "why": ["src/admin.py", "src/auth.py"], "why_basis": "confirmed", "why_notes": []}, … ],
  "findings": [{"code": "import-no-longer-resolves", "evidence": [["line", "2"], ["module", "notifications"], ["target", "src/notifications.py"]], "severity": "notice", "subject": "src/admin.py"}],
  "risk": { "level": "medium", "lower_bound": false, "note": null, "pre_floor": 43, "score": 43,
    "factors": [
      {"detail": {"conditional": "0", "direct": "3", "package_init_only": "0", "type_checking_only": "0"}, "id": "direct_reach", "normalised": 333, "points": 8, "raw": 3, "reason": "direct-reach", "saturation": 32, "subject_count": 0, "subjects": [], "weight": 25},
      {"detail": {"affected": "4", "denominator": "40", "package_init_only": "0", "population": "6", "through_package_init": "0", "type_checking_only": "0"}, "id": "transitive_reach", "normalised": 400, "points": 8, "raw": 4, "reason": "transitive-reach", "saturation": 10, "subject_count": 0, "subjects": [], "weight": 20},
      {"detail": {"also_changed": "0", "below": "5", "fan_in": "3", "others": "5", "population": "6"}, "id": "hub_position", "normalised": 1000, "points": 15, "raw": 5, "reason": "hub-position", "saturation": 5, "subject_count": 1, "subjects": ["src/auth.py"], "weight": 15},
      {"detail": {"changed": "2", "deleted": "1", "renamed": "0"}, "id": "change_breadth", "normalised": 400, "points": 4, "raw": 2, "reason": "change-breadth", "saturation": 16, "subject_count": 0, "subjects": [], "weight": 10},
      {"detail": {"live": "1", "untested": "0"}, "id": "test_gap", "normalised": 0, "points": 0, "raw": 0, "reason": "test-gap", "saturation": 3, "subject_count": 0, "subjects": [], "weight": 15},
      {"detail": {"import_no_longer_resolves": "8"}, "id": "structural_flags", "normalised": 533, "points": 8, "raw": 8, "reason": "structural-flags", "saturation": 15, "subject_count": 1, "subjects": ["import_no_longer_resolves"], "weight": 15}
    ],
    "floors": [
      {"applied": false, "id": "analysis-truncated", "minimum": 30, "minimum_level": "medium"},
      {"applied": true, "id": "import-no-longer-resolves", "minimum": 30, "minimum_level": "medium"}
    ] },
  "limitations": [{"code": "dynamic-not-traced", "count": 1}, {"code": "merge-base-only", "count": 0}, {"code": "python-version", "count": 1}, {"code": "static-only", "count": 1}, {"code": "unsupported-imports", "count": 1}]
}
```

**First screen of the comment.** Verbatim from `tests/golden/worked-example/comment.md`. The renderer produces it from the report only. The wording follows A15, and every path goes through the Markdown escaper (A14).
```markdown
<!-- PRSCOPE_REPORT -->
**Potential change impact: 43/100 · MEDIUM** · head <code>ca32d66</code>

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 2 Python | 3 | 1 | 3 | 1 |

### Findings (1)

- <code>src/admin&#46;py</code> imports <code>notifications</code> (line 2), which reached <code>src/notifications&#46;py</code> at the merge-base and no longer resolves.

### Changed files (2)

- <code>src/auth&#46;py</code> · modified · +4 −0
- <code>src/notifications&#46;py</code> · deleted · +0 −1

### Directly affected (3)

- <code>src/admin&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/payments&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/users&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
```
