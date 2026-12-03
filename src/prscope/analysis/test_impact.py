"""Which test files are related to the change, and how we know (SPEC §5 F4, A12, ADR-0008,
DATA_MODEL §6).

**Import relations (heuristic 1, C7.1).** They come straight from the blast-radius
traversal: the test and test-support files it reached (``BlastRadius.test_dependents``,
classified by the policy's test patterns when the graph is built). A test one import from a
changed module is ``imports-changed``; one that depends on it through other modules,
source or test helpers, is ``imports-affected``, with ``via`` the next node on its
shortest path. Each carries its dependent record's ``why``, hops and best path basis, so a
test reached only through a type-checking import is ``conditional``. Changed test files are
origins, so they are listed as changed, never as impacted.

**Name match (heuristic 2, C7.2).** For each live changed source module ``foo.py`` other
than an ``__init__.py``: the unchanged test files named ``test_foo.py`` or ``foo_test.py``
in the same project. One that already depends on the module by import is listed once, by
that import. Among the rest, those whose directory mirrors the module's (its directory
with test directory names such as ``tests`` removed equals the module's package path) are
preferred. One mirrored candidate, or else one candidate for a stem no other source module
of the project has, gives ``name-match`` with basis ``heuristic``. Anything else is one
``AmbiguousNameMatch`` entry and a ``name-match-ambiguous`` diagnostic, and no relation.

**conftest scope (A12).** A changed ``conftest.py`` reaches, as pytest scopes its fixtures
and hooks, the test files in its directory subtree; they are one ``ConftestScope`` entry
with a count, capped by policy.

**Unmapped.** ``no_importing_test`` (the test-gap input): live changed source modules that
no test file reaches through followed edges whose intermediate nodes are only
``__init__.py`` files, ignoring edges whose only reason is type-checking; name matches
never count and are shown beside them. ``no_related_test`` (informational): changed and
affected source modules that no test file reaches through followed edges and no name
matches.

Heuristic links are never traversed and never extend the blast radius (honest-impact 4).
"Related" means connected by imports or naming. It never means that the test exercises,
verifies or reaches the changed lines (SPEC §5 F4).

Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from prscope.analysis.blast_radius import not_type_checking_only
from prscope.model.basis import Basis
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.graph import DepGraph, NodeInfo
from prscope.model.impact import (
    Affected,
    AmbiguousNameMatch,
    BlastRadius,
    ConftestScope,
    Relation,
    TestImpact,
    TestMapping,
    Unmapped,
)
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import (
    DEFAULT_BLAST,
    DEFAULT_RELATED,
    DEFAULT_ROLES,
    BlastPolicy,
    RelatedTestPolicy,
    RolePolicy,
)

_PY = ".py"
_INIT = "__init__.py"
_GONE = (ChangeKind.DELETED, ChangeKind.TYPE_CHANGED)


def _from_dependent(dependent: Affected) -> TestImpact:
    one_hop = dependent.hops == 1
    return TestImpact(
        path=dependent.path,
        relation=Relation.IMPORTS_CHANGED if one_hop else Relation.IMPORTS_AFFECTED,
        basis=dependent.basis,
        subject=dependent.why[-1],
        via=None if one_hop else dependent.why[1],
        hops=dependent.hops,
        why=dependent.why,
    )


def import_impact(test_dependents: Iterable[Affected]) -> tuple[TestImpact, ...]:
    """One import relation per test file the traversal reached, sorted (DATA_MODEL §6)."""
    found = (_from_dependent(dependent) for dependent in test_dependents)
    return tuple(sorted(found, key=lambda impact: impact.sort_key))


def _parts(path: RepoPath) -> tuple[list[str], str]:
    *parents, name = path.value.split(SEPARATOR)
    return parents, name


def _package_path(node: NodeInfo) -> tuple[str, ...]:
    """The module's package path: its dotted name without the last part, or its directory
    when it has no name under any root."""
    if node.modules:
        return tuple(node.modules[0].split(".")[:-1])
    return tuple(_parts(node.path)[0])


def _mirrors(test: RepoPath, package: tuple[str, ...], test_dirs: frozenset[str]) -> bool:
    return tuple(p for p in _parts(test)[0] if p not in test_dirs) == package


def _test_dirs(roles: RolePolicy) -> frozenset[str]:
    return frozenset(p.removesuffix("/**") for p in roles.test_patterns if p.endswith("/**"))


def _live_sources(
    files: Sequence[ChangedFile], nodes: Mapping[RepoPath, NodeInfo]
) -> list[RepoPath]:
    """Changed files present at head as source modules, sorted."""
    return sorted(
        c.path
        for c in files
        if c.kind not in _GONE
        and c.path.value.endswith(_PY)
        and c.path in nodes
        and nodes[c.path].role is Role.SOURCE
    )


def _imported_by_a_test(
    graph: DepGraph, module: RepoPath, roles: Mapping[RepoPath, Role], policy: BlastPolicy
) -> bool:
    """ADR-0008: a test reaches ``module`` through followed edges whose intermediate nodes
    are only ``__init__.py`` files; edges whose only reason is type-checking do not count."""
    seen = {module}
    work = [module]
    while work:
        node = work.pop()
        for edge in graph.edges_to(node):
            if edge.basis not in policy.follow_bases or not not_type_checking_only(edge):
                continue
            if roles.get(edge.src) is Role.TEST:
                return True
            if edge.src not in seen and _parts(edge.src)[1] == _INIT:
                seen.add(edge.src)
                work.append(edge.src)
    return False


def _reached_by_tests(
    graph: DepGraph, roles: Mapping[RepoPath, Role], policy: BlastPolicy
) -> frozenset[RepoPath]:
    """Every file some test file reaches through followed edges."""
    work = [path for path, role in roles.items() if role is Role.TEST]
    seen = set(work)
    while work:
        for edge in graph.edges_from(work.pop()):
            if edge.basis in policy.follow_bases and edge.dst not in seen:
                seen.add(edge.dst)
                work.append(edge.dst)
    return frozenset(seen)


def _name_matches(
    graph: DepGraph,
    sources: list[RepoPath],
    changed: frozenset[RepoPath],
    import_origins: Mapping[RepoPath, frozenset[RepoPath]],
    roles: RolePolicy,
    projects: Mapping[RepoPath, str | None],
) -> tuple[list[TestImpact], list[AmbiguousNameMatch], dict[RepoPath, tuple[RepoPath, ...]]]:
    nodes = {node.path: node for node in graph.nodes}
    tests_by_name: dict[str, list[RepoPath]] = {}
    stems: dict[tuple[str | None, str], int] = {}
    for node in graph.nodes:
        name = _parts(node.path)[1]
        if node.role is Role.TEST and name not in roles.support_names:
            tests_by_name.setdefault(name, []).append(node.path)
        elif node.role is Role.SOURCE and name != _INIT:
            key = (projects.get(node.path), name)
            stems[key] = stems.get(key, 0) + 1
    test_dirs = _test_dirs(roles)
    matches: list[TestImpact] = []
    ambiguous: list[AmbiguousNameMatch] = []
    beside: dict[RepoPath, tuple[RepoPath, ...]] = {}
    for module in sources:
        name = _parts(module)[1]
        if name == _INIT:
            continue
        stem = name.removesuffix(_PY)
        project = projects.get(module)
        candidates = sorted(
            test
            for test in tests_by_name.get(f"test_{stem}.py", [])
            + tests_by_name.get(f"{stem}_test.py", [])
            if projects.get(test) == project
            and test not in changed
            and module not in import_origins.get(test, frozenset())
        )
        if not candidates:
            continue
        package = _package_path(nodes[module])
        mirrored = [t for t in candidates if _mirrors(t, package, test_dirs)]
        unique_stem = stems.get((project, name), 0) == 1
        if len(mirrored) == 1 or (not mirrored and len(candidates) == 1 and unique_stem):
            test = mirrored[0] if mirrored else candidates[0]
            matches.append(
                TestImpact(test, Relation.NAME_MATCH, Basis.HEURISTIC, module, None, None, ())
            )
            beside[module] = (test,)
        else:
            shown = tuple(mirrored or candidates)
            ambiguous.append(AmbiguousNameMatch(module, shown))
            beside[module] = shown
    return matches, ambiguous, beside


def _conftest_scopes(
    graph: DepGraph,
    files: Sequence[ChangedFile],
    changed: frozenset[RepoPath],
    roles: RolePolicy,
    policy: RelatedTestPolicy,
) -> tuple[list[ConftestScope], list[Diagnostic]]:
    conftests = sorted(
        {
            path
            for c in files
            for path in (c.path, c.old_path)
            if path is not None and _parts(path)[1] in roles.support_names
        }
    )
    tests = [
        node.path
        for node in graph.nodes
        if node.role is Role.TEST
        and _parts(node.path)[1] not in roles.support_names
        and node.path not in changed
    ]
    scopes: list[ConftestScope] = []
    notes: list[Diagnostic] = []
    for conftest in conftests:
        directory = SEPARATOR.join(_parts(conftest)[0])
        prefix = f"{directory}{SEPARATOR}" if directory else ""
        inside = sorted(t for t in tests if t.value.startswith(prefix))
        kept = tuple(inside[: policy.max_conftest_tests])
        scopes.append(ConftestScope(conftest, directory, kept, len(inside)))
        if len(inside) > len(kept):
            notes.append(Diagnostic.of(Code.LIMIT_HIT, path=conftest, detail="max_conftest_tests"))
    return scopes, notes


def related_tests(
    graph: DepGraph,
    files: Sequence[ChangedFile],
    radius: BlastRadius,
    roles: RolePolicy = DEFAULT_ROLES,
    mapping: RelatedTestPolicy = DEFAULT_RELATED,
    blast: BlastPolicy = DEFAULT_BLAST,
    projects: Mapping[RepoPath, str | None] | None = None,
) -> TestMapping:
    """The test mapping of a change set: relations, ambiguous name matches, conftest scopes,
    and the two unmapped lists, all sorted."""
    files = list(files)
    projects = projects or {}
    nodes = {node.path: node for node in graph.nodes}
    role_of = {path: node.role for path, node in nodes.items()}
    changed = frozenset(c.path for c in files) | frozenset(
        c.old_path for c in files if c.old_path is not None
    )
    sources = _live_sources(files, nodes)
    import_origins = {d.path: frozenset(d.origins) for d in radius.test_dependents}
    matches, ambiguous, beside = _name_matches(
        graph, sources, changed, import_origins, roles, projects
    )
    scopes, notes = _conftest_scopes(graph, files, changed, roles, mapping)
    notes += [Diagnostic.of(Code.NAME_MATCH_AMBIGUOUS, path=a.subject) for a in ambiguous]
    unmapped = tuple(
        Unmapped(module, beside.get(module, ()))
        for module in sources
        if not _imported_by_a_test(graph, module, role_of, blast)
    )
    reached = _reached_by_tests(graph, role_of, blast)
    candidates = sorted({*sources, *(a.path for a in radius.affected)})
    matched = {impact.subject for impact in matches}  # ambiguous entries claim nothing
    no_related = tuple(m for m in candidates if m not in reached and m not in matched)
    relations = [*import_impact(radius.test_dependents), *matches]
    return TestMapping(
        relations=tuple(sorted(relations, key=lambda impact: impact.sort_key)),
        ambiguous=tuple(ambiguous),
        conftest=tuple(scopes),
        no_importing_test=unmapped,
        no_related_test=no_related,
        diagnostics=tuple(sorted(notes, key=Diagnostic.sort_key)),
    )
