"""Absolute imports and classification (IMPORT_RESOLUTION §5, §7, §9; ADR-0005).

Test names cite the section and row: ir5 rows follow the §5 decision table in order, ir7
the §7 classification rules, ir9 ambiguity. Edges are (path, via, basis, reasons).
"""

from __future__ import annotations

import ast

import pytest

from prscope.analysis.imports import extract_imports
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import DEFAULT_ROOTS, Project, RootsConfig, build_layout
from prscope.model.paths import RepoPath
from prscope.model.resolution import Resolution, Status

Edge = tuple[str, str, str, tuple[str, ...]]


def _resolve(
    files: dict[str, str],
    importer: str,
    config: RootsConfig = DEFAULT_ROOTS,
    dependencies: frozenset[str] = frozenset(),
) -> list[Resolution]:
    layout = build_layout([RepoPath(p) for p in files], config)
    bindings = {
        RepoPath(path): extract_imports(ast.parse(text)).flags.bindings
        for path, text in files.items()
        if path.endswith(".py")
    }
    outcome = extract_imports(ast.parse(files[importer]))
    return [
        resolve(record, RepoPath(importer), layout, bindings=bindings, dependencies=dependencies)
        for record in outcome.imports
    ]


def _edges(resolution: Resolution) -> set[Edge]:
    return {
        (t.path.value, t.via.value, t.basis.label, tuple(r.value for r in t.reasons))
        for t in resolution.targets
    }


def _codes(resolution: Resolution) -> list[str]:
    return [d.code.value for d in resolution.diagnostics]


def _one(files: dict[str, str], importer: str, **kwargs: object) -> Resolution:
    [only] = _resolve(files, importer, **kwargs)  # type: ignore[arg-type]
    return only


CONFIRMED = "confirmed"
E2 = {
    "src/a/__init__.py": "",
    "src/a/b/__init__.py": "",
    "src/a/b/c.py": "VALUE = 1\n",
}

# --- §5 absolute imports, one test per table row -------------------------------------


def test_ir5_row_import_a_b_c_targets_the_module_and_each_parent_init_e2() -> None:
    found = _one({**E2, "src/main.py": "import a.b.c\n"}, "src/main.py")
    assert found.status is Status.INTERNAL
    assert _edges(found) == {
        ("src/a/b/c.py", "module", CONFIRMED, ()),
        ("src/a/__init__.py", "parent-package", CONFIRMED, ()),
        ("src/a/b/__init__.py", "parent-package", CONFIRMED, ()),
    }
    assert found.diagnostics == ()


def test_ir5_row_import_a_b_c_full_name_missing_is_unresolved_with_longest_prefix_e13() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/b.py": "",
        "src/app/main.py": "from app.missing import x\nimport app.b.c\n",
    }
    from_missing, dotted_missing = _resolve(files, "src/app/main.py")
    assert (from_missing.status, from_missing.prefix, from_missing.missing) == (
        Status.UNRESOLVED,
        "app",
        ("app.missing",),
    )
    assert (dotted_missing.status, dotted_missing.prefix, dotted_missing.missing) == (
        Status.UNRESOLVED,
        "app.b",  # a module: it can have no submodule
        ("app.b.c",),
    )
    for found in (from_missing, dotted_missing):
        assert found.targets == ()
        assert _codes(found) == ["unresolved-internal"]


def test_ir5_row_import_a_b_c_as_x_ignores_the_alias() -> None:
    plain = _one({**E2, "src/main.py": "import a.b.c\n"}, "src/main.py")
    aliased = _one({**E2, "src/main.py": "import a.b.c as abc\n"}, "src/main.py")
    assert _edges(aliased) == _edges(plain)


def test_ir5_row_import_a_comma_b_c_resolves_each_name() -> None:
    files = {**E2, "src/auth.py": "", "src/main.py": "import auth, a.b.c\n"}
    dotted, auth = _resolve(files, "src/main.py")
    assert _edges(auth) == {("src/auth.py", "module", CONFIRMED, ())}
    assert ("src/a/b/c.py", "module", CONFIRMED, ()) in _edges(dotted)


def test_ir5_row_from_a_b_import_c_submodule() -> None:
    found = _one({**E2, "src/main.py": "from a.b import c\n"}, "src/main.py")
    assert _edges(found) == {
        ("src/a/b/c.py", "submodule", CONFIRMED, ()),
        ("src/a/__init__.py", "parent-package", CONFIRMED, ()),
        ("src/a/b/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir5_row_from_a_b_import_c_attribute_targets_the_init_e1_style() -> None:
    files = {"src/a/__init__.py": "", "src/a/b/__init__.py": "c = 1\n"}
    found = _one({**files, "src/main.py": "from a.b import c\n"}, "src/main.py")
    assert _edges(found) == {
        ("src/a/b/__init__.py", "attribute-of-package", CONFIRMED, ()),
        ("src/a/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir5_row_from_a_b_import_c_bound_in_init_and_submodule_is_conditional_e8c() -> None:
    files = {
        "src/app/__init__.py": "def load():\n    return {}\n\n\nconfig = load()\n",
        "src/app/config.py": "DEBUG = False\n",
        "src/user.py": "from app import config\n",
    }
    found = _one(files, "src/user.py")
    assert _edges(found) == {
        ("src/app/config.py", "submodule", "conditional", ("attribute-or-submodule",)),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir5_row_from_names_with_aliases_and_parentheses_e3() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/services/__init__.py": "DEFAULT_TIMEOUT = 5\n",
        "src/app/services/payment.py": "",
        "src/app/cli.py": "from app.services import (payment as pay, DEFAULT_TIMEOUT)\n",
    }
    found = _one(files, "src/app/cli.py")
    assert _edges(found) == {
        ("src/app/services/payment.py", "submodule", CONFIRMED, ()),
        ("src/app/services/__init__.py", "attribute-of-package", CONFIRMED, ()),
        ("src/app/services/__init__.py", "parent-package", CONFIRMED, ()),  # kept apart
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir5_row_from_a_b_import_star_targets_the_package_only_e4() -> None:
    files = {
        "src/app/__init__.py": "",
        "src/app/models/__init__.py": '__all__ = ["User"]\n',
        "src/app/models/user.py": "",
        "src/app/views.py": "from app.models import *\n",
    }
    found = _one(files, "src/app/views.py")
    assert _edges(found) == {
        ("src/app/models/__init__.py", "package", CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir5_row_from_namespace_import_missing_name_is_external_namespace_open_e10() -> None:
    files = {"src/ns/mod.py": "", "src/main.py": "import ns.mod\nfrom ns import plugin\n"}
    imported, plugin = _resolve(files, "src/main.py")
    assert _edges(imported) == {("src/ns/mod.py", "module", CONFIRMED, ())}  # no init edge
    assert (plugin.status, plugin.targets, _codes(plugin)) == (
        Status.EXTERNAL,
        (),
        ["namespace-open"],
    )


def test_ir5_row_from_plain_module_import_name_is_always_an_attribute() -> None:
    files = {"src/a.py": "c = 1\n", "src/main.py": "from a import c\n"}
    assert _edges(_one(files, "src/main.py")) == {("src/a.py", "module", CONFIRMED, ())}


def test_from_pkg_import_name_defined_in_init_targets_the_init_only_e18() -> None:
    files = {
        "src/pkg/__init__.py": "from .core import Engine\n",
        "src/pkg/core.py": "class Engine:\n    pass\n",
        "src/app.py": "from pkg import Engine\n",
    }
    found = _one(files, "src/app.py")
    assert _edges(found) == {("src/pkg/__init__.py", "attribute-of-package", CONFIRMED, ())}


def test_ir4_self_edges_are_dropped() -> None:
    files = {"src/pkg/__init__.py": "import pkg\nfrom pkg import x\n"}
    assert all(r.targets == () for r in _resolve(files, "src/pkg/__init__.py"))


def test_ir8_the_record_context_carries_to_every_target_e15_e17() -> None:
    files = {
        "src/plugins/__init__.py": "",
        "src/plugins/csv_export.py": "",
        "src/models.py": "",
        "src/loader.py": "import importlib\n"
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    import models\n"
        'a = importlib.import_module("plugins.csv_export")\n',
    }
    found = {r.module: _edges(r) for r in _resolve(files, "src/loader.py")}
    assert found["models"] == {("src/models.py", "module", "conditional", ("type-checking",))}
    assert found["plugins.csv_export"] == {
        ("src/plugins/csv_export.py", "module", "conditional", ("dynamic-literal",)),
        ("src/plugins/__init__.py", "parent-package", "conditional", ("dynamic-literal",)),
    }


# --- §7 classification -----------------------------------------------------------------


@pytest.mark.parametrize("name", ["os", "sys", "typing"])
def test_ir7_rule2_standard_library(name: str) -> None:
    found = _one({"src/app.py": f"import {name}\n"}, "src/app.py")
    assert (found.status, found.targets, found.diagnostics) == (Status.STDLIB, (), ())


def test_ir7_rule4_requests_next_to_utils_requests_is_external_never_by_file_name_e11() -> None:
    files = {
        "src/utils/__init__.py": "",
        "src/utils/requests.py": "",
        "src/app.py": "import requests\nimport numpy as np\nfrom utils import requests as http\n",
    }
    requests, numpy, utils = _resolve(files, "src/app.py")
    assert (requests.status, requests.targets) == (Status.EXTERNAL, ())
    assert (numpy.status, numpy.targets) == (Status.EXTERNAL, ())
    assert _edges(utils) == {
        ("src/utils/requests.py", "submodule", CONFIRMED, ()),
        ("src/utils/__init__.py", "parent-package", CONFIRMED, ()),
    }


@pytest.mark.parametrize("name", ["json", "logging"])  # logging is E12
def test_ir7_rule1_local_top_level_stdlib_name_is_internal_with_shadows_stdlib(name: str) -> None:
    found = _one({f"src/{name}.py": "", "src/app.py": f"import {name}\n"}, "src/app.py")
    assert _edges(found) == {(f"src/{name}.py", "module", CONFIRMED, ())}
    assert _codes(found) == ["shadows-stdlib"]


def test_ir7_shadows_dependency_is_a_diagnostic_only() -> None:
    files = {"src/attrs.py": "", "src/app.py": "import attrs\n"}
    found = _one(files, "src/app.py", dependencies=frozenset({"attrs"}))
    assert _edges(found) == {("src/attrs.py", "module", CONFIRMED, ())}
    assert _codes(found) == ["shadows-dependency"]


def test_ir7_rule3_namespace_only_stdlib_name_is_the_standard_library() -> None:
    # PEP 420: a namespace portion is used only when no path entry has a package or module,
    # and the standard library's `email` package is one.
    files = {"src/email/helpers.py": "", "src/app.py": "import email.helpers\n"}
    found = _one(files, "src/app.py")
    assert (found.status, found.targets, _codes(found)) == (Status.STDLIB, (), ["namespace-open"])


def test_ir7_a_name_only_in_another_project_gives_other_project_and_no_edge_a29() -> None:
    files = {
        "services/api/src/handler.py": "import job\n",
        "services/worker/src/job.py": "",
    }
    config = RootsConfig(
        projects=(Project("api", ("services/api/src",)), Project("w", ("services/worker/src",)))
    )
    found = _one(files, "services/api/src/handler.py", config=config)
    assert (found.status, found.targets, _codes(found)) == (
        Status.EXTERNAL,
        (),
        ["other-project"],
    )


# --- §9 ambiguity ------------------------------------------------------------------------

E14 = {
    "services/api/src/utils.py": "",
    "services/worker/src/utils.py": "",
    "services/worker/src/job.py": "import utils\n",
}


def test_ir9_ambiguous_name_takes_the_first_root_conditionally_e14() -> None:
    config = RootsConfig(source_roots=("services/api/src", "services/worker/src"))
    found = _one(E14, "services/worker/src/job.py", config=config)
    assert _edges(found) == {("services/api/src/utils.py", "module", "conditional", ("ambiguous",))}
    assert _codes(found) == ["ambiguous-module"]
    assert [p.value for p in found.candidates] == [
        "services/api/src/utils.py",
        "services/worker/src/utils.py",
    ]


def test_ir9_projects_make_the_same_import_unambiguous_e14() -> None:
    config = RootsConfig(
        projects=(
            Project("api", ("services/api/src",)),
            Project("worker", ("services/worker/src",)),
        )
    )
    found = _one(E14, "services/worker/src/job.py", config=config)
    assert _edges(found) == {("services/worker/src/utils.py", "module", CONFIRMED, ())}
    assert found.diagnostics == ()


# --- §6 relative imports -------------------------------------------------------------------

APP = {
    "src/app/__init__.py": "",
    "src/app/api/__init__.py": "",
    "src/app/api/database.py": "def get_connection():\n    return None\n",
    "src/app/services/__init__.py": "",
}


def test_ir6_step1_a_modules_anchor_is_its_package_e5_spec_f2() -> None:
    files = {**APP, "src/app/api/users.py": "from .database import get_connection\n"}
    found = _one(files, "src/app/api/users.py")
    assert found.module == "app.api.database"
    assert _edges(found) == {
        ("src/app/api/database.py", "module", CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
        ("src/app/api/__init__.py", "parent-package", CONFIRMED, ()),
    }


@pytest.mark.parametrize(
    ("payment", "via"),
    [
        ("src/app/services/payment/__init__.py", "attribute-of-package"),  # E6
        ("src/app/services/payment.py", "module"),  # SPEC §5 F2's other reading
    ],
)
def test_ir6_step2_two_dots_climb_one_package_e6_spec_f2(payment: str, via: str) -> None:
    files = {
        **APP,
        payment: "def process_payment():\n    return None\n",
        "src/app/api/users.py": "from ..services.payment import process_payment\n",
    }
    found = _one(files, "src/app/api/users.py")
    assert found.module == "app.services.payment"
    assert _edges(found) == {
        (payment, via, CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
        ("src/app/services/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir6_step1_an_inits_anchor_is_the_package_itself_and_self_edges_drop_e7() -> None:
    files = {**APP, "src/app/api/__init__.py": "from . import users\n", "src/app/api/users.py": ""}
    found = _one(files, "src/app/api/__init__.py")
    assert _edges(found) == {
        ("src/app/api/users.py", "submodule", CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_ir6_a_module_and_an_init_at_the_same_depth_share_their_anchor() -> None:
    files = {
        **APP,
        "src/app/api/__init__.py": "from . import database\nfrom .. import services\n",
        "src/app/api/users.py": "from . import database\nfrom .. import services\n",
    }
    from_init = [_edges(r) for r in _resolve(files, "src/app/api/__init__.py")]
    from_module = [_edges(r) for r in _resolve(files, "src/app/api/users.py")]
    parent_api = ("src/app/api/__init__.py", "parent-package", CONFIRMED, ())
    assert from_module[0] - {parent_api} == from_init[0]  # the init drops its self-edge
    assert from_module[1] == from_init[1]


INIT_LOADS_CONFIG = "def load():\n    return {}\n\n\nconfig = load()\n"


@pytest.mark.parametrize(
    ("variant", "init", "with_module", "expected"),
    [
        (
            "a",
            "",
            True,
            {
                ("src/app/config.py", "submodule", CONFIRMED, ()),
                ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
            },
        ),
        (
            "b",
            INIT_LOADS_CONFIG,
            False,
            {("src/app/__init__.py", "attribute-of-package", CONFIRMED, ())},
        ),
        (
            "c",
            INIT_LOADS_CONFIG,
            True,
            {
                ("src/app/config.py", "submodule", "conditional", ("attribute-or-submodule",)),
                ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
            },
        ),
    ],
)
def test_ir6_step3_from_dots_import_name_tries_the_submodule_then_the_attribute_e8(
    variant: str, init: str, with_module: bool, expected: set[Edge]
) -> None:
    files = {
        "src/app/__init__.py": init,
        "src/app/api/__init__.py": "",
        "src/app/api/users.py": "from .. import config\n",
    }
    if with_module:
        files["src/app/config.py"] = "DEBUG = False\n"
    assert _edges(_one(files, "src/app/api/users.py")) == expected, variant


def test_ir6_from_dot_import_a_b_tries_each_name_as_a_sibling() -> None:
    files = {
        **APP,
        "src/app/api/__init__.py": "VERSION = 1\n",
        "src/app/api/users.py": "from . import database, VERSION\n",
    }
    assert _edges(_one(files, "src/app/api/users.py")) == {
        ("src/app/api/database.py", "submodule", CONFIRMED, ()),
        ("src/app/api/__init__.py", "attribute-of-package", CONFIRMED, ()),
        ("src/app/api/__init__.py", "parent-package", CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


@pytest.mark.parametrize(
    ("importer", "source", "detail"),
    [
        ("src/app/x.py", "from ... import y\n", "beyond-top"),  # E9: removes 2 of 1
        ("src/app/x.py", "from .. import y\n", "beyond-top"),  # removes all of app
        ("src/tool.py", "from . import helpers\n", "no-package"),  # E9: longest root is src
        ("src/app/my-module.py", "from . import x\n", "not-importable"),
    ],
)
def test_ir6_step2_relative_imports_with_nowhere_to_go_are_unresolved_relative_e9(
    importer: str, source: str, detail: str
) -> None:
    files = {"src/app/__init__.py": "", "src/helpers.py": "", importer: source}
    found = _one(files, importer)
    assert (found.status, found.targets) == (Status.UNRESOLVED, ())
    assert [(d.code.value, d.path, d.line, d.detail) for d in found.diagnostics] == [
        ("unresolved-relative", RepoPath(importer), 1, detail)
    ]


def test_ir8_a_relative_literal_dynamic_import_anchors_at_its_package_argument_e17() -> None:
    files = {
        "src/plugins/__init__.py": "",
        "src/plugins/csv_export.py": "",
        "src/loader.py": "from importlib import import_module\n"
        'b = import_module(".csv_export", package="plugins")\n',
    }
    [_, dynamic] = _resolve(files, "src/loader.py")
    assert _edges(dynamic) == {
        ("src/plugins/csv_export.py", "module", "conditional", ("dynamic-literal",)),
        ("src/plugins/__init__.py", "parent-package", "conditional", ("dynamic-literal",)),
    }


def test_ir6_a_package_under_two_roots_resolves_in_the_importers_root_conditionally() -> None:
    files = {
        "lib/pkg/__init__.py": "",
        "lib/pkg/b.py": "",
        "src/pkg/__init__.py": "",
        "src/pkg/b.py": "",
        "src/pkg/a.py": "from . import b\n",
    }
    found = _one(files, "src/pkg/a.py", config=RootsConfig(source_roots=("lib", "src")))
    assert _edges(found) == {
        ("src/pkg/b.py", "submodule", "conditional", ("ambiguous",)),
        ("src/pkg/__init__.py", "parent-package", "conditional", ("ambiguous",)),
    }
    assert _codes(found) == ["ambiguous-module"]


# --- §3 ghost names (A6, ADR-0007) -----------------------------------------------------------


def _resolve_with_ghosts(
    files: dict[str, str], ghosts: tuple[str, ...], importer: str
) -> list[Resolution]:
    layout = build_layout([RepoPath(p) for p in files], ghosts=[RepoPath(g) for g in ghosts])
    outcome = extract_imports(ast.parse(files[importer]))
    return [resolve(record, RepoPath(importer), layout) for record in outcome.imports]


def test_ir3_a_deleted_or_renamed_module_resolves_to_its_ghost_e20() -> None:
    files = {
        "src/authentication.py": "",
        "src/users.py": "from authentication import verify_token\n",
        "src/admin.py": "import auth\nfrom auth import verify_token\n",
    }
    found = _resolve_with_ghosts(files, ("src/auth.py",), "src/admin.py")
    assert [(r.status, _edges(r)) for r in found] == [
        (Status.INTERNAL, {("src/auth.py", "module", CONFIRMED, ())}),
        (Status.INTERNAL, {("src/auth.py", "module", CONFIRMED, ())}),
    ]
    [users] = _resolve_with_ghosts(files, ("src/auth.py",), "src/users.py")
    assert _edges(users) == {("src/authentication.py", "module", CONFIRMED, ())}


def test_ir3_a_ghost_is_used_only_when_the_head_has_no_entry_for_the_name() -> None:
    files = {"src/auth.py": "", "src/admin.py": "import auth\n"}  # re-added at head
    [found] = _resolve_with_ghosts(files, ("src/auth/__init__.py",), "src/admin.py")
    assert _edges(found) == {("src/auth.py", "module", CONFIRMED, ())}


def test_ir3_a_deleted_submodule_of_a_live_package_is_a_ghost_submodule() -> None:
    files = {"src/app/__init__.py": "", "src/user.py": "from app import gone\n"}
    [found] = _resolve_with_ghosts(files, ("src/app/gone.py",), "src/user.py")
    assert _edges(found) == {
        ("src/app/gone.py", "submodule", CONFIRMED, ()),
        ("src/app/__init__.py", "parent-package", CONFIRMED, ()),
    }


def test_the_lookup_sequence_is_recorded_for_explain() -> None:
    found = _one({**E2, "src/main.py": "import a.b.missing\n"}, "src/main.py")
    assert [(s.root, s.name, s.found) for s in found.trace] == [
        ("src", "a", "package"),
        ("src", "a.b", "package"),
        ("src", "a.b.missing", "missing"),
    ]
