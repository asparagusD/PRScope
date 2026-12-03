"""The six raw factors and their inputs (RISK_MODEL §2-§3, ADR-0009, ADR-0016), on
hand-built graphs: the worked examples of RISK_MODEL §9 give exactly their raw values."""

from __future__ import annotations

from collections.abc import Iterable

from prscope.analysis.changeset import blast_radius, structural_findings
from prscope.analysis.risk import measure
from prscope.analysis.test_impact import related_tests
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.graph import DepGraph, Edge, NodeInfo, NodeStatus
from prscope.model.impact import Finding, FindingCode
from prscope.model.imports import FileFlags
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind
from prscope.model.risk import FactorId, RawFactors, RiskInputs

PINIT = EdgeKind.PACKAGE_INIT


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _role(path: str) -> Role:
    if not path.endswith(".py"):
        return Role.OTHER
    return Role.TEST if path.startswith("tests/") else Role.SOURCE


def _edge(
    src: str,
    dst: str,
    kind: EdgeKind = EdgeKind.IMPORT,
    basis: Basis = Basis.CONFIRMED,
    reasons: tuple[Reason, ...] = (),
) -> Edge:
    return Edge(_p(src), _p(dst), kind, basis, reasons, (1,))


def _changed(path: str, kind: ChangeKind = ChangeKind.MODIFIED) -> ChangedFile:
    return ChangedFile(_p(path), None, kind, path.endswith(".py"), _role(path), 1, 1)


def _measure(
    edges: Iterable[Edge],
    changed: list[ChangedFile],
    *,
    files: Iterable[str] = (),
    ghosts: Iterable[str] = (),
    findings: Iterable[Finding] = (),
    active: Iterable[str] = (),
    population: Iterable[str] | None = None,
    parse_failures: dict[str, str] | None = None,
    flags: dict[str, FileFlags] | None = None,
) -> RawFactors:
    edges = list(edges)
    gone = set(ghosts)
    names = set(files) | gone | {e.src.value for e in edges} | {e.dst.value for e in edges}
    names |= {c.path.value for c in changed if c.is_python and c.kind is not ChangeKind.DELETED}

    def status(n: str) -> NodeStatus:
        return "ghost" if n in gone else "parsed"

    nodes = [
        NodeInfo(
            _p(n),
            (),
            _role(n),
            n.endswith("__init__.py"),
            status(n),
            (flags or {}).get(n, FileFlags()),
        )
        for n in sorted(names)
    ]
    graph = DepGraph.of(nodes, edges)
    radius = blast_radius(graph, changed)
    failures = {_p(k): v for k, v in (parse_failures or {}).items()}
    found = [*structural_findings(changed, graph, radius, failures), *findings]
    if population is None:
        population = [n for n in names if _role(n) is Role.SOURCE]
    inputs = RiskInputs(
        files=tuple(changed),
        radius=radius,
        tests=related_tests(graph, changed, radius),
        findings=tuple(sorted(found, key=lambda f: f.sort_key)),
        population=tuple(sorted(_p(n) for n in population)),
        active_inits=tuple(sorted(_p(n) for n in active)),
    )
    return measure(inputs, graph)


def _raw(factors: RawFactors) -> dict[str, int]:
    return {f.id.value: f.raw for f in factors.factors}


def _inputs(factors: RawFactors, factor: FactorId) -> dict[str, int]:
    return dict(factors.get(factor).inputs)


def _zero_raw() -> dict[str, int]:
    return {f.value: 0 for f in FactorId}


SPEC_GRAPH = [
    _edge("src/users.py", "src/auth.py"),
    _edge("src/payments.py", "src/auth.py"),
    _edge("src/admin.py", "src/auth.py"),
    _edge("src/main.py", "src/users.py"),
    _edge("tests/test_auth.py", "src/auth.py"),
    _edge("tests/test_users.py", "src/users.py"),
    _edge("tests/test_payments.py", "src/payments.py"),
]


def test_r0_spec_example() -> None:
    factors = _measure(SPEC_GRAPH, [_changed("src/auth.py")], files=["src/notifications.py"])
    assert _raw(factors) == {
        "direct_reach": 3,
        "transitive_reach": 4,
        "hub_position": 5,
        "change_breadth": 1,
        "test_gap": 0,
        "structural_flags": 0,
    }
    assert _inputs(factors, FactorId.TRANSITIVE_REACH) == {
        "affected": 4,
        "denominator": 40,
        "package_init_only": 0,
        "population": 6,
        "through_package_init": 0,
        "type_checking_only": 0,
    }
    hub = factors.get(FactorId.HUB_POSITION)
    assert dict(hub.inputs) == {
        "also_changed": 0,
        "below": 5,
        "fan_in": 3,
        "others": 5,
        "population": 6,
    }
    assert hub.subjects == ("src/auth.py",)
    assert factors.source_changed is True


def test_r1_leaf_in_a_large_repository() -> None:
    files = [f"src/m{n:04}.py" for n in range(1_999)] + ["tests/test_csv_util.py"]
    factors = _measure([], [_changed("src/reports/csv_util.py")], files=files)
    assert _raw(factors) == {**_zero_raw(), "change_breadth": 1, "test_gap": 1}
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["population"] == 2_000
    assert factors.get(FactorId.TEST_GAP).subjects == ("src/reports/csv_util.py",)


def test_r2_hub_in_a_small_repository() -> None:
    edges = [_edge(f"src/m{n}.py", "src/core/config.py") for n in range(1, 10)]
    edges += [_edge("src/x1.py", "src/m1.py"), _edge("src/x2.py", "src/m1.py")]
    edges += [_edge(f"src/m{n}.py", "src/m3.py") for n in (4, 5, 6)]
    edges += [_edge("tests/test_config.py", "src/core/config.py")]
    factors = _measure(edges, [_changed("src/core/config.py")])
    assert _raw(factors) == {
        "direct_reach": 9,
        "transitive_reach": 11,
        "hub_position": 11,
        "change_breadth": 1,
        "test_gap": 0,
        "structural_flags": 0,
    }
    assert _inputs(factors, FactorId.HUB_POSITION) == {
        "also_changed": 0,
        "below": 11,
        "fan_in": 9,
        "others": 11,
        "population": 12,
    }


def test_r4_deleted_module_still_imported() -> None:
    hubs = [_edge(f"src/l{n}.py", f"src/h{n}.py") for n in range(19)]
    isolated = [f"src/i{n}.py" for n in range(20)]
    gone = "src/legacy/csv.py"
    finding = Finding(
        FindingCode.IMPORT_NO_LONGER_RESOLVES,
        "notice",
        _p("src/reports.py"),
        (("line", "1"), ("module", "legacy.csv"), ("target", gone)),
    )
    factors = _measure(
        [*hubs, _edge("src/reports.py", gone)],
        [_changed(gone, ChangeKind.DELETED)],
        files=isolated,
        ghosts=[gone],
        findings=[finding],
    )
    assert _raw(factors) == {
        "direct_reach": 1,
        "transitive_reach": 1,
        "hub_position": 40,
        "change_breadth": 1,
        "test_gap": 0,
        "structural_flags": 8,
    }
    assert _inputs(factors, FactorId.HUB_POSITION)["others"] == 59
    assert factors.get(FactorId.STRUCTURAL_FLAGS).subjects == ("import_no_longer_resolves",)
    assert _inputs(factors, FactorId.TEST_GAP) == {"live": 0, "untested": 0}


def test_r5_twenty_leaves() -> None:
    changed = [_changed(f"src/c{n:02}.py") for n in range(20)]
    tested = [_edge(f"tests/test_c{n:02}.py", f"src/c{n:02}.py") for n in range(5, 20)]
    files = [f"src/o{n:03}.py" for n in range(280)]
    factors = _measure(tested, changed, files=files)
    assert _raw(factors) == {**_zero_raw(), "change_breadth": 20, "test_gap": 5}
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["population"] == 300


def test_r3_r6_no_source_module_changed() -> None:
    changed = [
        _changed("README.md"),
        _changed("tests/test_users.py"),
        _changed("tests/conftest.py"),
    ]
    factors = _measure(SPEC_GRAPH, changed)
    assert _raw(factors) == _zero_raw()
    assert factors.source_changed is False


def test_r7_version_bump_in_a_root_init() -> None:
    edges = [_edge(f"app/m{n:03}.py", "app/__init__.py", PINIT) for n in range(500)]
    edges.append(_edge("tests/test_version.py", "app/__init__.py"))
    changed = [_changed("app/__init__.py"), _changed("pyproject.toml")]
    factors = _measure(edges, changed)
    assert _raw(factors) == {**_zero_raw(), "change_breadth": 1, "structural_flags": 9}
    assert _inputs(factors, FactorId.DIRECT_REACH)["package_init_only"] == 500
    assert factors.get(FactorId.STRUCTURAL_FLAGS).subjects == (
        "init_changed_with_dependents",
        "packaging_changed",
    )


def _r8(with_test: bool) -> RawFactors:
    edges = [_edge(f"mypkg/d{n:03}.py", "mypkg/__init__.py", PINIT) for n in range(400)]
    edges.append(_edge("mypkg/__init__.py", "mypkg/_compat.py"))
    if with_test:
        edges.append(_edge("tests/test_sub.py", "mypkg/__init__.py", PINIT))
    others = [f"other/o{n}.py" for n in range(18)]
    return _measure(
        edges, [_changed("mypkg/__init__.py")], files=others, active=["mypkg/__init__.py"]
    )


def test_r8_active_init_change() -> None:
    factors = _r8(with_test=False)
    assert _raw(factors) == {
        **_zero_raw(),
        "transitive_reach": 400,
        "change_breadth": 1,
        "test_gap": 1,
        "structural_flags": 8,
    }
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["through_package_init"] == 400
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["population"] == 420
    assert factors.get(FactorId.STRUCTURAL_FLAGS).subjects == ("init_changed_active",)


def test_r8b_active_init_change_with_a_test() -> None:
    assert _raw(_r8(with_test=True))["test_gap"] == 0


def test_an_edit_behind_an_eager_init_import_counts_package_init_dependents() -> None:
    # ADR-0016's `_compat` path rule: the __init__ is affected through an import edge, so
    # the package-init-only dependents run changed code at import time.
    edges = [_edge(f"mypkg/d{n}.py", "mypkg/__init__.py", PINIT) for n in range(3)]
    edges.append(_edge("mypkg/__init__.py", "mypkg/_compat.py"))
    factors = _measure(edges, [_changed("mypkg/_compat.py")])
    assert _raw(factors)["transitive_reach"] == 4
    assert _raw(factors)["direct_reach"] == 1
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["through_package_init"] == 3


def test_a_repository_with_one_module() -> None:
    factors = _measure([], [_changed("solo.py")])
    assert _raw(factors) == {**_zero_raw(), "change_breadth": 1, "test_gap": 1}
    assert _inputs(factors, FactorId.HUB_POSITION) == {
        "also_changed": 0,
        "below": 0,
        "fan_in": 0,
        "others": 1,
        "population": 1,
    }


def test_counting_rules() -> None:
    # Conditional dependents count, and say how many; type-checking-only ones are listed but
    # not counted; test files are never source modules or importers for fan-in.
    edges = [
        _edge("src/a.py", "src/core.py"),
        _edge("src/b.py", "src/core.py", basis=Basis.CONDITIONAL, reasons=(Reason.LOCAL,)),
        _edge("src/t.py", "src/core.py", basis=Basis.CONDITIONAL, reasons=(Reason.TYPE_CHECKING,)),
        _edge("tests/test_core.py", "src/core.py"),
    ]
    factors = _measure(edges, [_changed("src/core.py")])
    assert _inputs(factors, FactorId.DIRECT_REACH) == {
        "conditional": 1,
        "direct": 2,
        "package_init_only": 0,
        "type_checking_only": 1,
    }
    assert _inputs(factors, FactorId.HUB_POSITION)["fan_in"] == 2
    assert _inputs(factors, FactorId.TRANSITIVE_REACH)["type_checking_only"] == 1


def test_the_hub_is_the_most_imported_changed_module_ties_by_path() -> None:
    edges = [_edge("src/x.py", "src/b.py"), _edge("src/y.py", "src/a.py")]
    factors = _measure(edges, [_changed("src/b.py"), _changed("src/a.py")])
    hub = factors.get(FactorId.HUB_POSITION)
    assert hub.subjects == ("src/a.py",)
    assert dict(hub.inputs)["fan_in"] == 1
    # x.py and y.py have fan-in 0; b.py ties and counts as changed with the hub (ADR-0027).
    assert (hub.raw, dict(hub.inputs)["also_changed"]) == (3, 1)


def test_a_change_nobody_imports_has_no_hub_points_however_many_modules_changed() -> None:
    # ADR-0027's guard: without it, 9 of 11 others would count as changed with the hub.
    leaves = [_changed(f"src/m{i:02d}.py") for i in range(10)]
    factors = _measure([], leaves, files=["src/a.py", "src/b.py"])
    assert _inputs(factors, FactorId.HUB_POSITION)["fan_in"] == 0
    assert (_raw(factors)["hub_position"], _inputs(factors, FactorId.HUB_POSITION)["others"]) == (
        0,
        11,
    )


def test_an_importer_of_a_second_changed_module_never_lowers_the_hub() -> None:
    # G5's end-to-end counterexample (DEBUG_LOG 2026-12-04): m1 rising to the hub's fan-in
    # took it out of `below`, and the score fell from 35 to 30 (RISK_MODEL §7 P3).
    changed = [_changed("app/m0.py"), _changed("app/m1.py")]
    files = ["app/__init__.py", "app/m2.py"]
    before = _measure([_edge("app/m2.py", "app/m0.py")], changed, files=files)
    after = _measure(
        [_edge("app/m2.py", "app/m0.py"), _edge("app/m2.py", "app/m1.py")], changed, files=files
    )
    assert _raw(after)["hub_position"] >= _raw(before)["hub_position"]


def test_flags_come_only_from_changed_source_files() -> None:
    dynamic = FileFlags(dynamic_sites=(3,))
    factors = _measure(
        [_edge("src/user.py", "src/plugins.py", basis=Basis.CONDITIONAL,
               reasons=(Reason.DYNAMIC_LITERAL,))],
        [_changed("src/user.py"), _changed("tests/test_x.py"), _changed("tests/test_y.py")],
        parse_failures={"tests/test_x.py": "syntax-error"},
        flags={"tests/test_y.py": dynamic},
    )  # fmt: skip
    assert factors.get(FactorId.STRUCTURAL_FLAGS).subjects == ("dynamic_import_in_change",)
    failed = _measure([], [_changed("src/broken.py")], parse_failures={"src/broken.py": "x"})
    assert failed.get(FactorId.STRUCTURAL_FLAGS).subjects == ("parse_failed_in_change",)
    assert _raw(failed)["structural_flags"] == 5


def test_deleted_and_renamed_modules_count_in_breadth_not_in_the_gap() -> None:
    renamed = ChangedFile(_p("src/new.py"), _p("src/old.py"), ChangeKind.RENAMED, True,
                          Role.SOURCE, 0, 0)  # fmt: skip
    factors = _measure(
        [], [_changed("src/gone.py", ChangeKind.DELETED), renamed], ghosts=["src/gone.py"]
    )
    assert _inputs(factors, FactorId.CHANGE_BREADTH) == {"changed": 2, "deleted": 1, "renamed": 1}
    assert _inputs(factors, FactorId.TEST_GAP) == {"live": 1, "untested": 1}
