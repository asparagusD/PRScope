"""Wire the stages together: git -> analysis -> report (ARCHITECTURE.md §3).

This is the only module besides cli that may use both git and analysis (ARCHITECTURE §5).
``analyze`` resolves both commits, lists the changed files from the merge-base, reads the
configuration from the merge-base (A7), parses the head snapshot in ADR-0007's order through
a blob-keyed cache, builds the head graph with ghosts for removed modules, finds the blast
radius, its findings, the related tests and the potential change impact, and writes the
report with its capped graph. A stage that cannot finish gives an ``incomplete`` report with
its diagnostics (A21). ``blast_at``, ``risk_at``, ``why_at``, ``graph_at``, ``explain_file``
and ``inspect_file`` serve the CLI's other subcommands.
"""

from __future__ import annotations

import platform
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, replace
from pathlib import Path

from prscope import __version__
from prscope.analysis.blast_radius import reachable
from prscope.analysis.changeset import blast_radius, ghost_paths, structural_findings
from prscope.analysis.classify import role
from prscope.analysis.findings import dropped_in_change, no_longer_resolves
from prscope.analysis.graph import GraphResult, build_graph
from prscope.analysis.init_change import is_active
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.report_graph import report_graph
from prscope.analysis.resolver import resolve
from prscope.analysis.risk import measure, score
from prscope.analysis.roots import Layout, build_layout
from prscope.analysis.test_impact import related_tests
from prscope.config import DEFAULT_CONFIG, Config, Source, changed_keys
from prscope.config import load as load_config
from prscope.git.changes import ShallowHistory, behind_base, changed_files
from prscope.git.runner import git_version, resolve_commit
from prscope.git.snapshot import EntryKind, Snapshot, read_root_file
from prscope.model.basis import Basis
from prscope.model.changes import ChangedFile, ChangeKind, Changes, Role
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.impact import (
    EMPTY_TEST_MAPPING,
    Affected,
    ChangedDependency,
    Finding,
    FindingCode,
    TestMapping,
    WhyAnswer,
)
from prscope.model.imports import ImportRecord, ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.policy import (
    DEFAULT_BLAST,
    DEFAULT_INGEST,
    DEFAULT_REPORT,
    DEFAULT_ROLES,
    IngestPolicy,
    ReportPolicy,
    RolePolicy,
)
from prscope.model.report import (
    DEFAULT_REPORT_CONFIG,
    EMPTY_GRAPH,
    PERMANENT_LIMITATIONS,
    SCHEMA_VERSION,
    PullRequestRefs,
    Report,
    ReportConfig,
    Stats,
    Tool,
)
from prscope.model.resolution import Resolution
from prscope.model.risk import RawFactors, Risk, RiskInputs


@dataclass(frozen=True, slots=True)
class AnalyzeRequest:
    repo: Path  # never written to the report (no absolute paths, HC4)
    base: str  # a full lowercase hexadecimal object id, checked by the cli
    head: str
    # `--config FILE` for local use: these bytes replace the merge-base's pyproject.toml
    # and the report records the source as "cli" (never the path).
    config: bytes | None = None


@dataclass(frozen=True, slots=True)
class ChangesResult:
    base: Sha
    head: Sha
    changes: Changes | None  # None when base and head share no history here
    diagnostics: tuple[Diagnostic, ...]
    config: Config = DEFAULT_CONFIG  # from the merge-base (ADR-0010), or `--config`
    config_changed: tuple[str, ...] = ()  # `[tool.prscope]` keys the PR changes (A7)


def detect_changes(request: AnalyzeRequest) -> ChangesResult:
    """Stage 1: resolve both commits and list the changed files from the merge-base.

    ``CommitNotFound`` and ``InvalidRevision`` propagate (a usage error). No merge-base
    gives ``changes=None`` and a ``shallow-history`` diagnostic (ADR-0002: not a usage
    error, the report is incomplete with a reason).
    """
    base = resolve_commit(request.base, cwd=request.repo)
    head = resolve_commit(request.head, cwd=request.repo)
    try:
        changes = changed_files(base, head, cwd=request.repo, role_of=role)
    except ShallowHistory:
        return ChangesResult(base, head, None, (Diagnostic.of(Code.SHALLOW_HISTORY),))
    before = _config_bytes(request.repo, changes.merge_base)
    after = _config_bytes(request.repo, head)
    if request.config is not None:
        config = load_config(request.config, "cli")
    else:
        config = _loaded(before)
    if config.roles != DEFAULT_ROLES:  # the test patterns decide each changed file's role
        roles = config.roles
        changes = changed_files(
            base, head, cwd=request.repo, role_of=lambda path: role(path, roles)
        )
    keys = changed_keys(_bytes_or_none(before), _bytes_or_none(after))
    notes = (*changes.diagnostics, *config.diagnostics)
    return ChangesResult(base, head, changes, notes, config, keys)


_CONFIG_FILE = "pyproject.toml"


def _config_bytes(repo: Path, commit: Sha) -> bytes | Diagnostic | None:
    return read_root_file(repo, commit, _CONFIG_FILE)


def _bytes_or_none(found: bytes | Diagnostic | None) -> bytes | None:
    return found if isinstance(found, bytes) else None


def _loaded(
    found: bytes | Diagnostic | None, source: Source = "merge-base:pyproject.toml"
) -> Config:
    """The configuration in a read pyproject.toml; a file refused as too large to read at
    all is `config-unreadable`, like one over max_config_bytes (ADR-0010)."""
    if isinstance(found, Diagnostic):
        note = Diagnostic.of(Code.CONFIG_UNREADABLE, detail="max_config_bytes")
        return Config("defaults", diagnostics=(note,))
    return load_config(found, source)


@dataclass(frozen=True, slots=True)
class ParsedSnapshot:
    """Stage 2's result for one snapshot (ADR-0007)."""

    outcomes: tuple[tuple[RepoPath, ParseOutcome], ...]  # sorted by path
    skipped_paths: tuple[RepoPath, ...]  # listed but never parsed: refused or over budget
    diagnostics: tuple[Diagnostic, ...]  # sorted; parse diagnostics bound to their file

    @property
    def listed(self) -> int:
        return len(self.outcomes) + len(self.skipped_paths)

    @property
    def parsed(self) -> int:
        return sum(1 for _, outcome in self.outcomes if outcome.analysed)

    @property
    def skipped(self) -> int:
        """Files whose imports are unknown: never read, or read but not parsed."""
        return self.listed - self.parsed


EMPTY_PARSE = ParsedSnapshot((), (), ())


def parse_snapshot(
    snapshot: Snapshot,
    cache: ParseCache,
    *priority: Collection[RepoPath],
    only: Collection[RepoPath] | None = None,
    ingest: IngestPolicy = DEFAULT_INGEST,
) -> ParsedSnapshot:
    """Stage 2: read and parse the snapshot's Python files in ADR-0007 order (the
    ``priority`` groups first, then the rest by path), or only those in ``only``.

    Each file costs its size against ``max_total_parse_bytes``, cached or not, so the result
    never depends on which snapshot was parsed first. Past the budget nothing more is read,
    and one ``limit-hit`` says so. A file the snapshot refuses (too large, or missing from a
    partial clone) is skipped with the snapshot's diagnostic. One file's failure never
    touches another's outcome.
    """
    outcomes: list[tuple[RepoPath, ParseOutcome]] = []
    skipped: list[RepoPath] = []
    notes: list[Diagnostic] = []
    spent, over = 0, False
    for entry in snapshot.python_files(*priority):
        if only is not None and entry.path not in only:
            continue
        spent += entry.size or 0
        over = over or spent > ingest.max_total_parse_bytes
        if over:
            skipped.append(entry.path)
            continue
        content = snapshot.read(entry)
        result = content if isinstance(content, Diagnostic) else cache.outcome(entry.blob, content)
        if isinstance(result, Diagnostic):
            skipped.append(entry.path)
            notes.append(replace(result, path=entry.path))
            continue
        outcomes.append((entry.path, result))
        notes.extend(replace(d, path=entry.path) for d in result.diagnostics)
    if over:
        notes.append(Diagnostic.of(Code.LIMIT_HIT, detail="max_total_parse_bytes"))
    return ParsedSnapshot(
        outcomes=tuple(sorted(outcomes, key=lambda pair: pair[0])),
        skipped_paths=tuple(sorted(skipped)),
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
    )


def _regular_files(snapshot: Snapshot) -> tuple[RepoPath, ...]:
    """Every regular file of the tree: what roots and the module index are built from."""
    return tuple(entry.path for entry in snapshot.entries if entry.kind is EntryKind.FILE)


@dataclass(frozen=True, slots=True)
class HeadParse:
    """Stage 2 for a pull request: the parsed head and what both trees list."""

    parsed: ParsedSnapshot
    diagnostics: tuple[Diagnostic, ...]  # the head snapshot's
    head_files: tuple[RepoPath, ...]  # every regular file at head
    base_files: tuple[RepoPath, ...]  # every regular file at the merge-base
    at_merge_base: frozenset[RepoPath]  # the merge-base's Python files
    base_parsed: ParsedSnapshot  # the merge-base's changed Python files only (ADR-0007)
    # Changed `__init__.py` files (by head path, or merge-base path when deleted): their
    # bytes at the merge-base and at head, None where absent or unreadable (ADR-0016).
    init_contents: tuple[tuple[RepoPath, bytes | None, bytes | None], ...] = ()


_INIT = "__init__.py"


def _init_pairs(changes: Changes) -> list[tuple[RepoPath, RepoPath | None, RepoPath | None]]:
    """Each changed `__init__.py`: (key, merge-base path or None, head path or None)."""
    pairs = []
    for c in changes.files:
        before = None if c.kind is ChangeKind.ADDED else (c.old_path or c.path)
        after = None if c.kind in (ChangeKind.DELETED, ChangeKind.TYPE_CHANGED) else c.path
        names = [p.value.rsplit("/", 1)[-1] for p in (before, after) if p is not None]
        if c.is_python and _INIT in names:
            pairs.append((c.path, before, after))
    return sorted(pairs, key=lambda pair: pair[0])


def _read_paths(snapshot: Snapshot, paths: Collection[RepoPath]) -> dict[RepoPath, bytes]:
    """The bytes of these regular files; a file the snapshot refuses is left out."""
    found: dict[RepoPath, bytes] = {}
    for entry in snapshot.entries:
        if entry.kind is EntryKind.FILE and entry.path in paths:
            content = snapshot.read(entry)
            if isinstance(content, bytes):
                found[entry.path] = content
    return found


def _parse_head(
    repo: Path, changes: Changes, head: Sha, cache: ParseCache, config: Config
) -> HeadParse:
    """List both snapshots; parse the head in ADR-0007's order (changed files, then files
    present at the merge-base, then added files). At the merge-base only the changed
    Python files are parsed (ADR-0007), through the same blob-keyed cache."""
    # Added files are not in the first group: they come last, so a PR cannot push files
    # present at the merge-base out of the budget by adding files (ADR-0007).
    changed: set[RepoPath] = {
        c.path
        for c in changes.files
        if c.is_python and c.kind not in (ChangeKind.DELETED, ChangeKind.ADDED)
    }
    before = {
        c.old_path if c.old_path is not None else c.path
        for c in changes.files
        if c.is_python and c.kind is not ChangeKind.ADDED
    }
    inits = _init_pairs(changes)
    with Snapshot.open(repo, changes.merge_base, config.ingest, config.index) as base_snapshot:
        at_merge_base = {entry.path for entry in base_snapshot.python_files()}
        base_files = _regular_files(base_snapshot)
        base_parsed = parse_snapshot(
            base_snapshot, cache, before, only=before, ingest=config.ingest
        )
        old = _read_paths(base_snapshot, {b for _, b, _ in inits if b is not None})
    with Snapshot.open(repo, head, config.ingest, config.index) as head_snapshot:
        parsed = parse_snapshot(head_snapshot, cache, changed, at_merge_base, ingest=config.ingest)
        files = _regular_files(head_snapshot)
        notes = head_snapshot.diagnostics
        new = _read_paths(head_snapshot, {a for _, _, a in inits if a is not None})
    contents = tuple(
        (key, old.get(b) if b else None, new.get(a) if a else None) for key, b, a in inits
    )
    return HeadParse(
        parsed, notes, files, base_files, frozenset(at_merge_base), base_parsed, contents
    )


def _head_graph(
    parsed: ParsedSnapshot,
    layout: Layout,
    at_merge_base: Collection[RepoPath] = (),
    roles: RolePolicy = DEFAULT_ROLES,
) -> GraphResult:
    """Stage 3 (C5): resolve every record of the parsed snapshot into the import graph."""
    python = [path for path, _ in parsed.outcomes] + list(parsed.skipped_paths)
    return build_graph(
        python, dict(parsed.outcomes), layout, roles=roles, other_snapshot=at_merge_base
    )


def _merge_base_paths(
    changes: Changes, at_merge_base: Collection[RepoPath]
) -> dict[RepoPath, RepoPath]:
    """Head path -> merge-base path for every Python file present at both (a renamed file
    maps to its old path)."""
    moved = {
        c.path: c.old_path
        for c in changes.files
        if c.kind is ChangeKind.RENAMED and c.old_path is not None
    }
    pairs = {path: path for path in at_merge_base}
    pairs.update({new: old for new, old in moved.items() if old in at_merge_base})
    return pairs


def _changed_paths(changes: Changes) -> list[RepoPath]:
    """Head paths of changed Python files present at head (modified, renamed, added)."""
    gone = (ChangeKind.DELETED, ChangeKind.TYPE_CHANGED)
    return sorted(c.path for c in changes.files if c.is_python and c.kind not in gone)


def _parse_failures(stage: HeadParse, paths: Collection[RepoPath]) -> dict[RepoPath, str]:
    """Each of ``paths`` the head lists but did not analyse, with its diagnostic code: the
    parse failure, the snapshot's refusal (too-large, partial-clone) or the byte budget."""
    wanted = set(paths)
    failures = {
        path: outcome.diagnostics[0].code.value
        for path, outcome in stage.parsed.outcomes
        if path in wanted and not outcome.analysed
    }
    notes = {d.path: d.code.value for d in (*stage.diagnostics, *stage.parsed.diagnostics)}
    for path in stage.parsed.skipped_paths:
        if path in wanted:
            failures[path] = notes.get(path, Code.LIMIT_HIT.value)
    return failures


@dataclass(frozen=True, slots=True)
class BlastView:
    """The blast radius of one pull request, for ``prscope why`` and the report (C6)."""

    changes: Changes
    head: GraphResult
    origins: tuple[RepoPath, ...]  # sorted
    affected: tuple[Affected, ...]  # source modules, by (hops, path)
    test_dependents: tuple[Affected, ...]  # test files, by (hops, path), for C7
    tests: TestMapping  # related tests, conftest scopes and the unmapped lists (C7.1, C7.2)
    factors: RawFactors  # the six raw potential-impact values and their inputs (C7.3)
    risk: Risk  # potential change impact: points, floors, level (C7.4)
    config: Config  # what was applied (C7.5)
    config_changed: tuple[str, ...]  # `[tool.prscope]` keys the PR changes (A7)
    roots: tuple[str, ...]  # the shared roots resolved against at head, `.` last
    projects: tuple[str, ...]  # configured projects present at head
    changed: tuple[ChangedDependency, ...]  # changed files that depend on others, by path
    findings: tuple[Finding, ...]  # by (code, subject, evidence)
    merge_base_parsed: int  # changed Python files read at the merge-base (ADR-0007)
    diagnostics: tuple[Diagnostic, ...]  # snapshot, parse, roots and resolution; sorted


def _bad_roots(config: Config, head: Layout, base: Layout) -> list[Diagnostic]:
    """IR §2: a configured root that exists in neither snapshot is `bad-root` and ignored."""
    configured = {
        *(config.roots.source_roots or ()),
        *(r for p in config.roots.projects for r in p.roots),
    }
    missing = sorted(configured & set(head.missing_roots) & set(base.missing_roots))
    return [Diagnostic.of(Code.BAD_ROOT, path=RepoPath(root), detail="missing") for root in missing]


def risk_at(request: AnalyzeRequest) -> BlastView:
    """The pull request's blast view, scored with the configuration the report would use
    (``prscope explain-risk``, C7.5)."""
    return _blast(request.repo, detect_changes(request))[0]


def blast_at(repo: Path, base: str, head: str) -> BlastView:
    """Parse the head, build its graph with ghosts and the merge-base's names, and find
    every dependent of the change, every import that no longer resolves (ADR-0007) and the
    structural findings (C6.4)."""
    found = detect_changes(AnalyzeRequest(repo, base, head))
    return _blast(repo, found)[0]


def _blast(repo: Path, found: ChangesResult) -> tuple[BlastView, HeadParse]:
    """Stages 2-4 for a pull request whose changes were found (C6)."""
    if found.changes is None:
        raise ShallowHistory()
    changes, config = found.changes, found.config
    stage = _parse_head(repo, changes, found.head, ParseCache(), config)
    head_layout = build_layout(
        stage.head_files,
        config.roots,
        config.index,
        config.ingest,
        ghosts=ghost_paths(changes.files),
    )
    base_layout = build_layout(stage.base_files, config.roots, config.index, config.ingest)
    graph = _head_graph(stage.parsed, head_layout, stage.at_merge_base, config.roles)
    radius = blast_radius(graph.graph, changes.files)
    findings = no_longer_resolves(
        graph,
        dict(stage.parsed.outcomes),
        head_layout,
        base_layout,
        _merge_base_paths(changes, stage.at_merge_base),
    )
    renamed = {
        c.old_path: c.path
        for c in changes.files
        if c.kind is ChangeKind.RENAMED and c.old_path is not None
    }
    pairs = _merge_base_paths(changes, stage.at_merge_base)
    findings += dropped_in_change(
        graph,
        dict(stage.parsed.outcomes),
        dict(stage.base_parsed.outcomes),
        head_layout,
        base_layout,
        {path: pairs[path] for path in _changed_paths(changes) if path in pairs},
        renamed,
    )
    findings += structural_findings(
        changes.files, graph.graph, radius, _parse_failures(stage, radius.origins)
    )
    if found.config_changed:  # A7: the merge-base's configuration is still the one applied
        keys = (("keys", str(len(found.config_changed))),)
        findings.append(
            Finding(FindingCode.CONFIG_CHANGED_IN_PR, "notice", RepoPath(_CONFIG_FILE), keys)
        )
    notes = {*stage.diagnostics, *stage.parsed.diagnostics, *head_layout.diagnostics}
    notes |= set(graph.diagnostics) | set(_bad_roots(config, head_layout, base_layout))
    ordered = tuple(sorted(findings, key=lambda finding: finding.sort_key))
    tests = related_tests(
        graph.graph,
        changes.files,
        radius,
        roles=config.roles,
        mapping=config.related,
        projects={n.path: head_layout.project_of(n.path) for n in graph.graph.nodes},
    )
    diagnostics = tuple(sorted(notes, key=Diagnostic.sort_key))
    factors = measure(
        RiskInputs(
            files=changes.files,
            radius=radius,
            tests=tests,
            findings=ordered,
            population=tuple(sorted(p for p in stage.at_merge_base if role(p) is Role.SOURCE)),
            active_inits=tuple(
                key for key, before, after in stage.init_contents if is_active(before, after)
            ),
            diagnostics=diagnostics,
            strong_directories=tuple(
                sorted(
                    {
                        directory
                        for item in graph.possibly_internal
                        if item.strength == "strong"
                        for directory in item.candidates
                    }
                )
            ),
        ),
        graph.graph,
        config.risk,
    )
    view = BlastView(
        changes=changes,
        head=graph,
        origins=radius.origins,
        affected=radius.affected,
        test_dependents=radius.test_dependents,
        tests=tests,
        factors=factors,
        risk=score(factors, config.risk),
        config=config,
        config_changed=found.config_changed,
        roots=head_layout.shared_roots,
        projects=tuple(project.name for project in head_layout.projects),
        changed=radius.changed,
        findings=ordered,
        merge_base_parsed=stage.base_parsed.listed,
        diagnostics=diagnostics,
    )
    return view, stage


def why_at(repo: Path, base: str, head: str, path: RepoPath) -> WhyAnswer:
    """Why ``path`` is, or is not, in the blast radius (``prscope why``, C6.5)."""
    view, stage = _blast(repo, detect_changes(AnalyzeRequest(repo, base, head)))
    graph = view.head.graph
    nodes = {node.path: node for node in graph.nodes}
    changed = view.changes.files
    if path in view.origins:
        depends = next((d.depends_on for d in view.changed if d.path == path), ())
        return WhyAnswer(path, "changed", None, changed, depends, None, None)
    if path not in nodes or nodes[path].status == "ghost":
        raise NotAPythonFile(path.value)
    for verdict, found in (("affected", view.affected), ("test", view.test_dependents)):
        hit = next((a for a in found if a.path == path), None)
        if hit is not None:
            return WhyAnswer(path, verdict, hit, changed, (), None, None)  # type: ignore[arg-type]
    if nodes[path].status != "parsed":
        code = _parse_failures(stage, [path]).get(path, Code.LIMIT_HIT.value)
        return WhyAnswer(path, "not-reached", None, changed, (), "not-analysed", code)
    every = (Basis.CONFIRMED, Basis.CONDITIONAL)
    if path in reachable(graph, view.origins, every):
        unfollowed = ",".join(b.label for b in every if b not in DEFAULT_BLAST.follow_bases)
        return WhyAnswer(path, "not-reached", None, changed, (), "not-followed", unfollowed)
    return WhyAnswer(path, "not-reached", None, changed, (), "no-path", None)


@dataclass(frozen=True, slots=True)
class GraphView:
    """One commit's graph, for ``prscope graph`` and the self-check (C5.5)."""

    commit: Sha
    layout: Layout
    parsed: ParsedSnapshot
    result: GraphResult
    diagnostics: tuple[Diagnostic, ...]  # snapshot, parse and resolution, sorted


def graph_at(repo: Path, at: str) -> GraphView:
    """Parse every Python file at ``at`` and build its graph, with that commit's own
    `[tool.prscope]` (roots, exclusions, test patterns)."""
    commit = resolve_commit(at, cwd=repo)
    config = _loaded(_config_bytes(repo, commit), "commit:pyproject.toml")
    with Snapshot.open(repo, commit, config.ingest, config.index) as snapshot:
        parsed = parse_snapshot(snapshot, ParseCache(), ingest=config.ingest)
        files, snapshot_notes = _regular_files(snapshot), snapshot.diagnostics
    layout = build_layout(files, config.roots, config.index, config.ingest)
    result = _head_graph(parsed, layout, roles=config.roles)
    notes = {*snapshot_notes, *parsed.diagnostics, *layout.diagnostics, *result.diagnostics}
    notes |= set(config.diagnostics)
    return GraphView(commit, layout, parsed, result, tuple(sorted(notes, key=Diagnostic.sort_key)))


@dataclass(frozen=True, slots=True)
class FileExplanation:
    """How each import of one file resolved, for ``prscope graph --explain`` (C5 ladder)."""

    path: RepoPath
    commit: Sha
    root: str  # the longest root containing the file
    module: str | None  # its own dotted name there; None when it has none
    project: str | None
    search_order: tuple[str, ...]
    analysed: bool
    rows: tuple[tuple[ImportRecord, Resolution], ...]


def explain_file(repo: Path, at: str, path: RepoPath) -> FileExplanation:
    view = graph_at(repo, at)
    listed = {p for p, _ in view.parsed.outcomes} | set(view.parsed.skipped_paths)
    if path not in listed:
        raise NotAPythonFile(path.value)
    outcomes = dict(view.parsed.outcomes)
    outcome = outcomes.get(path)
    bindings = {p: o.flags.bindings for p, o in outcomes.items()}
    rows: tuple[tuple[ImportRecord, Resolution], ...] = ()
    if outcome is not None and outcome.analysed:
        rows = tuple(
            (record, resolve(record, path, view.layout, bindings=bindings))
            for record in outcome.imports
        )
    root, module = view.layout.own_name(path)
    return FileExplanation(
        path=path,
        commit=view.commit,
        root=root,
        module=module,
        project=view.layout.project_of(path),
        search_order=view.layout.search_order(path),
        analysed=outcome is not None and outcome.analysed,
        rows=rows,
    )


@dataclass(frozen=True, slots=True)
class FileImports:
    path: RepoPath
    commit: Sha
    result: ParseOutcome | Diagnostic  # a diagnostic when the snapshot refused the file


class NotAPythonFile(ValueError):
    """The path names no regular, non-excluded Python file at that commit."""


def inspect_file(repo: Path, at: str, path: RepoPath) -> FileImports:
    """One file's parse outcome, for ``prscope imports`` (the C4 debug ladder)."""
    commit = resolve_commit(at, cwd=repo)
    with Snapshot.open(repo, commit) as snapshot:
        entry = next((e for e in snapshot.python_files() if e.path == path), None)
        if entry is None:
            raise NotAPythonFile(path.value)
        content = snapshot.read(entry)
    if isinstance(content, Diagnostic):
        return FileImports(path, commit, content)
    result = ParseCache().outcome(entry.blob, content)
    if isinstance(result, Diagnostic):
        result = replace(result, path=path)
    return FileImports(path, commit, result)


def _with_graph_stats(stats: Stats, view: BlastView | None) -> Stats:
    """Stats gain the head graph's modules, edges, unresolved imports and cycles, and the
    blast radius's counts (every affected module, before the report's cap)."""
    if view is None:
        return stats
    graph = view.head.graph
    by_basis = Counter(e.basis.label for _, edges in graph.forward for e in edges)
    labels = sorted((Basis.CONDITIONAL.label, Basis.CONFIRMED.label))
    return replace(
        stats,
        modules=sum(1 for node in graph.nodes if node.modules and node.status != "ghost"),
        edges_by_basis=tuple((label, by_basis[label]) for label in labels),
        unresolved_imports=len(view.head.unresolved),
        cycles=len(graph.components()),
        edges=sum(by_basis.values()),
        direct=sum(1 for a in view.affected if a.hops == 1),
        transitive=sum(1 for a in view.affected if a.hops >= 2),
        package_init_only=sum(1 for a in view.affected if a.package_init_only),
        related_tests=len({t.path for t in view.tests.relations}),
        no_importing_test=len(view.tests.no_importing_test),
        no_related_test=len(view.tests.no_related_test),
    )


def analyze(
    request: AnalyzeRequest,
    policy: ReportPolicy = DEFAULT_REPORT,
    repository: str | None = None,
    number: int | None = None,
) -> Report:
    """The full report. Count caps and the byte budget are the writer's (ADR-0029);
    ``repository`` and ``number`` come from the workflow and are only carried."""
    found = detect_changes(request)
    diagnostics = list(found.diagnostics)
    files: tuple[ChangedFile, ...] = ()
    merge_base: str | None = None
    behind: int | None = None
    parsed = EMPTY_PARSE
    view: BlastView | None = None
    affected: tuple[Affected, ...] = ()
    graph = EMPTY_GRAPH
    if found.changes is not None:
        files = found.changes.files
        merge_base = found.changes.merge_base.hex
        behind = behind_base(found.base, found.head, cwd=request.repo)
        view, stage = _blast(request.repo, found)
        parsed = stage.parsed
        diagnostics += view.diagnostics
        affected = view.affected
        graph = report_graph(view.head.graph, view.origins, view.affected, policy)
    tests = EMPTY_TEST_MAPPING if view is None else view.tests
    changed_python = sum(1 for c in files if c.is_python)
    by_code = Counter(d.code.value for d in diagnostics)
    return Report(
        schema_version=SCHEMA_VERSION,
        status="incomplete" if view is None else "complete",
        tool=Tool(
            name="prscope",
            version=__version__,
            python=platform.python_version(),
            git=git_version().text,
        ),
        pull_request=PullRequestRefs(
            base=found.base.hex,
            head=found.head.hex,
            merge_base=merge_base,
            behind_base=behind,
            repository=repository,
            number=number,
        ),
        stats=_with_graph_stats(
            Stats(
                python_files=parsed.listed,
                parsed=parsed.parsed,
                not_analysed=parsed.skipped,
                diagnostics_by_code=tuple(sorted(by_code.items())),
                changed_python=changed_python,
                changed_other=len(files) - changed_python,
                python_source_changed=found.changes is not None
                and found.changes.has_python_source_changes,
            ),
            view,
        ),
        changed=files,
        affected=affected,
        tests=tests,
        findings=() if view is None else view.findings,
        diagnostics=tuple(sorted(diagnostics, key=Diagnostic.sort_key)),
        risk=None if view is None else view.risk,
        limitations=PERMANENT_LIMITATIONS,
        changed_dependencies=() if view is None else view.changed,
        graph=graph,
        config=_report_config(found, view),
    )


def _report_config(found: ChangesResult, view: BlastView | None) -> ReportConfig:
    """The report's `config` section: the source applied, the PR's edits (A7), the roots."""
    if view is None:
        return replace(DEFAULT_REPORT_CONFIG, source=found.config.source)
    return ReportConfig(
        source=view.config.source,
        changed_in_pr=bool(view.config_changed),
        changed_keys=view.config_changed,
        roots=view.roots,
        projects=view.projects,
    )


def incomplete_report(
    base: str,
    head: str,
    failure: str,
    repository: str | None = None,
    number: int | None = None,
) -> Report:
    """A21: what `analyze` writes before it exits 1 on an internal error, so an earlier
    comment is never left describing an older head. It holds the commits, one
    `internal-error` diagnostic naming the exception type (``failure``, a Python class
    name, never a message: messages can carry repository text) and no findings."""
    detail = failure if failure.isidentifier() else "Exception"
    note = Diagnostic.of(Code.INTERNAL_ERROR, detail=detail[:64])
    try:
        git = git_version().text
    except Exception:  # the failure may be git itself
        git = "unknown"
    return Report(
        schema_version=SCHEMA_VERSION,
        status="incomplete",
        tool=Tool(
            name="prscope",
            version=__version__,
            python=platform.python_version(),
            git=git,
        ),
        pull_request=PullRequestRefs(
            base=base,
            head=head,
            merge_base=None,
            behind_base=None,
            repository=repository,
            number=number,
        ),
        stats=Stats(
            python_files=0,
            parsed=0,
            not_analysed=0,
            diagnostics_by_code=((Code.INTERNAL_ERROR.value, 1),),
            changed_python=0,
            changed_other=0,
            python_source_changed=False,
        ),
        changed=(),
        affected=(),
        tests=EMPTY_TEST_MAPPING,
        findings=(),
        diagnostics=(note,),
        risk=None,
        limitations=PERMANENT_LIMITATIONS,
    )
