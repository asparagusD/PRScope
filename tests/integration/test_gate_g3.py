# ruff: noqa: E501  (the worked-example table keeps one edge or source per line)
"""Gate G3 (C5.G): no false internal resolution (TEST_STRATEGY §5, docs/TEST_REPORT.md).

- Every worked example of IMPORT_RESOLUTION §12 (E1-E23, with variants) is built as a git
  repository and its whole edge set compared exactly: kind, basis, reasons and lines. Edges
  not listed do not exist. One test per row, named after it.
- Across every catalogue fixture, no target of any resolution is a file whose dotted name
  differs from the import's name, its parents or its submodules, and no import classified
  standard library or external has an edge.
- Every item of IMPORT_RESOLUTION §10's unsupported list gives a diagnostic or nothing,
  never an edge.
- 200 shuffles of the input order give byte-identical graph JSON.
- With projects, no edge crosses projects except into the shared roots.
The differential self-check is tests/integration/test_self_graph.py.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from prscope.analysis.graph import GraphResult, build_graph
from prscope.analysis.imports import extract_imports
from prscope.analysis.parse_cache import ParseCache
from prscope.analysis.resolver import resolve
from prscope.analysis.roots import DEFAULT_ROOTS, Layout, Project, RootsConfig, build_layout
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.diagnostics import Code
from prscope.model.ids import Sha
from prscope.model.imports import ParseOutcome
from prscope.model.paths import RepoPath
from prscope.model.resolution import Status
from prscope.pipeline import parse_snapshot
from prscope.reporting.graph import render_json
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo, Change, Delete, Fixture, Modify, Rename, build

Row = tuple[str, str, str, str, tuple[str, ...], tuple[int, ...]]
C, IMP, INIT = "confirmed", "import", "package-init"


@dataclass(frozen=True)
class Analysed:
    result: GraphResult
    layout: Layout
    outcomes: dict[RepoPath, ParseOutcome]


def _analyse(
    built: BuiltRepo, config: RootsConfig = DEFAULT_ROOTS, ghosts: tuple[str, ...] = ()
) -> Analysed:
    with Snapshot.open(built.path, Sha(built.base)) as base:
        at_base = [entry.path for entry in base.python_files()]
    with Snapshot.open(built.path, Sha(built.head)) as head:
        files = [e.path for e in head.entries if e.kind is EntryKind.FILE]
        parsed = parse_snapshot(head, ParseCache())  # refused files are skipped, as in analyze
    python = [path for path, _ in parsed.outcomes] + list(parsed.skipped_paths)
    outcomes = dict(parsed.outcomes)
    layout = build_layout(files, config, ghosts=[RepoPath(g) for g in ghosts])
    result = build_graph(python, outcomes, layout, other_snapshot=at_base)
    return Analysed(result, layout, outcomes)


def _rows(result: GraphResult) -> set[Row]:
    return {
        (
            e.src.value,
            e.dst.value,
            e.kind.value,
            e.basis.label,
            tuple(r.value for r in e.reasons),
            e.lines,
        )
        for _, edges in result.graph.forward
        for e in edges
    }


def _codes(result: GraphResult) -> set[str]:
    return {d.code.value for d in result.diagnostics}


# --- IMPORT_RESOLUTION §12, one case per worked example ------------------------------------


@dataclass(frozen=True)
class Example:
    files: dict[str, str]
    edges: set[Row]
    codes: set[str] = field(default_factory=set)  # resolution codes that must be present
    config: RootsConfig = DEFAULT_ROOTS
    head: tuple[Change, ...] = ()
    ghosts: tuple[str, ...] = ()
    statuses: dict[str, str] = field(default_factory=dict)  # node path -> status


def _e(src: str, dst: str, kind: str = IMP, basis: str = C, reasons: tuple[str, ...] = (),
       lines: tuple[int, ...] = (1,)) -> Row:  # fmt: skip
    return (src, dst, kind, basis, reasons, lines)


E8_INIT = "def load():\n    return {}\n\n\nconfig = load()\n"
E8_BASE = {"src/app/api/__init__.py": "", "src/app/api/users.py": "from .. import config\n"}
E14 = {
    "services/api/src/utils.py": "",
    "services/worker/src/utils.py": "",
    "services/worker/src/job.py": "import utils\n",
}
E15 = """from typing import TYPE_CHECKING
import fmt
if TYPE_CHECKING:
    from models import Order
try:
    import fastjson
except ImportError:
    fastjson = None
class Exporter:
    import columns
def render():
    import charts
if __name__ == "__main__":
    import cli
"""
E17 = """import importlib
from importlib import import_module
a = importlib.import_module("plugins.csv_export")
b = import_module(".csv_export", package="plugins")
name = "csv_export"
c = importlib.import_module(f"plugins.{name}")
d = __import__(name)
"""
E20_BASE = {
    "src/auth.py": "def verify_token(token):\n    return bool(token)\n",
    "src/users.py": "from auth import verify_token\n",
    "src/admin.py": "import auth\n",
}
E21 = "from typing import TYPE_CHECKING\nimport a.b.c\nif TYPE_CHECKING:\n    from a import Thing\n"
E23 = {
    "backend/core/__init__.py": "",
    "backend/core/models.py": "class Tenant:\n    pass\n",
    "backend/billing/__init__.py": "",
    "backend/billing/views.py": "from core.models import Tenant\nfrom . import forms\n",
    "backend/billing/forms.py": "FIELDS = []\n",
}
E23_EDGES = {
    _e("backend/billing/views.py", "backend/billing/forms.py", lines=(2,)),
    _e("backend/billing/views.py", "backend/billing/__init__.py", INIT, lines=(2,)),
}
PROJECTS = RootsConfig(
    projects=(Project("api", ("services/api/src",)), Project("worker", ("services/worker/src",)))
)

EXAMPLES: dict[str, Example] = {
    "e01_attribute": Example(
        {"src/auth.py": "", "src/users.py": "from auth import verify_token\n"},
        {_e("src/users.py", "src/auth.py")},
    ),
    "e02_dotted": Example(
        {
            "src/a/__init__.py": "",
            "src/a/b/__init__.py": "",
            "src/a/b/c.py": "",
            "src/main.py": "import a.b.c as abc\n",
        },  # fmt: skip
        {
            _e("src/main.py", "src/a/b/c.py"),
            _e("src/main.py", "src/a/__init__.py", INIT),
            _e("src/main.py", "src/a/b/__init__.py", INIT),
        },
    ),
    "e03_from_mixed": Example(
        {
            "src/app/__init__.py": "",
            "src/app/services/__init__.py": "DEFAULT_TIMEOUT = 5\n",
            "src/app/services/payment.py": "",
            "src/app/cli.py": "from app.services import (payment as pay, DEFAULT_TIMEOUT)\n",
        },
        {
            _e("src/app/cli.py", "src/app/services/payment.py"),
            _e("src/app/cli.py", "src/app/services/__init__.py"),
            _e("src/app/cli.py", "src/app/services/__init__.py", INIT),
            _e("src/app/cli.py", "src/app/__init__.py", INIT),
        },
    ),
    "e04_star": Example(
        {
            "src/app/__init__.py": "",
            "src/app/models/__init__.py": '__all__ = ["User"]\n',
            "src/app/models/user.py": "",
            "src/app/views.py": "from app.models import *\n",
        },
        {
            _e("src/app/views.py", "src/app/models/__init__.py"),
            _e("src/app/views.py", "src/app/__init__.py", INIT),
        },
    ),
    "e05_relative_1": Example(
        {
            "src/app/__init__.py": "",
            "src/app/api/__init__.py": "",
            "src/app/api/database.py": "",
            "src/app/api/users.py": "from .database import get_connection\n",
        },  # fmt: skip
        {
            _e("src/app/api/users.py", "src/app/api/database.py"),
            _e("src/app/api/users.py", "src/app/__init__.py", INIT),
            _e("src/app/api/users.py", "src/app/api/__init__.py", INIT),
        },
    ),
    "e06_relative_2": Example(
        {
            "src/app/__init__.py": "",
            "src/app/api/__init__.py": "",
            "src/app/api/users.py": "from ..services.payment import process_payment\n",
            "src/app/services/__init__.py": "",
            "src/app/services/payment/__init__.py": "",
        },
        {
            _e("src/app/api/users.py", "src/app/services/payment/__init__.py"),
            _e("src/app/api/users.py", "src/app/__init__.py", INIT),
            _e("src/app/api/users.py", "src/app/services/__init__.py", INIT),
        },
    ),
    "e07_init_relative": Example(
        {
            "src/app/__init__.py": "",
            "src/app/api/__init__.py": "from . import users\n",
            "src/app/api/users.py": "",
        },  # fmt: skip
        {
            _e("src/app/api/__init__.py", "src/app/api/users.py"),
            _e("src/app/api/__init__.py", "src/app/__init__.py", INIT),
        },
    ),
    "e08a_parent_name_submodule": Example(
        {**E8_BASE, "src/app/__init__.py": "", "src/app/config.py": ""},
        {
            _e("src/app/api/users.py", "src/app/config.py"),
            _e("src/app/api/users.py", "src/app/__init__.py", INIT),
        },
    ),
    "e08b_parent_name_attribute": Example(
        {**E8_BASE, "src/app/__init__.py": E8_INIT},
        {_e("src/app/api/users.py", "src/app/__init__.py")},
    ),
    "e08c_parent_name_both": Example(
        {**E8_BASE, "src/app/__init__.py": E8_INIT, "src/app/config.py": ""},
        {
            _e(
                "src/app/api/users.py",
                "src/app/config.py",
                basis="conditional",
                reasons=("attribute-or-submodule",),
            ),  # fmt: skip
            _e("src/app/api/users.py", "src/app/__init__.py", INIT),
        },
    ),
    "e09_relative_invalid": Example(
        {
            "src/app/__init__.py": "",
            "src/app/x.py": "from ... import y\n",
            "src/tool.py": "from . import helpers\n",
            "src/helpers.py": "",
        },  # fmt: skip
        set(),
        {"unresolved-relative"},
    ),
    "e10_namespace": Example(
        {"src/ns/mod.py": "", "src/main.py": "import ns.mod\nfrom ns import plugin\n"},
        {_e("src/main.py", "src/ns/mod.py")},
        {"namespace-open"},
    ),
    "e11_classify": Example(
        {
            "src/utils/__init__.py": "",
            "src/utils/requests.py": "",
            "src/app.py": "import os\nimport requests\nimport numpy as np\n"
            "from utils import requests as http\n",
        },
        {
            _e("src/app.py", "src/utils/requests.py", lines=(4,)),
            _e("src/app.py", "src/utils/__init__.py", INIT, lines=(4,)),
        },
        {"possibly-internal"},  # weak: a module stem, information only
    ),
    "e12_shadow": Example(
        {"src/logging.py": "", "src/app.py": "import logging\n"},
        {_e("src/app.py", "src/logging.py")},
        {"shadows-stdlib"},
    ),
    "e13_unresolved": Example(
        {
            "src/app/__init__.py": "",
            "src/app/b.py": "",
            "src/app/main.py": "from app.missing import x\nimport app.b.c\n",
        },  # fmt: skip
        set(),
        {"unresolved-internal"},
    ),
    "e14_ambiguous_without_projects": Example(
        E14,
        {
            _e(
                "services/worker/src/job.py",
                "services/api/src/utils.py",
                basis="conditional",
                reasons=("ambiguous",),
            )
        },  # fmt: skip
        {"ambiguous-module"},
        config=RootsConfig(source_roots=("services/api/src", "services/worker/src")),
    ),
    "e14_ambiguous_with_projects": Example(
        E14,
        {_e("services/worker/src/job.py", "services/worker/src/utils.py")},
        config=PROJECTS,
    ),
    "e15_context": Example(
        {
            **{
                f"src/{m}.py": "VALUE = 1\n"
                for m in ("fmt", "models", "fastjson", "columns", "charts", "cli")
            },
            "src/report.py": E15,
        },  # fmt: skip
        {
            _e("src/report.py", "src/fmt.py", lines=(2,)),
            _e(
                "src/report.py",
                "src/models.py",
                basis="conditional",
                reasons=("type-checking",),
                lines=(4,),
            ),
            _e(
                "src/report.py",
                "src/fastjson.py",
                basis="conditional",
                reasons=("guarded",),
                lines=(6,),
            ),
            _e("src/report.py", "src/columns.py", lines=(10,)),
            _e(
                "src/report.py",
                "src/charts.py",
                basis="conditional",
                reasons=("local",),
                lines=(12,),
            ),
            _e(
                "src/report.py",
                "src/cli.py",
                basis="conditional",
                reasons=("guarded",),
                lines=(14,),
            ),
        },
    ),
    "e16_merge": Example(
        {"src/b.py": "", "src/a.py": "import b\ndef f():\n    import b\n"},
        {_e("src/a.py", "src/b.py", lines=(1, 3))},
    ),
    "e17_dynamic": Example(
        {"src/plugins/__init__.py": "", "src/plugins/csv_export.py": "", "src/loader.py": E17},
        {
            _e(
                "src/loader.py",
                "src/plugins/csv_export.py",
                basis="conditional",
                reasons=("dynamic-literal",),
                lines=(3, 4),
            ),
            _e(
                "src/loader.py",
                "src/plugins/__init__.py",
                INIT,
                basis="conditional",
                reasons=("dynamic-literal",),
                lines=(3, 4),
            ),
        },  # fmt: skip
    ),
    "e18_reexport": Example(
        {
            "src/pkg/__init__.py": "from .core import Engine\n",
            "src/pkg/core.py": "",
            "src/app.py": "from pkg import Engine\n",
        },  # fmt: skip
        {_e("src/pkg/__init__.py", "src/pkg/core.py"), _e("src/app.py", "src/pkg/__init__.py")},
    ),
    "e19_precedence": Example(
        {"src/a.py": "", "src/a/__init__.py": "", "src/main.py": "import a\n"},
        {_e("src/main.py", "src/a/__init__.py")},
    ),
    "e20_ghost_rename": Example(
        E20_BASE,
        {
            _e("src/users.py", "src/authentication.py"),
            _e("src/admin.py", "src/auth.py"),
        },
        head=(
            Rename(
                b"src/auth.py",
                b"src/authentication.py",
                b"def verify_token(token):\n    return bool(token)\n\n\ndef logout():\n    return None\n",
            ),
            Modify(b"src/users.py", b"from authentication import verify_token\n"),
        ),  # fmt: skip
        ghosts=("src/auth.py",),
        statuses={"src/auth.py": "ghost"},
    ),
    "e20_ghost_deletion": Example(
        E20_BASE,
        {_e("src/users.py", "src/auth.py"), _e("src/admin.py", "src/auth.py")},
        head=(Delete(b"src/auth.py"),),
        ghosts=("src/auth.py",),
        statuses={"src/auth.py": "ghost"},
    ),
    "e21_merge_kinds": Example(
        {
            "src/a/__init__.py": "",
            "src/a/b/__init__.py": "",
            "src/a/b/c.py": "",
            "src/user.py": E21,
        },
        {
            _e("src/user.py", "src/a/__init__.py", INIT, lines=(2,)),
            _e(
                "src/user.py",
                "src/a/__init__.py",
                basis="conditional",
                reasons=("type-checking",),
                lines=(4,),
            ),
            _e("src/user.py", "src/a/b/c.py", lines=(2,)),
            _e("src/user.py", "src/a/b/__init__.py", INIT, lines=(2,)),
        },
    ),
    "e22_attr_or_submodule": Example(
        {**E8_BASE, "src/app/__init__.py": E8_INIT, "src/app/config.py": ""},
        {
            _e(
                "src/app/api/users.py",
                "src/app/config.py",
                basis="conditional",
                reasons=("attribute-or-submodule",),
            ),  # fmt: skip
            _e("src/app/api/users.py", "src/app/__init__.py", INIT),
        },
    ),
    "e23a_unconfigured_backend": Example(E23, E23_EDGES, {"possibly-internal"}),
    "e23b_init_deleted_in_pr": Example(
        E23, E23_EDGES, {"possibly-internal"}, head=(Delete(b"backend/core/__init__.py"),)
    ),
    "e23c_stdlib_stem": Example(
        {**E23, "myapp/logging.py": "", "backend/billing/log.py": "import logging\n"},
        E23_EDGES,
        {"possibly-internal"},
    ),
}


@pytest.mark.parametrize("row", sorted(EXAMPLES))
def test_ir12_worked_example(row: str, tmp_path: Path) -> None:
    example = EXAMPLES[row]
    base = {path.encode(): text.encode() for path, text in example.files.items()}
    base[b"README.md"] = b"x\n"
    head = list(example.head) or [Modify(b"README.md", b"y\n")]
    built = build(Fixture(f"ir-{row}", base=base, head=head), tmp_path / "repo")
    analysed = _analyse(built, example.config, example.ghosts)
    assert _rows(analysed.result) == example.edges
    assert example.codes <= _codes(analysed.result) | {
        d.code.value for d in analysed.layout.diagnostics
    }
    statuses = {n.path.value: n.status for n in analysed.result.graph.nodes}
    for path, status in example.statuses.items():
        assert statuses[path] == status
    if row.startswith("e19"):
        assert [d.path for d in analysed.layout.diagnostics] == [RepoPath("src/a.py")]
    if row.startswith("e23"):
        [match] = [p for p in analysed.result.possibly_internal if p.name == "core"]
        assert (match.strength, match.candidates) == ("strong", ("backend/core",))
        assert not [p for p in analysed.result.possibly_internal if p.name == "logging"]
    if row.startswith("e17"):
        sites = analysed.outcomes[RepoPath("src/loader.py")].flags.dynamic_sites
        assert sites == (6, 7)  # computed names: dynamic-import, no edge


def test_every_worked_example_has_a_case() -> None:
    numbers = {int(row[1:3]) for row in EXAMPLES}
    assert numbers == set(range(1, 24))


# --- no false internal resolution across every catalogue fixture ---------------------------


def test_no_import_reaches_a_file_by_any_other_name(repo: Callable[[str], BuiltRepo]) -> None:
    checked = lookalike_imports = lookalike_edges = 0
    for name in sorted(CATALOGUE):
        analysed = _analyse(repo(name))
        bindings = {p: o.flags.bindings for p, o in analysed.outcomes.items()}
        stems = {p.value.rsplit("/", 1)[-1].removesuffix(".py") for p in analysed.outcomes}
        dirs = {part for p in analysed.outcomes for part in p.value.split("/")[:-1]}
        names: dict[RepoPath, set[str]] = {}
        for index in analysed.layout.indexes:
            for dotted, path in (*index.modules, *index.ghosts):
                names.setdefault(path, set()).add(dotted)
        for importer, outcome in sorted(analysed.outcomes.items()):
            for record in outcome.imports:
                found = resolve(record, importer, analysed.layout, bindings=bindings)
                if found.status in (Status.STDLIB, Status.EXTERNAL):
                    assert found.targets == ()
                    if found.module.split(".")[0] in stems | dirs:
                        lookalike_imports += 1
                        lookalike_edges += len(found.targets)
                allowed = {found.module, *(f"{found.module}.{n}" for n in record.names)}
                parts = found.module.split(".")
                allowed |= {".".join(parts[:i]) for i in range(1, len(parts))}
                for target in found.targets:
                    checked += 1
                    assert names[target.path] & allowed, (name, importer, target)
    print(f"G3 no-false-internal: {checked} targets checked, {lookalike_imports} look-alike "
          f"stdlib or external imports, {lookalike_edges} edges from them")  # fmt: skip
    assert checked > 0 and lookalike_imports > 0
    assert lookalike_edges == 0


# --- IMPORT_RESOLUTION §10: unsupported means a diagnostic or nothing, never an edge ------

UNSUPPORTED = {
    "lib/hidden.py": "",
    "lib/extra.pth": "lib\n",
    "lib/extend/other.py": "",
    "src/app/__init__.py": "",
    "src/app/target.py": "",
    "src/app/stubbed.pyi": "",
    "src/app/fast.cpython-311-x86_64-linux-gnu.so": "\x7fELF",
    "src/extend/__init__.py": "__path__ = __import__('pkgutil').extend_path(__path__, __name__)\n",
    "src/syspath.py": "import sys\nsys.path.insert(0, 'lib')\nimport hidden\n",
    "src/sysmodules.py": "import sys\nsys.modules['fake'] = sys\nimport fake\n",
    "src/pth_user.py": "import hidden\n",
    "src/hooks.py": "import sys\nsys.meta_path.insert(0, object())\nimport app.virtual\n",
    "src/pkgutil_user.py": "import extend.other\n",
    "src/computed.py": "import importlib\nname = 'app.target'\nimportlib.import_module(name)\n",
    "src/indirect.py": "import importlib\ngetattr(importlib, 'import_module')('app.target')\n",
    "src/execs.py": "exec('import app.target')\neval('__import__(\"app.target\")')\n",
    "src/entry.py": "from importlib.metadata import entry_points\nentry_points(group='myapp.plugins')\n",
    "src/settings.py": "INSTALLED_APPS = ['app.target']\nTASK = 'app.target.run'\n",
    "src/stubs_user.py": "import app.stubbed\nimport app.fast\n",
    "src/dropper.py": "x = 1\n",
    "pyproject.toml": '[project.entry-points."myapp.plugins"]\ntarget = "app.target:main"\n',
}
UNSUPPORTED_CODES = {  # importer -> diagnostics it must carry (empty: nothing at all)
    "src/syspath.py": set(),  # sys.path edits; .pth files, editable installs, PYTHONPATH alike
    "src/sysmodules.py": set(),
    "src/pth_user.py": set(),
    "src/hooks.py": {"unresolved-internal"},  # import hooks
    "src/pkgutil_user.py": {"unresolved-internal"},  # pkgutil.extend_path: a regular package
    "src/computed.py": {"dynamic-import"},
    "src/indirect.py": set(),  # getattr(importlib, ...)
    "src/execs.py": set(),  # exec and eval of import strings
    "src/entry.py": set(),  # plugin entry points
    "src/settings.py": set(),  # framework string references
    "src/stubs_user.py": {"unresolved-internal"},  # .pyi stubs and compiled extensions
    "src/dropper.py": set(),  # stopped importing in the PR: a changed file, never an edge
}


def test_ir10_unsupported_imports_give_a_diagnostic_or_nothing_never_an_edge(
    tmp_path: Path,
) -> None:
    base = {p.encode(): t.encode("latin-1") for p, t in UNSUPPORTED.items()}
    base[b"src/dropper.py"] = b"import app.target\n"
    built = build(Fixture("ir-unsupported", base=base, head=[Modify(b"src/dropper.py", b"x = 1\n")]),
                  tmp_path / "repo")  # fmt: skip
    analysed = _analyse(built)
    graph = analysed.result.graph
    assert graph.importers_of(RepoPath("src/app/target.py")) == ()
    assert RepoPath("lib/hidden.py") not in {e.dst for _, es in graph.forward for e in es}
    assert RepoPath("lib/extend/other.py") not in {e.dst for _, es in graph.forward for e in es}
    parse_codes = {
        path.value: {d.code.value for d in outcome.diagnostics}
        for path, outcome in analysed.outcomes.items()
    }
    for importer, codes in UNSUPPORTED_CODES.items():
        edges = {e.dst.value for e in graph.edges_from(RepoPath(importer))}
        assert edges <= {"src/app/__init__.py"}, importer  # at most a parent package's init
        found = {
            d.code.value for d in analysed.result.diagnostics if d.path == RepoPath(importer)
        } | parse_codes[importer]
        assert codes <= found, importer
        assert found <= codes | {"possibly-internal"}, importer


# --- 200 shuffles give byte-identical graph JSON -----------------------------------------

SHUFFLED = {
    **{f"src/{k}": v for k, v in {
        "a.py": "import b\n", "b.py": "import a\n", "c.py": "import a\n",
        "pkg/__init__.py": "from .core import Engine\n", "pkg/core.py": "import os\n",
        "use.py": "from pkg import Engine\nimport requests\ntry:\n    import pkg.core\nexcept ImportError:\n    pass\n",
        "app/__init__.py": "config = 1\n", "app/config.py": "", "app/api/__init__.py": "from . import users\n",
        "app/api/users.py": "from .. import config\nfrom ..missing import x\n", "logging.py": "",
        "shadow.py": "import logging\nimport typing\n", "ns/mod.py": "", "nsuse.py": "import ns.mod\nfrom ns import gone\n",
    }.items()},
    "lib/utils.py": "", "src/utils.py": "", "src/uses_utils.py": "import utils\n",
    "backend/core/__init__.py": "", "backend/v.py": "from core import x\n",
}  # fmt: skip
SHUFFLE_CONFIG = RootsConfig(source_roots=("src", "lib"))
COMMIT = Sha("0" * 40)


def _graph_json(order: list[str]) -> bytes:
    paths = [RepoPath(p) for p in order]
    outcomes = {RepoPath(p): extract_imports(ast.parse(SHUFFLED[p])) for p in reversed(order)}
    layout = build_layout(paths, SHUFFLE_CONFIG)
    result = build_graph(paths, outcomes, layout, other_snapshot=list(reversed(paths)))
    text = render_json(
        COMMIT, layout.shared_roots, result.graph, result.unresolved, result.diagnostics
    )
    return text.encode("utf-8")


BASELINE = _graph_json(sorted(SHUFFLED))


@settings(max_examples=200)
@given(st.permutations(sorted(SHUFFLED)))
def test_200_shuffles_give_byte_identical_graph_json(order: list[str]) -> None:
    assert _graph_json(order) == BASELINE


def test_the_shuffled_tree_exercises_every_kind_of_result() -> None:
    import json

    payload = json.loads(BASELINE)
    assert {e["basis"] for e in payload["edges"]} == {"confirmed", "conditional"}
    assert {e["kind"] for e in payload["edges"]} == {"import", "package-init"}
    assert payload["cycles"] and payload["unresolved"]
    codes = {d["code"] for d in payload["diagnostics"]}
    assert {"ambiguous-module", "shadows-stdlib", "namespace-open", "possibly-internal"} <= codes


# --- monorepo: no edge crosses projects unless configuration says so ---------------------

MONOREPO = {
    "libs/common/src/shared.py": "",
    "services/api/src/utils.py": "",
    "services/api/src/handler.py": "import utils\nimport shared\nimport job\n",
    "services/worker/src/utils.py": "",
    "services/worker/src/job.py": "import utils\nimport shared\nimport handler\n",
}
MONOREPO_CONFIG = RootsConfig(
    source_roots=("libs/common/src",),
    projects=(Project("api", ("services/api/src",)), Project("worker", ("services/worker/src",))),
)


def test_no_edge_crosses_projects_except_into_shared_roots() -> None:
    paths = [RepoPath(p) for p in MONOREPO]
    outcomes = {RepoPath(p): extract_imports(ast.parse(t)) for p, t in MONOREPO.items()}
    layout = build_layout(paths, MONOREPO_CONFIG)
    result = build_graph(paths, outcomes, layout)
    rows = _rows(result)
    assert {(s, d) for s, d, *_ in rows} == {
        ("services/api/src/handler.py", "services/api/src/utils.py"),
        ("services/api/src/handler.py", "libs/common/src/shared.py"),
        ("services/worker/src/job.py", "services/worker/src/utils.py"),
        ("services/worker/src/job.py", "libs/common/src/shared.py"),
    }
    for src, dst, *_ in rows:
        same = layout.project_of(RepoPath(src)) == layout.project_of(RepoPath(dst))
        assert same or dst.startswith("libs/common/src/")
    other = [d for d in result.diagnostics if d.code is Code.OTHER_PROJECT]
    assert sorted((d.path.value, d.line) for d in other if d.path) == [
        ("services/api/src/handler.py", 3),
        ("services/worker/src/job.py", 3),
    ]
