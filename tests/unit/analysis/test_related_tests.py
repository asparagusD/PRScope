"""Test-name and conftest heuristics, and the unmapped lists (SPEC §5 F4 heuristic 2, A12,
ADR-0008), on hand-built graphs. Heuristic links are labelled and never traversed."""

from __future__ import annotations

from prscope.analysis.changeset import blast_radius
from prscope.analysis.test_impact import related_tests
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.diagnostics import Code
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Relation, TestMapping
from prscope.model.imports import FileFlags
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_RELATED, RelatedTestPolicy
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _role(path: str) -> Role:
    return Role.TEST if path.startswith("tests/") or "/tests/" in path else Role.SOURCE


def _dotted(path: str) -> tuple[str, ...]:
    """The name under root `src` (or `.` for tests), as the module index would give it."""
    stem = path.removesuffix(".py").removesuffix("/__init__")
    return (stem.removeprefix("src/").replace("/", "."),)


def _node(path: str) -> NodeInfo:
    return NodeInfo(
        _p(path), _dotted(path), _role(path), path.endswith("__init__.py"), "parsed", FileFlags()
    )


def _edge(
    src: str,
    dst: str,
    kind: EdgeKind = EdgeKind.IMPORT,
    basis: Basis = Basis.CONFIRMED,
    reasons: tuple[Reason, ...] = (),
) -> Edge:
    return Edge(_p(src), _p(dst), kind, basis, reasons, (1,))


def _changed(path: str, kind: ChangeKind = ChangeKind.MODIFIED) -> ChangedFile:
    return ChangedFile(_p(path), None, kind, True, _role(path), 1, 1)


def _map(
    files: list[str],
    edges: list[Edge],
    changed: list[ChangedFile],
    policy: RelatedTestPolicy = DEFAULT_RELATED,
    projects: dict[str, str] | None = None,
) -> TestMapping:
    names = set(files) | {e.src.value for e in edges} | {e.dst.value for e in edges}
    graph = DepGraph.of([_node(n) for n in sorted(names)], edges)
    radius = blast_radius(graph, changed)
    by_path = {_p(k): v for k, v in (projects or {}).items()}
    return related_tests(graph, changed, radius, mapping=policy, projects=by_path)


def _names(mapping: TestMapping) -> list[tuple[str, str]]:
    return [
        (t.path.value, t.subject.value)
        for t in mapping.relations
        if t.relation is Relation.NAME_MATCH
    ]


def test_a_mirrored_directory_is_preferred() -> None:
    mapping = _map(
        ["src/pkg/foo.py", "tests/pkg/test_foo.py", "tests/other/test_foo.py"],
        [],
        [_changed("src/pkg/foo.py")],
    )
    assert _names(mapping) == [("tests/pkg/test_foo.py", "src/pkg/foo.py")]
    (match,) = [t for t in mapping.relations if t.relation is Relation.NAME_MATCH]
    assert (match.basis, match.hops, match.via, match.why) == (Basis.HEURISTIC, None, None, ())
    assert mapping.ambiguous == ()


def test_both_spellings_and_one_unmirrored_candidate_for_a_unique_stem() -> None:
    mapping = _map(["src/pkg/foo.py", "tests/foo_test.py"], [], [_changed("src/pkg/foo.py")])
    assert _names(mapping) == [("tests/foo_test.py", "src/pkg/foo.py")]


def test_a_common_stem_is_one_ambiguous_entry_and_no_claim() -> None:
    # ADR-0008: utils.py exists twice in the project, and the test mirrors neither.
    mapping = _map(
        ["src/a/utils.py", "src/b/utils.py", "tests/test_utils.py"],
        [],
        [_changed("src/a/utils.py")],
    )
    assert _names(mapping) == []
    (entry,) = mapping.ambiguous
    assert (entry.subject.value, [c.value for c in entry.candidates]) == (
        "src/a/utils.py",
        ["tests/test_utils.py"],
    )
    assert [(d.code, d.path) for d in mapping.diagnostics] == [
        (Code.NAME_MATCH_AMBIGUOUS, _p("src/a/utils.py"))
    ]
    # No relation is claimed, so the module still has no related test.
    assert [p.value for p in mapping.no_related_test] == ["src/a/utils.py"]


def test_several_unmirrored_candidates_are_ambiguous() -> None:
    mapping = _map(
        ["src/core/utils.py", "tests/x/test_utils.py", "tests/y/test_utils.py"],
        [],
        [_changed("src/core/utils.py")],
    )
    assert _names(mapping) == []
    assert [c.value for c in mapping.ambiguous[0].candidates] == [
        "tests/x/test_utils.py",
        "tests/y/test_utils.py",
    ]


def test_a_mirror_resolves_a_common_stem() -> None:
    # The 30-app layout: app_n/utils.py and app_n/tests/test_utils.py.
    files = [f"app{n}/utils.py" for n in range(30)] + [
        f"app{n}/tests/test_utils.py" for n in range(30)
    ]
    mapping = _map(files, [], [_changed("app7/utils.py")])
    assert _names(mapping) == [("app7/tests/test_utils.py", "app7/utils.py")]


def test_a_name_match_that_is_also_import_confirmed_appears_once_as_confirmed() -> None:
    mapping = _map(
        ["src/auth.py", "tests/test_auth.py"],
        [_edge("tests/test_auth.py", "src/auth.py")],
        [_changed("src/auth.py")],
    )
    assert [(t.path.value, t.relation, t.basis) for t in mapping.relations] == [
        ("tests/test_auth.py", Relation.IMPORTS_CHANGED, Basis.CONFIRMED)
    ]


def test_name_matches_stay_within_one_project() -> None:
    mapping = _map(
        ["svc_a/auth.py", "svc_b/tests/test_auth.py"],
        [],
        [_changed("svc_a/auth.py")],
        projects={"svc_a/auth.py": "a", "svc_b/tests/test_auth.py": "b"},
    )
    assert _names(mapping) == []


def test_heuristic_links_never_extend_the_blast_radius() -> None:
    edges = [_edge("tests/test_auth.py", "tests/helpers.py")]
    files = ["src/auth.py", "tests/test_auth.py", "tests/helpers.py"]
    mapping = _map(files, edges, [_changed("src/auth.py")])
    assert _names(mapping) == [("tests/test_auth.py", "src/auth.py")]
    assert [t.relation for t in mapping.relations] == [Relation.NAME_MATCH]


def test_a_changed_conftest_scopes_its_subtree_as_one_entry() -> None:
    files = [
        "src/app.py",
        "tests/api/conftest.py",
        "tests/api/test_users.py",
        "tests/api/v2/conftest.py",
        "tests/api/v2/test_orders.py",
        "tests/apix/test_z.py",
        "tests/test_other.py",
    ]
    mapping = _map(files, [], [_changed("tests/api/conftest.py")])
    (scope,) = mapping.conftest
    assert (scope.conftest.value, scope.directory, scope.count) == (
        "tests/api/conftest.py",
        "tests/api",
        2,
    )
    assert [t.value for t in scope.tests] == [
        "tests/api/test_users.py",
        "tests/api/v2/test_orders.py",
    ]
    assert mapping.relations == () and mapping.no_importing_test == ()


def test_a_root_conftest_scopes_every_test_and_the_list_is_capped() -> None:
    files = ["conftest.py", "tests/test_a.py", "tests/test_b.py", "pkg/tests/test_c.py"]
    mapping = _map(files, [], [_changed("conftest.py")], RelatedTestPolicy(max_conftest_tests=2))
    (scope,) = mapping.conftest
    assert (scope.directory, scope.count, len(scope.tests)) == ("", 3, 2)
    assert [(d.code, d.detail) for d in mapping.diagnostics] == [
        (Code.LIMIT_HIT, "max_conftest_tests")
    ]


def test_a_module_tested_only_by_name_is_unmapped_with_the_match_beside_it() -> None:
    mapping = _map(["src/auth.py", "tests/test_auth.py"], [], [_changed("src/auth.py")])
    (unmapped,) = mapping.no_importing_test
    assert unmapped.path.value == "src/auth.py"
    assert [t.value for t in unmapped.name_matches] == ["tests/test_auth.py"]
    assert mapping.no_related_test == ()  # a name match is a related test


def test_what_counts_as_a_test_importing_a_changed_module() -> None:
    # ADR-0008: followed edges whose intermediate nodes are only __init__ hops; local and
    # package-init edges count; type-checking-only edges and hops through a source module
    # do not; deleted modules are never listed.
    edges = [
        _edge("tests/test_pub.py", "src/pkg/__init__.py"),
        _edge("src/pkg/__init__.py", "src/pkg/core.py"),
        _edge("tests/test_local.py", "src/local.py", basis=Basis.CONDITIONAL,
              reasons=(Reason.LOCAL,)),
        _edge("tests/test_sub.py", "src/mypkg/__init__.py", EdgeKind.PACKAGE_INIT),
        _edge("tests/test_types.py", "src/typed.py", basis=Basis.CONDITIONAL,
              reasons=(Reason.TYPE_CHECKING,)),
        _edge("src/users.py", "src/auth.py"),
        _edge("tests/test_users.py", "src/users.py"),
    ]  # fmt: skip
    changed = [
        _changed("src/pkg/core.py"),
        _changed("src/local.py"),
        _changed("src/mypkg/__init__.py"),
        _changed("src/typed.py"),
        _changed("src/auth.py"),
        _changed("src/gone.py", ChangeKind.DELETED),
    ]
    mapping = _map(["src/gone.py"], edges, changed)
    assert [u.path.value for u in mapping.no_importing_test] == ["src/auth.py", "src/typed.py"]


def test_spec_section_2_no_related_test() -> None:
    # SPEC §5 F4 testable behaviour: exactly admin.py and main.py.
    edges = [
        _edge("src/users.py", "src/auth.py"),
        _edge("src/payments.py", "src/auth.py"),
        _edge("src/admin.py", "src/auth.py"),
        _edge("src/main.py", "src/users.py"),
        _edge("tests/test_auth.py", "src/auth.py"),
        _edge("tests/test_users.py", "src/users.py"),
        _edge("tests/test_payments.py", "src/payments.py"),
    ]
    mapping = _map([], edges, [_changed("src/auth.py")])
    assert [p.value for p in mapping.no_related_test] == ["src/admin.py", "src/main.py"]
    assert mapping.no_importing_test == ()
