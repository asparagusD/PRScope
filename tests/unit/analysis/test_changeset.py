"""Change set -> origins, the source/test split and structural findings (DATA_MODEL §2, §6,
SPEC §5 F3, A3, ADR-0006, ADR-0007), on hand-built graphs."""

from __future__ import annotations

from prscope.analysis.changeset import blast_radius, origins, structural_findings
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import FindingCode
from prscope.model.imports import FileFlags
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind


def _p(value: str) -> RepoPath:
    return RepoPath(value)


def _changed(
    path: str, kind: ChangeKind = ChangeKind.MODIFIED, old: str | None = None
) -> ChangedFile:
    role = Role.TEST if path.startswith("tests/") else Role.SOURCE
    role = role if path.endswith(".py") or (old or "").endswith(".py") else Role.OTHER
    is_python = path.endswith(".py") or (old or "").endswith(".py")
    return ChangedFile(_p(path), None if old is None else _p(old), kind, is_python, role, 1, 1)


NO_FLAGS = FileFlags()


def _node(path: str, flags: FileFlags = NO_FLAGS, modules: tuple[str, ...] = ()) -> NodeInfo:
    role = Role.TEST if path.startswith("tests/") else Role.SOURCE
    return NodeInfo(_p(path), modules, role, path.endswith("__init__.py"), "parsed", flags)


def _edge(
    src: str,
    dst: str,
    kind: EdgeKind = EdgeKind.IMPORT,
    basis: Basis = Basis.CONFIRMED,
    reasons: tuple[Reason, ...] = (),
) -> Edge:
    return Edge(_p(src), _p(dst), kind, basis, reasons, (1,))


def _graph(*edges: Edge, nodes: tuple[NodeInfo, ...] = ()) -> DepGraph:
    given = {n.path for n in nodes}
    names = {e.src for e in edges} | {e.dst for e in edges}
    return DepGraph.of([*nodes, *(_node(p.value) for p in sorted(names - given))], edges)


def test_origins_by_change_kind() -> None:
    files = [
        _changed("README.md"),
        _changed("src/added.py", ChangeKind.ADDED),
        _changed("src/gone.py", ChangeKind.DELETED),
        _changed("src/link.py", ChangeKind.TYPE_CHANGED),
        _changed("src/mod.py"),
        _changed("src/new.py", ChangeKind.RENAMED, old="src/old.py"),
        _changed("src/notes.txt", ChangeKind.RENAMED, old="src/was.py"),
        _changed("tests/test_mod.py"),
    ]
    assert [p.value for p in origins(files)] == [
        "src/added.py",
        "src/gone.py",  # the ghost of a deleted file
        "src/link.py",  # the ghost of a .py file that is no longer a regular file
        "src/mod.py",
        "src/new.py",
        "src/old.py",  # the ghost of a renamed file's old path
        "src/was.py",
        "tests/test_mod.py",  # changed tests are origins too
    ]


def test_source_and_test_dependents_are_separate_and_changed_files_never_listed() -> None:
    graph = _graph(
        _edge("src/api.py", "src/auth.py"),
        _edge("tests/test_api.py", "src/api.py"),
        _edge("tests/conftest.py", "src/auth.py"),
        _edge("src/cli.py", "src/api.py"),
    )
    radius = blast_radius(graph, [_changed("src/auth.py")])
    assert [a.path.value for a in radius.affected] == ["src/api.py", "src/cli.py"]
    assert [a.path.value for a in radius.test_dependents] == [
        "tests/conftest.py",
        "tests/test_api.py",
    ]


def test_dependents_beyond_a_test_file_are_still_found() -> None:
    # ADR-0025: a runtime module named tests.py is classed as a test, but the traversal goes
    # through it, so the source modules that import it stay affected.
    runtime_tests = NodeInfo(
        _p("app/tests.py"), ("app.tests",), Role.TEST, False, "parsed", NO_FLAGS
    )
    graph = _graph(
        _edge("app/tests.py", "app/core.py"),
        _edge("app/cli.py", "app/tests.py"),
        nodes=(runtime_tests,),
    )
    radius = blast_radius(graph, [_changed("app/core.py")])
    assert [(a.path.value, a.hops) for a in radius.affected] == [("app/cli.py", 2)]
    assert [a.path.value for a in radius.test_dependents] == ["app/tests.py"]


def test_a_pull_request_touching_only_tests_has_no_affected_source_module() -> None:
    graph = _graph(
        _edge("tests/test_a.py", "src/a.py"), _edge("tests/test_b.py", "tests/test_a.py")
    )
    radius = blast_radius(graph, [_changed("tests/test_a.py")])
    assert radius.affected == ()
    assert [a.path.value for a in radius.test_dependents] == ["tests/test_b.py"]


def test_a_changed_file_that_depends_on_another_is_noted_once() -> None:
    graph = _graph(
        _edge("src/billing.py", "src/auth.py"),
        _edge("src/api.py", "src/billing.py"),
        _edge("src/report.py", "src/api.py"),
    )
    radius = blast_radius(graph, [_changed("src/auth.py"), _changed("src/api.py")])
    assert [a.path.value for a in radius.affected] == ["src/billing.py", "src/report.py"]
    assert [(d.path.value, [p.value for p in d.depends_on]) for d in radius.changed] == [
        ("src/api.py", ["src/auth.py"])
    ]


def test_package_init_only_and_type_checking_only_flags() -> None:
    graph = _graph(
        _edge("src/cli.py", "src/pkg/__init__.py", EdgeKind.PACKAGE_INIT),
        _edge("src/user.py", "src/pkg/__init__.py"),
        _edge("src/both.py", "src/pkg/__init__.py", EdgeKind.PACKAGE_INIT),
        _edge("src/both.py", "src/user.py"),
        _edge(
            "src/hints.py",
            "src/pkg/__init__.py",
            basis=Basis.CONDITIONAL,
            reasons=(Reason.TYPE_CHECKING,),
        ),
        _edge(
            "src/lazy.py", "src/pkg/__init__.py", basis=Basis.CONDITIONAL, reasons=(Reason.LOCAL,)
        ),
    )
    flags = {
        a.path.value: (a.package_init_only, a.type_checking_only)
        for a in blast_radius(graph, [_changed("src/pkg/__init__.py")]).affected
    }
    assert flags == {
        "src/both.py": (False, False),  # also reaches it through user.py by an import edge
        "src/cli.py": (True, False),
        "src/hints.py": (False, True),
        "src/lazy.py": (False, False),
        "src/user.py": (False, False),
    }


def _codes(findings: list) -> list[tuple[str, str, dict[str, str]]]:  # type: ignore[type-arg]
    return [(f.code.value, f.subject.value, dict(f.evidence)) for f in findings]


def test_init_changed_counts_dependents_and_those_reached_only_through_package_init() -> None:
    init = _node("src/pkg/__init__.py", modules=("pkg",))
    graph = _graph(
        _edge("src/cli.py", "src/pkg/__init__.py", EdgeKind.PACKAGE_INIT),
        _edge("src/user.py", "src/pkg/__init__.py"),
        _edge("tests/test_pkg.py", "src/pkg/__init__.py"),
        nodes=(init,),
    )
    files = [_changed("src/pkg/__init__.py")]
    radius = blast_radius(graph, files)
    assert _codes(structural_findings(files, graph, radius, {})) == [
        (
            "init-changed",
            "src/pkg/__init__.py",
            {"dependents": "2", "package": "pkg", "package_init_only": "1"},
        )
    ]


def test_an_init_with_no_dependents_is_not_flagged() -> None:
    files = [_changed("src/pkg/__init__.py")]
    graph = _graph(nodes=(_node("src/pkg/__init__.py"),))
    assert structural_findings(files, graph, blast_radius(graph, files), {}) == []


def test_packaging_and_tool_configuration_changes() -> None:
    files = [
        _changed("README.md"),
        _changed("pyproject.toml"),
        _changed("services/api/requirements-dev.txt"),
        _changed("setup.cfg", ChangeKind.DELETED),
        _changed("setup.py", ChangeKind.ADDED),
        _changed("tests/conftest.py"),  # left to C7
        _changed("tox.ini"),
    ]
    graph = _graph(nodes=(_node("setup.py"), _node("tests/conftest.py")))
    found = structural_findings(files, graph, blast_radius(graph, files), {})
    assert _codes(found) == [
        ("packaging-changed", "pyproject.toml", {"file": "pyproject.toml"}),
        ("packaging-changed", "services/api/requirements-dev.txt", {"file": "requirements*.txt"}),
        ("packaging-changed", "setup.cfg", {"file": "setup.cfg"}),
        ("packaging-changed", "setup.py", {"file": "setup.py"}),
        ("packaging-changed", "tox.ini", {"file": "tox.ini"}),
    ]


def test_parse_failed_in_change_keeps_its_dependents_and_says_how_many() -> None:
    hub = NodeInfo(_p("src/hub.py"), ("hub",), Role.SOURCE, False, "not-analysed")
    graph = _graph(_edge("src/a.py", "src/hub.py"), _edge("src/b.py", "src/a.py"), nodes=(hub,))
    files = [_changed("src/hub.py")]
    radius = blast_radius(graph, files)
    assert [a.path.value for a in radius.affected] == ["src/a.py", "src/b.py"]
    assert _codes(
        structural_findings(files, graph, radius, {_p("src/hub.py"): "syntax-error"})
    ) == [
        ("parse-failed-in-change", "src/hub.py", {"dependents": "2", "diagnostic": "syntax-error"})
    ]


def test_dynamic_imports_in_a_changed_file() -> None:
    loader = _node("src/loader.py", FileFlags(dynamic_sites=(4, 9)))
    plain = _node("src/other.py", FileFlags(dynamic_sites=(2,)))  # unchanged: no finding
    graph = _graph(nodes=(loader, plain))
    files = [_changed("src/loader.py")]
    found = structural_findings(files, graph, blast_radius(graph, files), {})
    assert _codes(found) == [
        ("dynamic-import-in-change", "src/loader.py", {"line": "4", "sites": "2"})
    ]
    assert all(f.code is not FindingCode.IMPORT_NO_LONGER_RESOLVES for f in found)


def test_a_text_file_renamed_to_python_is_an_added_origin() -> None:
    """SPEC F1: `x.txt` renamed to `x.py` counts as added: the new path is an origin and the
    old one, never a Python module, leaves no ghost (C13.4)."""
    found = [p.value for p in origins([_changed("src/now.py", ChangeKind.RENAMED, "src/n.txt")])]
    assert found == ["src/now.py"]
