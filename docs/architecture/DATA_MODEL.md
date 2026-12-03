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
- is non-empty and at most `max_path_length` characters long;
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
    lines_added: int              # from --numstat; binary "-" counts as 0
    lines_removed: int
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
A diagnostic is a problem with the analysis, not with the PR. `detail` is chosen from a fixed per-code vocabulary or is a number. It never contains source text or exception messages, because a `SyntaxError` message can quote the source (static-only 9). Order: `(path or "", line or 0, code, detail)`.

| Stage | Codes (severity) |
|---|---|
| context, git | `shallow-history` (error: merge-base not found), `ignored-status` (info), `path-rejected` (warning), `symlink-skipped` (info), `submodule-skipped` (info), `too-large` (warning), `too-many-files` (warning) |
| config | `config-invalid` (warning, detail = key), `config-unreadable` (warning), `bad-root` (warning) |
| parse | `syntax-error`, `null-bytes`, `decode-error`, `too-deep` (RecursionError or depth cap), `out-of-memory`, `too-many-imports` (all warning, detail = exception type or limit) |
| resolve (IR §11) | `unresolved-internal`, `unresolved-relative` (detail `beyond-top`, `no-package` or `not-importable`), `ambiguous-module`, `other-project` (warning); `shadows-stdlib`, `shadows-dependency`, `shadowed-module`, `namespace-open`, `not-importable`, `excluded-target`, `dynamic-import` (info) |
| pipeline | `limit-hit` (warning, detail = policy name), `internal-error` (error, the report is `incomplete`, A21) |

## 4. Parsing

```python
class ImportForm(StrEnum):  IMPORT="import"; FROM="from"; DYNAMIC="dynamic"
class ContextTag(StrEnum):  TYPE_CHECKING="type-checking"; GUARDED="guarded"; BRANCH="branch"; LOCAL="local"

@dataclass(frozen=True, slots=True)
class ImportRecord:
    form: ImportForm
    module: str | None            # dotted text after `import`/`from`; None for `from . import x`
    names: tuple[str, ...]        # imported names in source order; ("*",) for star; () for `import a.b`
    level: int                    # 0 absolute, n leading dots
    line: int
    context: tuple[ContextTag, ...]   # sorted, unique; () means top level, class body or `with`

@dataclass(frozen=True, slots=True)
class Parsed:     path: RepoPath; blob: Sha; imports: tuple[ImportRecord, ...]; dynamic_sites: tuple[int, ...]
@dataclass(frozen=True, slots=True)
class NotParsed:  path: RepoPath; blob: Sha; diagnostic: Diagnostic
ParseOutcome = Parsed | NotParsed
```
- **What a record holds.** An `ImportRecord` is only what the syntax says (IR §4 step 1). Resolution and basis come later, so parsing stays independent of roots and configuration and can be cached by blob id across both snapshots (A6).
- **Literal dynamic imports** become `DYNAMIC` records. `dynamic_sites` holds the lines of non-literal calls (IR §8).
- **Order.** `imports` by `(line, form, module, names)`, and `dynamic_sites` ascending.

## 5. Basis, edges and the graph

```python
class Basis(IntEnum):   # higher is stronger; JSON uses the names below
    NOT_ANALYSED = 0    # "not-analysed"
    HEURISTIC    = 1    # "heuristic"
    CONDITIONAL  = 2    # "conditional"
    CONFIRMED    = 3    # "confirmed"
class EdgeKind(StrEnum): IMPORT="import"; PACKAGE_INIT="package-init"
class Reason(StrEnum):   TYPE_CHECKING="type-checking"; GUARDED="guarded"; BRANCH="branch"; LOCAL="local"; AMBIGUOUS="ambiguous"; DYNAMIC_LITERAL="dynamic-literal"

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

@dataclass(frozen=True, slots=True)
class DepGraph:
    nodes: tuple[NodeInfo, ...]                         # sorted by path
    forward: tuple[tuple[RepoPath, tuple[Edge, ...]], ...]   # by src; edges by dst
    reverse: tuple[tuple[RepoPath, tuple[Edge, ...]], ...]   # by dst; edges by src
```
These are path-keyed adjacency lists, as in SPEC §6, stored as sorted tuples. Stages that need lookups build a `dict` locally from these sorted tuples, so iteration order never leaks into output. Ghost nodes (SPEC §9) have `status="ghost"`.

## 6. Impact

```python
@dataclass(frozen=True, slots=True)
class Affected:
    path: RepoPath
    hops: int                       # ≥ 1; minimum over all followed paths
    why: tuple[RepoPath, ...]       # path[0] == self … path[-1] == a changed file
    basis: Basis                    # weakest edge on `why`
    origins: tuple[RepoPath, ...]   # every changed file reachable from here, sorted
    package_init_only: bool         # every followed path uses a package-init edge (A5)
```
- **Which path `why` shows.** Among the shortest paths, the one with the strongest basis, then the lexicographically smallest sequence. This is a refinement of SPEC §5 F3's tie-break. Taking the shortest path rather than the strongest one makes the weaker claim when a longer path would be confirmed (honest-impact 5).
- **Who is excluded.** Changed files are never `Affected`. Test files are reported as `TestImpact`, not `Affected` (A3).
- **Order.** By `(hops, path)` (SPEC §5 F3).

```python
class Relation(StrEnum): IMPORTS_CHANGED="imports-changed"; IMPORTS_AFFECTED="imports-affected"; NAME_MATCH="name-match"; CONFTEST_SCOPE="conftest-scope"

@dataclass(frozen=True, slots=True)
class TestImpact:
    path: RepoPath                  # the test file
    relation: Relation
    basis: Basis                    # graph basis for imports-*; HEURISTIC for name-match and conftest-scope
    subject: RepoPath               # the changed or affected module, or the changed conftest.py
    via: RepoPath | None            # imports-affected: the next node on `why` (SPEC §5 F4 "via Y")
```
- **One entry per `(path, relation, subject)`.** A test that imports a changed module and also matches it by name has two entries. Renderers group them into one row.
- **Order.** By `(path, relation, subject)`.

```python
@dataclass(frozen=True, slots=True)
class Finding:
    code: str; severity: Literal["info", "notice"]
    subject: RepoPath
    evidence: tuple[tuple[str, str], ...]   # sorted (key, value) pairs from a fixed key vocabulary
```
A finding is a fact about the change, unlike a diagnostic, which is about the analysis. Order: `(code, subject)`. The starting codes are:

| Code | Raised when | Evidence keys |
|---|---|---|
| `import-no-longer-resolves` | a head import resolved at the merge-base but now reaches only a ghost (A6) | `module`, `line`, `target` |
| `config-changed-in-pr` | `[tool.prscope]` differs between merge-base and head (A7) | `keys` |
| `init-changed` | a changed file is an `__init__.py` | `package` |
| `packaging-changed` | `pyproject.toml`, `setup.py`, `setup.cfg` or `MANIFEST.in` changed (the roots may move) | `file` |
| `parse-failed-in-change` | a changed Python file is `NotParsed` at head | `diagnostic` |

## 7. Potential change impact (score)

```python
@dataclass(frozen=True, slots=True)
class RiskFactor:
    id: str            # policy factor id, e.g. "direct_dependents"
    raw: int           # the counted value
    normalised: int    # 0…1000 per mille of saturation: min(raw, saturation) * 1000 // saturation
    weight: int        # the factor's cap in points
    points: int        # min(weight, (raw // unit_size) * per_unit)  (SPEC §5 F5)
    reason: str        # fixed template id, e.g. "direct-dependents"; renderers own the wording

@dataclass(frozen=True, slots=True)
class Floor:  id: str; applied: bool; minimum_level: str

@dataclass(frozen=True, slots=True)
class Risk:   score: int; level: Literal["low", "medium", "high"]; factors: tuple[RiskFactor, ...]; floors: tuple[Floor, ...]
```
- **Integers only.** There are no floats anywhere in the report, which removes any question of float formatting differences between Python builds (HC4). The class name `Risk` is internal. Every output calls it "potential change impact" (A15).
- **The arithmetic** (saturation, floors) is in RISK_MODEL.md (C1.4), and the values are in §10.
- **Order.** `factors` follow the policy's factor order, which is fixed (SPEC §5 F5 table order). `floors` are ordered by `id`.

## 8. The report (`report.json`, schema 1.0)

```text
{
  "schema_version": "1.0",
  "status": "complete" | "incomplete",                          (A21)
  "tool": { "name": "prscope", "version": str, "python": "3.13" }, (A16)
  "pull_request": { "repository": str?, "number": int?,
                    "base": sha, "head": sha, "merge_base": sha },
  "config": { "source": "merge-base:pyproject.toml" | "defaults",
              "changed_in_pr": bool, "changed_keys": [str] },
  "stats": { "python_files": int, "parsed": int, "not_analysed": int,
             "edges": int, "changed_python": int, "changed_other": int,
             "direct": int, "transitive": int, "package_init_only": int,
             "related_tests": int, "untested": int },
  "changed":   [ChangedFile],     "affected": [Affected],
  "tests":     [TestImpact],      "untested": [path],
  "findings":  [Finding],         "risk": Risk | null,
  "graph": { "nodes": [NodeInfo], "edges": [Edge], "truncated": bool },
  "limitations": [ { "code": str, "count": int } ],
  "diagnostics": [Diagnostic]
}
```
- **No title.** `pull_request.title` is left out because A25 proposes never carrying the title. If D10 rejects A25, `title` becomes an optional string capped at 256 characters and goes through every output's escaper.
- **`risk` is `null`** when no Python file changed (SPEC §5 F1) or when `status` is `incomplete`.
- **`limitations`** always contains `static-only` and `dynamic-not-traced`, plus one entry per diagnostic code present, with its count (SPEC §5 F6 item 9, HC3). The renderers own the sentences, so the report carries no prose.
- **`graph`** is the subgraph around the change, capped by policy (§10). `truncated` says whether the cap cut it.

**Untrusted strings.** Every untrusted string comes from the repository or the event, is length-capped and is escaped by each renderer (A14). The validator rejects a report that breaks any cap.

| Field | Source | Cap |
|---|---|---|
| any `path`, `why[]`, `subject`, `via`, `untested[]` | repository tree | `max_path_length` (1,024) |
| `NodeInfo.modules[]`, evidence `module` | derived from paths | 1,024 |
| `pull_request.repository` | `GITHUB_REPOSITORY` | 140, must match `^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$` |
| `config.changed_keys[]` | configuration TOML keys | 128 each, at most 64 |
| evidence values other than `module` and `target` | fixed vocabularies or integers | 64 |

Everything else is an enum, an integer, a SHA or a version string that PRScope generated. **Every list's order** is given in §2–§7, with these additions: `untested` by path, `graph.nodes` by path, `graph.edges` by `(src, dst)`, `limitations` by `code`, and `changed_keys` sorted. The canonical JSON writer uses `sort_keys=True`, `ensure_ascii=False`, `separators=(",", ":")`, LF and a final newline (HC4).

## 9. Schema versions

`schema_version` is `MAJOR.MINOR`.
- **Compatible (minor).** Adding an optional field, or adding a value to an enum that renderers treat as "other". An older reader cannot validate the new fields, because validation is strict and rejects unknown fields (actions-security 3). So a minor bump still requires readers of that minor version or newer.
- **Breaking (major).** Removing or renaming a field, changing a type or meaning, tightening a cap, or changing an ordering rule.
- **Publisher.** It accepts its own major version and any minor version up to its own. For anything else it posts nothing, writes "report schema X.Y is not supported by this PRScope (supports up to A.B)" to its job summary, and exits 0. Both actions are normally pinned to the same SHA, so this happens only when a user pins them apart.
- **Explorer.** It embeds the JSON produced by the same build, so the versions match. When it is opened with any other report and the version is unknown, it renders only the message "made by a newer PRScope (X.Y); this explorer reads up to A.B" and no data.
- **Site demo.** It is regenerated from a fresh report on every site build (C11).
