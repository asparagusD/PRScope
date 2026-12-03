"""Source roots, projects and the module index (IMPORT_RESOLUTION §2-§3, §9; ADR-0004).

Each test names the IMPORT_RESOLUTION section and rule it checks (ir2 = §2, ir3 = §3,
ir9 = §9) and the worked example, where there is one.
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from prscope.analysis.roots import Project, RootsConfig, build_layout, module_name
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.paths import RepoPath


def _paths(*values: str) -> list[RepoPath]:
    return [RepoPath(value) for value in values]


def _names(layout_root: object) -> dict[str, str]:
    return {name: path.value for name, path in layout_root.modules}  # type: ignore[attr-defined]


# --- §2 source roots and projects ----------------------------------------------------


def test_ir2_default_roots_are_src_then_dot_when_src_has_python_and_no_init() -> None:
    layout = build_layout(_paths("src/app/__init__.py", "src/app/core.py", "setup.cfg"))
    assert layout.shared_roots == ("src", ".")


def test_ir2_default_roots_are_dot_alone_when_src_is_a_package() -> None:
    layout = build_layout(_paths("src/__init__.py", "src/core.py"))
    assert layout.shared_roots == (".",)
    assert _names(layout.index(".")) == {"src": "src/__init__.py", "src.core": "src/core.py"}


def test_ir2_default_roots_are_dot_alone_without_python_under_src() -> None:
    layout = build_layout(_paths("src/data.json", "app.py"))
    assert layout.shared_roots == (".",)


def test_ir2_configured_roots_win_in_order_and_dot_is_always_last() -> None:
    config = RootsConfig(source_roots=(".", "lib", "src/", "lib"))
    layout = build_layout(_paths("src/a.py", "lib/b.py"), config)
    assert layout.shared_roots == ("lib", "src", ".")
    assert layout.diagnostics == ()


def test_ir2_invalid_roots_give_bad_root_and_are_ignored() -> None:
    config = RootsConfig(source_roots=("../up", "/abs", "a\\b", "", "src/../x", "src"))
    layout = build_layout(_paths("src/a.py"), config)
    assert layout.shared_roots == ("src", ".")
    assert layout.diagnostics == tuple(
        Diagnostic.of(Code.BAD_ROOT, detail=f"source_roots[{i}]") for i in range(5)
    )


def test_ir2_a_root_absent_from_this_snapshot_is_set_aside_not_flagged() -> None:
    # A root is valid when it exists in either snapshot; the caller decides with both.
    layout = build_layout(_paths("src/a.py"), RootsConfig(source_roots=("gone", "src")))
    assert layout.shared_roots == ("src", ".")
    assert layout.missing_roots == ("gone",)
    assert layout.diagnostics == ()


MONOREPO = _paths(
    "libs/common/src/shared.py",
    "services/api/src/utils.py",
    "services/api/src/plugins/extra/x.py",
    "services/worker/src/utils.py",
    "services/worker/src/job.py",
    "tools/run.py",
)
PROJECTS = RootsConfig(
    source_roots=("libs/common/src",),
    projects=(
        Project("api", ("services/api/src",)),
        Project("plugins", ("services/api/src/plugins",)),
        Project("worker", ("services/worker/src",)),
    ),
)


def test_ir2_a_file_belongs_to_the_project_whose_root_is_longest() -> None:
    layout = build_layout(MONOREPO, PROJECTS)
    assert layout.project_of(RepoPath("services/api/src/utils.py")) == "api"
    assert layout.project_of(RepoPath("services/api/src/plugins/extra/x.py")) == "plugins"
    assert layout.project_of(RepoPath("services/worker/src/job.py")) == "worker"
    assert layout.project_of(RepoPath("tools/run.py")) is None


def test_ir2_search_order_is_own_project_then_shared_then_dot() -> None:
    layout = build_layout(MONOREPO, PROJECTS)
    job = RepoPath("services/worker/src/job.py")
    assert layout.search_order(job) == ("services/worker/src", "libs/common/src", ".")
    assert layout.search_order(RepoPath("tools/run.py")) == ("libs/common/src", ".")


def test_ir2_two_projects_do_not_see_each_others_utils() -> None:
    layout = build_layout(MONOREPO, PROJECTS)
    job = RepoPath("services/worker/src/job.py")
    found = [layout.index(root).get("utils") for root in layout.search_order(job)]
    assert [p.value for p in found if p] == ["services/worker/src/utils.py"]
    assert not [a for a in layout.ambiguous if a.name == "utils"]


def test_ir2_project_roots_are_validated_with_their_key_path() -> None:
    config = RootsConfig(projects=(Project("api", ("services/api/src", "../x")),))
    layout = build_layout(MONOREPO, config)
    assert layout.diagnostics == (Diagnostic.of(Code.BAD_ROOT, detail="projects[0].roots[1]"),)


def test_ir2_own_name_comes_from_the_longest_root_e9() -> None:
    layout = build_layout(_paths("src/app/__init__.py", "src/app/x.py", "src/tool.py"))
    assert layout.own_name(RepoPath("src/tool.py")) == ("src", "tool")
    assert layout.own_name(RepoPath("src/app/x.py")) == ("src", "app.x")
    assert layout.own_name(RepoPath("src/app/__init__.py")) == ("src", "app")


# --- §3 the module index --------------------------------------------------------------


def test_ir3_dotted_names_for_modules_and_regular_packages() -> None:
    assert module_name("a/b/c.py") == ("a.b.c", False)
    assert module_name("a/b/__init__.py") == ("a.b", True)
    assert module_name("c.py") == ("c", False)


def test_ir3_invalid_segments_make_a_file_unimportable_by_name() -> None:
    for rel in ("my-module.py", "class/x.py", "a.b.py", "1x/y.py", "pkg/my-dir/m.py"):
        assert module_name(rel) is None
    assert module_name("__init__.py") is None  # the root itself is not a package


def test_ir3_a_file_named_my_module_is_a_node_but_never_a_target() -> None:
    layout = build_layout(_paths("app/my-module.py", "app/ok.py"))
    index = layout.index(".")
    assert _names(index) == {"app.ok": "app/ok.py"}
    assert index.unimportable == (RepoPath("app/my-module.py"),)
    assert layout.own_name(RepoPath("app/my-module.py")) == (".", None)


def test_ir3_directories_without_init_are_namespace_portions_without_a_file_e10() -> None:
    layout = build_layout(_paths("src/ns/mod.py", "src/ns/sub/deep.py", "src/main.py"))
    index = layout.index("src")
    assert _names(index) == {
        "main": "src/main.py",
        "ns.mod": "src/ns/mod.py",
        "ns.sub.deep": "src/ns/sub/deep.py",
    }
    assert index.namespaces == ("ns", "ns.sub")
    assert index.get("ns") is None


def test_ir3_a_package_beats_a_module_of_the_same_name_e19() -> None:
    layout = build_layout(_paths("src/a.py", "src/a/__init__.py", "src/main.py"))
    assert layout.index("src").get("a") == RepoPath("src/a/__init__.py")
    assert layout.index("src").shadowed == (RepoPath("src/a.py"),)
    assert Diagnostic.of(Code.SHADOWED_MODULE, path=RepoPath("src/a.py")) in layout.diagnostics


def test_ir3_a_module_beats_a_namespace_directory_of_the_same_name() -> None:
    layout = build_layout(_paths("lib/a.py", "lib/a/b.py"), RootsConfig(source_roots=("lib",)))
    assert layout.index("lib").get("a") == RepoPath("lib/a.py")
    assert layout.index("lib").namespaces == ()


def test_ir3_a_directory_holding_only_unimportable_files_is_still_a_portion() -> None:
    layout = build_layout(_paths("pkg/my-dir/m.py"))
    assert layout.index(".").namespaces == ("pkg",)


def test_ir3_excluded_files_are_not_indexed() -> None:
    layout = build_layout(_paths("app/core.py", ".venv/lib/site.py", "build/gen.py"))
    assert _names(layout.index(".")) == {"app.core": "app/core.py"}
    assert layout.excluded == tuple(_paths(".venv/lib/site.py", "build/gen.py"))


# --- §9 ambiguity ---------------------------------------------------------------------


def test_ir9_same_name_under_two_roots_of_one_search_order_is_ambiguous_e14() -> None:
    config = RootsConfig(source_roots=("services/api/src", "services/worker/src"))
    layout = build_layout(MONOREPO, config)
    [ambiguity] = layout.ambiguous
    assert (ambiguity.project, ambiguity.name) == (None, "utils")
    assert ambiguity.candidates == tuple(
        _paths("services/api/src/utils.py", "services/worker/src/utils.py")
    )


# --- determinism (HC4) ----------------------------------------------------------------

MIXED = _paths(
    "src/a.py",
    "src/a/__init__.py",
    "src/ns/mod.py",
    "src/app/my-module.py",
    "lib/a.py",
    "lib/ns/extra.py",
    "README.md",
    ".tox/x.py",
    "services/api/src/utils.py",
    "services/worker/src/utils.py",
)
MIXED_CONFIG = RootsConfig(
    source_roots=("src", "lib"),
    projects=(Project("api", ("services/api/src",)), Project("w", ("services/worker/src",))),
)


@given(st.permutations(MIXED + MIXED[:3]))
def test_layout_is_independent_of_the_order_files_are_supplied_in(order: list[RepoPath]) -> None:
    assert build_layout(order, MIXED_CONFIG) == build_layout(MIXED, MIXED_CONFIG)
