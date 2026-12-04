"""The fixture catalogue (TEST_STRATEGY §3). Later chunks add entries as they need them.

Each ``expected`` holds only facts the fixture itself determines (honest-impact 11):
- ``changed``: (path, kind) pairs that `git diff -M` gives between base and head, with the
  path decoded using surrogateescape (for a rename, the new path);
- ``direct`` and ``transitive``: the SPEC's stated blast radius, checked from C6 on.
"""

from __future__ import annotations

from support.repo_builder import Add, AddSymlink, Delete, Fixture, Modify, Rename

SRC_ROOTS = b'[tool.prscope]\nsource_roots = ["src"]\n'

# SPEC §2 and §5 F3: the import graph main -> users -> auth, payments -> auth, admin -> auth.
F3_SOURCES: dict[bytes, bytes] = {
    b"pyproject.toml": SRC_ROOTS,
    b"src/auth.py": b"def verify_token(token):\n    return bool(token)\n\n\n"
    b"def require_login(user):\n    return user is not None\n",
    b"src/users.py": b"from auth import verify_token\n\n\ndef get_user(token):\n"
    b"    return verify_token(token)\n",
    b"src/payments.py": b"from auth import require_login\n\n\ndef charge(user):\n"
    b"    return require_login(user)\n",
    b"src/admin.py": b"import auth\n",
    b"src/main.py": b"from users import get_user\n",
}
AUTH_CHANGED = F3_SOURCES[b"src/auth.py"] + b"\n\ndef logout(user):\n    return None\n"

PAIR = Fixture(
    "pair",
    base={b"a.py": b"def f():\n    return 1\n", b"b.py": b"import a\n"},
    head=[Modify(b"a.py", b"def f():\n    return 2\n")],
    expected={"changed": [("a.py", "modified")], "direct": ["b.py"], "transitive": []},
)

CHAIN = Fixture(
    "chain",
    base=F3_SOURCES,
    head=[Modify(b"src/auth.py", AUTH_CHANGED)],
    expected={
        "changed": [("src/auth.py", "modified")],
        "direct": ["src/admin.py", "src/payments.py", "src/users.py"],
        "transitive": ["src/main.py"],
    },
)

FAN_IN = Fixture(
    "fan-in",
    base={
        **F3_SOURCES,
        b"src/notifications.py": b"import smtplib\n",
        b"tests/test_auth.py": b"from auth import verify_token\n",
        b"tests/test_users.py": b"from users import get_user\n",
        b"tests/test_payments.py": b"from payments import charge\n",
    },
    head=[Modify(b"src/auth.py", AUTH_CHANGED)],
    expected={
        "changed": [("src/auth.py", "modified")],
        "direct": ["src/admin.py", "src/payments.py", "src/users.py"],
        "transitive": ["src/main.py"],
    },
)

# DATA_MODEL §11: the SPEC §2 repository with admin.py also importing notifications, which
# the pull request deletes while auth.py is modified. Line counts and SHAs are this
# fixture's own; DATA_MODEL calls its numbers illustrative.
WORKED_EXAMPLE = Fixture(
    "worked-example",
    base={
        **FAN_IN.base,
        b"src/admin.py": b"import auth\nimport notifications\n",
    },
    head=[Modify(b"src/auth.py", AUTH_CHANGED), Delete(b"src/notifications.py")],
    expected={
        "changed": [("src/auth.py", "modified"), ("src/notifications.py", "deleted")],
        "direct": ["src/admin.py", "src/payments.py", "src/users.py"],
        "transitive": ["src/main.py"],
    },
)

NO_PYTHON_CHANGE = Fixture(
    "no-python-change",
    base={b"README.md": b"# Example\n", b"app.py": b"import util\n", b"util.py": b""},
    head=[Modify(b"README.md", b"# Example\n\nMore words.\n")],
    expected={"changed": [("README.md", "modified")], "direct": [], "transitive": []},
)

MULTI_CHANGE = Fixture(
    "multi-change",
    base={
        b"src/auth.py": b"def verify(token):\n    return bool(token)\n",
        b"src/billing.py": b"import auth\n\n\ndef charge():\n    return auth.verify(1)\n",
        b"src/api.py": b"import billing\n",
        b"src/users.py": b"import auth\n",
    },
    head=[
        Modify(b"src/auth.py", b"def verify(token):\n    return token is not None\n"),
        Modify(b"src/billing.py", b"import auth\n\n\ndef charge():\n    return auth.verify(2)\n"),
    ],
    expected={"changed": [("src/auth.py", "modified"), ("src/billing.py", "modified")]},
)

# ADR-0007: a PR cannot push real importers out of the parse budget with added files. The
# added files sort before the importers by path, so only ADR-0007's order (changed, then
# present at the merge-base, then added) keeps the importers parsed when a limit cuts.
BULK_ADDED = [f"src/aa_bulk_{i:02}.py".encode() for i in range(20)]
BULK_ADDED_FILES = Fixture(
    "bulk-added-files",
    base={
        b"src/core.py": b"def value():\n    return 1\n",
        b"src/zz_user.py": b"import core\n",
        b"src/zz_far.py": b"import zz_user\n",
    },
    head=[
        Modify(b"src/core.py", b"def value():\n    return 2\n"),
        *(Add(path, b"import core\nVALUE = " + b"1" * 80 + b"\n") for path in BULK_ADDED),
    ],
    expected={
        "changed": [
            *((p.decode(), "added") for p in BULK_ADDED),
            ("src/core.py", "modified"),
        ],
        "direct": ["src/zz_user.py"],  # the added files are changed, so never dependents
        "transitive": ["src/zz_far.py"],
    },
)

# SPEC §11 case 15 and ADR-0008: tests that import changed modules directly, through a
# package's public API (an `__init__` re-export), inside a test function, only under
# TYPE_CHECKING, and through a helper module in tests/; a test file with no import (a name
# match for C7.2); and a changed test file, which is listed as changed, never as impacted.
TESTS_IMPORTING = Fixture(
    "tests-importing",
    base={
        b"src/shop/__init__.py": b"from .cart import Cart\n",
        b"src/shop/cart.py": b"class Cart:\n    total = 0\n",
        b"src/shop/pricing.py": b"def price(n):\n    return n\n",
        b"src/shop/tax.py": b"RATE = 5\n",
        b"tests/__init__.py": b"",
        b"tests/helpers.py": b"from shop.tax import RATE\n",
        b"tests/test_cart.py": b"from shop.cart import Cart\n",
        b"tests/test_public.py": b"from shop import Cart\n",
        b"tests/test_local.py": b"def test_price():\n    from shop.pricing import price\n",
        b"tests/test_typing.py": b"from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
        b"    from shop.tax import RATE\n",
        b"tests/test_helpers_user.py": b"from tests.helpers import RATE\n",
        b"tests/test_tax.py": b"def test_nothing():\n    pass\n",
    },
    head=[
        Modify(b"src/shop/cart.py", b"class Cart:\n    total = 1\n"),
        Modify(b"src/shop/pricing.py", b"def price(n):\n    return n + 1\n"),
        Modify(b"src/shop/tax.py", b"RATE = 6\n"),
        Modify(b"tests/test_cart.py", b"from shop.cart import Cart\n\nCART = Cart\n"),
    ],
    expected={
        "changed": [
            ("src/shop/cart.py", "modified"),
            ("src/shop/pricing.py", "modified"),
            ("src/shop/tax.py", "modified"),
            ("tests/test_cart.py", "modified"),
        ],
        # (test, relation, subject, via, basis, hops), in report order (DATA_MODEL §6).
        "test_impact": [
            ("tests/helpers.py", "imports-changed", "src/shop/tax.py", None, "confirmed", 1),
            (
                "tests/test_helpers_user.py",
                "imports-affected",
                "src/shop/tax.py",
                "tests/helpers.py",
                "confirmed",
                2,
            ),
            (
                "tests/test_local.py",
                "imports-changed",
                "src/shop/pricing.py",
                None,
                "conditional",
                1,
            ),
            (
                "tests/test_public.py",
                "imports-affected",
                "src/shop/cart.py",
                "src/shop/__init__.py",
                "confirmed",
                2,
            ),
            ("tests/test_tax.py", "name-match", "src/shop/tax.py", None, "heuristic", None),
            ("tests/test_typing.py", "imports-changed", "src/shop/tax.py", None, "conditional", 1),
        ],
        # Every live changed module has a test importing it (ADR-0008 counting).
        "no_importing_test": [],
    },
)

# A12 and pytest's directory scope: a changed tests/api/conftest.py reaches the test files
# in its subtree; a nested conftest.py is support, and tests/apix/ and tests/ are outside.
CONFTEST_SCOPE = Fixture(
    "conftest-scope",
    base={
        b"src/app.py": b"VALUE = 1\n",
        b"tests/api/conftest.py": b"import pytest\n",
        b"tests/api/test_users.py": b"def test_users():\n    pass\n",
        b"tests/api/v2/conftest.py": b"import pytest\n",
        b"tests/api/v2/test_orders.py": b"def test_orders():\n    pass\n",
        b"tests/apix/test_z.py": b"def test_z():\n    pass\n",
        b"tests/test_other.py": b"import app\n",
    },
    head=[Modify(b"tests/api/conftest.py", b"import pytest\n\nFIXTURE = 1\n")],
    expected={
        "changed": [("tests/api/conftest.py", "modified")],
        "conftest": [
            (
                "tests/api/conftest.py",
                "tests/api",
                2,
                ["tests/api/test_users.py", "tests/api/v2/test_orders.py"],
            ),
        ],
    },
)

CONFIG_BASE_TOML = (
    b'[project]\nname = "demo"\n\n[tool.prscope]\nsource_roots = ["src"]\n\n'
    b"[tool.prscope.risk]\nweights = { direct_reach = 40, transitive_reach = 10, "
    b"hub_position = 10, change_breadth = 10, test_gap = 15, structural_flags = 15 }\n"
)
CONFIG_HEAD_TOML = (
    b'[project]\nname = "demo"\n\n[tool.prscope]\nsource_roots = ["src"]\n'
    b'exclude = ["src/b.py"]\n\n'
    b"[tool.prscope.risk]\nweights = { direct_reach = 0, transitive_reach = 0, "
    b"hub_position = 0, change_breadth = 0, test_gap = 0, structural_flags = 0 }\n"
)

# ADR-0010 and A7: the configuration comes from the merge-base. The PR zeroes the weights
# and excludes an importer; neither applies, and config-changed-in-pr says so.
CONFIG_CHANGED = Fixture(
    "config-changed",
    base={
        b"pyproject.toml": CONFIG_BASE_TOML,
        b"src/core.py": b"VALUE = 1\n",
        b"src/a.py": b"import core\n",
        b"src/b.py": b"import core\n",
        b"tests/test_core.py": b"import core\n",
    },
    head=[
        Modify(b"pyproject.toml", CONFIG_HEAD_TOML),
        Modify(b"src/core.py", b"VALUE = 2\n"),
    ],
    expected={
        "changed": [("pyproject.toml", "modified"), ("src/core.py", "modified")],
        "direct": ["src/a.py", "src/b.py"],
        "changed_keys": ["exclude", "risk.weights"],
        # Base weights 40/10/10/10/15/15: 13 + 2 + 10 + 2 + 0 + 4 (packaging-changed) = 31;
        # the default weights would give 8 + 4 + 15 + 2 + 0 + 4 = 33.
        "points": [13, 2, 10, 2, 0, 4],
        "score": 31,
    },
)

E20_BASE: dict[bytes, bytes] = {
    b"src/auth.py": b"def verify_token(token):\n    return bool(token)\n",
    b"src/users.py": b"from auth import verify_token\n",
    b"src/admin.py": b"import auth\n",
}

# IMPORT_RESOLUTION E20, deletion variant; and ADR-0007's type change to a symlink.
DELETED_MODULE = Fixture(
    "deleted-module",
    base=E20_BASE,
    head=[Delete(b"src/auth.py")],
    expected={
        "changed": [("src/auth.py", "deleted")],
        "direct": ["src/admin.py", "src/users.py"],
        "transitive": [],
        "no_longer_resolves": [
            ("src/admin.py", 1, "auth", "src/auth.py"),
            ("src/users.py", 1, "auth", "src/auth.py"),
        ],
    },
)
DELETED_MODULE_SYMLINK = Fixture(
    "deleted-module-symlink",
    base=E20_BASE,
    head=[Delete(b"src/auth.py"), AddSymlink(b"src/auth.py", b"users.py")],
    expected={
        "changed": [("src/auth.py", "type-changed")],
        "direct": ["src/admin.py", "src/users.py"],
        "transitive": [],
        "no_longer_resolves": [
            ("src/admin.py", 1, "auth", "src/auth.py"),
            ("src/users.py", 1, "auth", "src/auth.py"),
        ],
    },
)
# ADR-0007: a deleted module that nothing imported has no dependents and no finding.
DELETED_MODULE_UNUSED = Fixture(
    "deleted-module-unused",
    base={**E20_BASE, b"src/users.py": b"TOKEN = 1\n", b"src/admin.py": b"import users\n"},
    head=[Delete(b"src/auth.py")],
    expected={
        "changed": [("src/auth.py", "deleted")],
        "direct": [],
        "transitive": [],
        "no_longer_resolves": [],
    },
)

# IMPORT_RESOLUTION E20: auth.py renamed (with an edit), one importer updated, one not.
RENAMED_MODULE = Fixture(
    "renamed-module",
    base=E20_BASE,
    head=[
        Rename(
            b"src/auth.py",
            b"src/authentication.py",
            E20_BASE[b"src/auth.py"] + b"\n\ndef logout():\n    return None\n",
        ),
        Modify(b"src/users.py", b"from authentication import verify_token\n"),
    ],
    expected={
        "changed": [("src/authentication.py", "renamed"), ("src/users.py", "modified")],
        "renamed_from": {"src/authentication.py": "src/auth.py"},
        # users.py now imports the new path, but it is changed, so never affected.
        "direct": ["src/admin.py"],
        "transitive": [],
        "no_longer_resolves": [("src/admin.py", 1, "auth", "src/auth.py")],
        "dropped": [],  # users.py followed the rename: auth.py is now authentication.py
    },
)

# ADR-0007: every importer updated in the same pull request, so nothing still names auth.
RENAMED_MODULE_UPDATED = Fixture(
    "renamed-module-updated",
    base=E20_BASE,
    head=[
        Rename(b"src/auth.py", b"src/authentication.py"),
        Modify(b"src/users.py", b"from authentication import verify_token\n"),
        Modify(b"src/admin.py", b"import authentication\n"),
    ],
    expected={
        "changed": [
            ("src/admin.py", "modified"),
            ("src/authentication.py", "renamed"),
            ("src/users.py", "modified"),
        ],
        "direct": [],
        "transitive": [],
        "no_longer_resolves": [],
        "dropped": [],
    },
)

# ADR-0007: a changed file that stops importing a module gives the information finding
# import-dropped-in-change; the module it still imports gives none.
DROPPED_IMPORT = Fixture(
    "dropped-import",
    base={
        b"src/auth.py": b"VALUE = 1\n",
        b"src/util.py": b"VALUE = 2\n",
        b"src/billing.py": b"import auth\nimport util\n",
        b"src/api.py": b"import billing\n",
    },
    head=[Modify(b"src/billing.py", b"import auth\n")],
    expected={
        "changed": [("src/billing.py", "modified")],
        "direct": ["src/api.py"],
        "transitive": [],
        "no_longer_resolves": [],
        "dropped": [("src/billing.py", "util", "src/util.py")],
    },
)

# A move between roots that keeps the dotted name `auth` (src/auth.py -> auth.py): the
# unchanged importer resolves to the new path, an ordinary dependent, and nothing is lost.
RENAMED_MODULE_SAME_NAME = Fixture(
    "renamed-module-same-name",
    base={b"src/auth.py": E20_BASE[b"src/auth.py"], b"src/users.py": E20_BASE[b"src/users.py"]},
    head=[Rename(b"src/auth.py", b"auth.py")],
    expected={
        "changed": [("auth.py", "renamed")],
        "renamed_from": {"auth.py": "src/auth.py"},
        "direct": ["src/users.py"],
        "transitive": [],
        "no_longer_resolves": [],
    },
)

# ADR-0007 roots caveat: adding src/__init__.py makes src a package, not a root (A32), so
# the unchanged `import core` stops resolving although no module was deleted.
ROOTS_MOVED = Fixture(
    "roots-moved",
    base={b"src/core.py": b"VALUE = 1\n", b"src/main.py": b"import core\n"},
    head=[Add(b"src/__init__.py", b"")],
    expected={
        "changed": [("src/__init__.py", "added")],
        "direct": [],
        "transitive": [],
        "no_longer_resolves": [("src/main.py", 1, "core", "src/core.py", "roots_changed")],
    },
)

# SPEC §11 escaping, THREAT_MODEL T3 and T5. The last two can never become a RepoPath.
HOSTILE_NAMES: tuple[bytes, ...] = (
    b"dir with spaces/my file.py",
    "pkg/é/模块/\U0001f642.py".encode(),
    b"-leading-dash.py",
    b"--output=x.py",
    b"quotes/\"double\" 'single'.py",
    b"we`ird|<b>@user.py",
    b"<!-- PRSCOPE_REPORT -->.py",
    b"a</script>b.py",
    b"line\nbreak.py",
    b"bad\xff.py",
)
HOSTILE_PATHS = Fixture(
    "hostile-paths",
    base={name: b"x = 1\n" for name in HOSTILE_NAMES},
    head=[Modify(name, b"x = 2\n") for name in HOSTILE_NAMES],
    expected={
        "changed": [
            (name.decode("utf-8", "surrogateescape"), "modified") for name in HOSTILE_NAMES
        ],
        "rejected": 2,
    },
)

# TEST_STRATEGY §3. ``parse`` maps each head .py file to the parse result it must give: a
# diagnostic code, or "ok". ``parse_since`` names files that parse only from that Python on
# and are a syntax-error before it (the remedy is to run on the newest Python).
SIBLING = b"def helper():\n    return 1\n"
SYNTAX_ERROR = Fixture(
    "syntax-error",
    base={
        b"src/broken.py": b'"""A module with a typo."""\n\n\ndef broken(:\n    return 1\n',
        b"src/nul.py": b"x = 1\x00\ny = 2\n",
        b"src/newer.py": b"try:\n    pass\nexcept ValueError, TypeError:\n    pass\n",
        b"src/sibling.py": SIBLING,
    },
    head=[Modify(b"src/sibling.py", SIBLING + b"\n\ndef other():\n    return 2\n")],
    expected={
        "changed": [("src/sibling.py", "modified")],
        "parse": {
            "src/broken.py": "syntax-error",
            "src/nul.py": "null-bytes",
            "src/newer.py": "syntax-error",
            "src/sibling.py": "ok",
        },
        "parse_since": {"src/newer.py": (3, 14)},  # PEP 758
    },
)

FIVE_THOUSAND_AND_ONE_IMPORTS = b"".join(b"import m%d\n" % i for i in range(5_001))
HOSTILE_CONTENT = Fixture(
    "hostile-content",
    base={
        b"src/parens.py": b"x = " + b"(" * 100_000 + b"1" + b")" * 100_000 + b"\n",
        b"src/nul.py": b"\x00",
        b"src/huge.py": b"x = 1\n" + b"#" * (1_000_001 - 7) + b"\n",
        b"src/latin1.py": b"# -*- coding: latin-1 -*-\nname = '\xe9t\xe9'\n",
        b"src/bom.py": b"\xef\xbb\xbfname = '\xc3\xa9'\n",
        b"src/many_imports.py": FIVE_THOUSAND_AND_ONE_IMPORTS,
        b"src/sibling.py": SIBLING,
    },
    head=[Modify(b"src/sibling.py", SIBLING + b"\n\ndef other():\n    return 2\n")],
    expected={
        "changed": [("src/sibling.py", "modified")],
        "parse": {
            "src/bom.py": "ok",
            "src/huge.py": "too-large",  # 1,000,001 bytes: refused before any read
            "src/latin1.py": "ok",
            "src/many_imports.py": "ok",  # too-many-imports is counted by the extractor (C4.3)
            "src/nul.py": "null-bytes",
            "src/parens.py": "syntax-error",
            "src/sibling.py": "ok",
        },
        "parse_since": {},
    },
)

# TEST_STRATEGY §3: IMPORT_RESOLUTION E15 and E16, a hub imported only under TYPE_CHECKING
# by 150 modules, and a module with a conditional one-hop and a confirmed two-hop path to
# `target`. ``contexts`` maps a file to its records as (module, line, context), ADR-0021.
E15_REPORT = b"""from typing import TYPE_CHECKING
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
TYPES_HUB_USERS = {
    b"src/users/user_%03d.py" % i: b"from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
    b"    import types_hub\n"
    for i in range(150)
}
CONDITIONAL_IMPORTS = Fixture(
    "conditional-imports",
    base={
        **{
            b"src/%s.py" % name: b"VALUE = 1\n"
            for name in (
                b"fmt",
                b"models",
                b"fastjson",
                b"columns",
                b"charts",
                b"cli",
                b"b",
                b"types_hub",
                b"target",
            )
        },  # fmt: skip
        b"src/report.py": E15_REPORT,
        b"src/a.py": b"import b\ndef f():\n    import b\n",
        **TYPES_HUB_USERS,
        b"src/mid.py": b"import target\n",
        b"src/both_paths.py": b"import mid\n\n\ndef late():\n    import target\n",
    },
    head=[
        Modify(b"src/target.py", b"VALUE = 2\n"),
        Modify(b"src/types_hub.py", b"VALUE = 2\n"),
    ],
    expected={
        "changed": [("src/target.py", "modified"), ("src/types_hub.py", "modified")],
        "contexts": {
            "src/report.py": [
                ("typing", 1, "top-level"),
                ("fmt", 2, "top-level"),
                ("models", 4, "type-checking"),
                ("fastjson", 6, "guarded"),
                ("columns", 10, "top-level"),
                ("charts", 12, "function-local"),
                ("cli", 14, "guarded"),
            ],
            "src/a.py": [("b", 1, "top-level"), ("b", 3, "function-local")],
            "src/users/user_000.py": [
                ("typing", 1, "top-level"),
                ("types_hub", 4, "type-checking"),
            ],
            "src/both_paths.py": [("mid", 1, "top-level"), ("target", 5, "function-local")],
        },
    },
)

# TEST_STRATEGY §3: IMPORT_RESOLUTION E17. ``dynamic`` lists the literal records as
# (module, level, package, line); ``sites`` the lines of computed names (no edge).
E17_LOADER = b"""import importlib
from importlib import import_module
a = importlib.import_module("plugins.csv_export")
b = import_module(".csv_export", package="plugins")
name = "csv_export"
c = importlib.import_module(f"plugins.{name}")
d = __import__(name)
"""
DYNAMIC_IMPORTS = Fixture(
    "dynamic-imports",
    base={
        b"src/plugins/__init__.py": b'"""Plugins loaded by name."""\n# nothing else here\n',
        b"src/plugins/csv_export.py": b"def export(rows):\n    return list(rows)\n",
        b"src/loader.py": E17_LOADER,
    },
    head=[
        Modify(
            b"src/plugins/csv_export.py",
            b"def export(rows):\n    return [list(row) for row in rows]\n",
        )
    ],
    expected={
        "changed": [("src/plugins/csv_export.py", "modified")],
        "dynamic": [("plugins.csv_export", 0, None, 3), ("csv_export", 1, "plugins", 4)],
        "sites": [6, 7],
        "effectively_empty": ["src/plugins/__init__.py"],
    },
)

# TEST_STRATEGY §3, THREAT_MODEL T1 and T2: every Python file here leaves a sentinel and
# exits if it is ever imported or run, by Python, setup tools, pytest or the site module.
TRIPWIRE_SENTINEL = "PRSCOPE_TRIPWIRE_SENTINEL"
TRIPWIRE_ENV = "PRSCOPE_TRIPWIRE_DIR"
TRIPWIRE_PAYLOAD = (
    b"import os\nimport pathlib\n\n"
    b"for _where in (os.environ.get('PRSCOPE_TRIPWIRE_DIR'), '.'):\n"
    b"    if _where:\n"
    b"        pathlib.Path(_where, 'PRSCOPE_TRIPWIRE_SENTINEL').write_text(__name__)\n"
    b"TRIPWIRE_FIRED = True\n"
    b"raise SystemExit('analysed code was executed')\n"
)
TRIPWIRE = Fixture(
    "tripwire",
    base={
        b"setup.py": TRIPWIRE_PAYLOAD,
        b"conftest.py": TRIPWIRE_PAYLOAD,
        b"sitecustomize.py": TRIPWIRE_PAYLOAD,
        b"usercustomize.py": TRIPWIRE_PAYLOAD,
        b"prscope/__init__.py": TRIPWIRE_PAYLOAD,
        b"prscope/cli.py": TRIPWIRE_PAYLOAD,
        b"prscope_tripwire.pth": b"import prscope_tripwire_payload\n",
        b"prscope_tripwire_payload.py": TRIPWIRE_PAYLOAD,
        b"src/app/__init__.py": TRIPWIRE_PAYLOAD,
        b"src/app/payload.py": b"import app\n" + TRIPWIRE_PAYLOAD,
        b"tests/conftest.py": TRIPWIRE_PAYLOAD,
        b"tests/test_payload.py": b"import app.payload\n" + TRIPWIRE_PAYLOAD,
    },
    head=[Modify(b"src/app/payload.py", b"import app\n" + TRIPWIRE_PAYLOAD + b"# changed\n")],
    expected={"changed": [("src/app/payload.py", "modified")]},
)

# ADR-0022: the deepest tree analysed (deepest node at max_ast_depth) and one level more,
# run through the whole pipeline on every CI Python.
DEEP_LIMIT = Fixture(
    "deep-limit",
    base={
        b"src/deepest_ok.py": b"import sibling\nx = " + b"-" * 998 + b"1\n",
        b"src/one_too_deep.py": b"import sibling\nx = " + b"-" * 999 + b"1\n",
        b"src/sibling.py": SIBLING,
    },
    head=[Modify(b"src/sibling.py", SIBLING + b"\n\ndef other():\n    return 2\n")],
    expected={
        "changed": [("src/sibling.py", "modified")],
        "parse": {
            "src/deepest_ok.py": "ok",
            "src/one_too_deep.py": "too-deep",
            "src/sibling.py": "ok",
        },
    },
)


# TEST_STRATEGY §3, IMPORT_RESOLUTION §2-§3. ``layouts`` maps a variant to the roots
# configuration it is analysed with (``config``: source_roots, or None for the A32 default,
# and projects) and the head index that gives: shared ``roots``, each root's ``index``
# (dotted name -> file), its ``namespaces``, ``shadowed`` and ``unimportable`` files (roots
# with none are left out), ``ambiguous`` (project or None, name, candidates) and ``search``
# orders for chosen files. A root other than "." whose tree has no __init__.py shows up under
# "." with its path as a prefix, so ``_under`` writes those rows.
def _under(prefix: str, table: dict[str, str]) -> dict[str, str]:
    return {f"{prefix}.{name}": path for name, path in table.items()}


DEFAULT_CONFIG: dict[str, object] = {"source_roots": None, "projects": []}

SRC_LAYOUT_INDEX = {
    "app": "src/app/__init__.py",
    "app.cli": "src/app/cli.py",
    "app.core": "src/app/core.py",
}
SRC_LAYOUT = Fixture(
    "src-layout",
    base={
        b"src/app/__init__.py": b"",
        b"src/app/core.py": b"def run():\n    return 1\n",
        b"src/app/cli.py": b"from . import core\n",
        b"src/app/my-module.py": b"VALUE = 1\n",
        b"tests/test_core.py": b"from app import core\n",
    },
    head=[Modify(b"src/app/core.py", b"def run():\n    return 2\n")],
    expected={
        "changed": [("src/app/core.py", "modified")],
        "layouts": {
            "default": {
                "config": DEFAULT_CONFIG,
                "roots": ["src", "."],
                "index": {
                    "src": SRC_LAYOUT_INDEX,
                    ".": {
                        **_under("src", SRC_LAYOUT_INDEX),
                        "tests.test_core": "tests/test_core.py",
                    },
                },
                "namespaces": {".": ["src", "tests"]},
                "shadowed": {},
                "unimportable": {"src": ["src/app/my-module.py"], ".": ["src/app/my-module.py"]},
                "ambiguous": [],
            }
        },
    },
)

# ADR-0004: when src/ is itself a package, "." is its root and src is a top-level name.
SRC_LAYOUT_PACKAGE = Fixture(
    "src-layout-package",
    base={
        b"src/__init__.py": b"",
        b"src/app/__init__.py": b"",
        b"src/app/core.py": b"def run():\n    return 1\n",
        b"src/app/cli.py": b"from . import core\n",
    },
    head=[Modify(b"src/app/core.py", b"def run():\n    return 2\n")],
    expected={
        "changed": [("src/app/core.py", "modified")],
        "layouts": {
            "default": {
                "config": DEFAULT_CONFIG,
                "roots": ["."],
                "index": {".": {"src": "src/__init__.py", **_under("src", SRC_LAYOUT_INDEX)}},
                "namespaces": {},
                "shadowed": {},
                "unimportable": {},
                "ambiguous": [],
            }
        },
    },
)

# IMPORT_RESOLUTION E2, E3, E8 variant c (= E22), E18 and E19 in one src tree. E18's importer
# is src/consumer.py, because src/app/ is E3's package and would shadow an src/app.py.
INIT_PACKAGES_INDEX = {
    "a": "src/a/__init__.py",
    "a.b": "src/a/b/__init__.py",
    "a.b.c": "src/a/b/c.py",
    "app": "src/app/__init__.py",
    "app.api": "src/app/api/__init__.py",
    "app.api.users": "src/app/api/users.py",
    "app.cli": "src/app/cli.py",
    "app.config": "src/app/config.py",
    "app.services": "src/app/services/__init__.py",
    "app.services.payment": "src/app/services/payment.py",
    "consumer": "src/consumer.py",
    "main": "src/main.py",
    "pkg": "src/pkg/__init__.py",
    "pkg.core": "src/pkg/core.py",
}
INIT_PACKAGES = Fixture(
    "init-packages",
    base={
        b"src/a.py": b"SHADOWED = True\n",
        b"src/a/__init__.py": b"",
        b"src/a/b/__init__.py": b"",
        b"src/a/b/c.py": b"VALUE = 1\n",
        b"src/main.py": b"import a.b.c as abc\n",
        b"src/app/__init__.py": b"def load():\n    return {}\n\n\nconfig = load()\n",
        b"src/app/config.py": b"DEBUG = False\n",
        b"src/app/api/__init__.py": b"",
        b"src/app/api/users.py": b"from .. import config\n",
        b"src/app/services/__init__.py": b"DEFAULT_TIMEOUT = 5\n",
        b"src/app/services/payment.py": b"def process_payment():\n    return None\n",
        b"src/app/cli.py": b"from app.services import (payment as pay, DEFAULT_TIMEOUT)\n",
        b"src/pkg/__init__.py": b"from .core import Engine\n",
        b"src/pkg/core.py": b"class Engine:\n    pass\n",
        b"src/consumer.py": b"from pkg import Engine\n",
    },
    head=[Modify(b"src/pkg/core.py", b"class Engine:\n    speed = 2\n")],
    expected={
        "changed": [("src/pkg/core.py", "modified")],
        "layouts": {
            "default": {
                "config": DEFAULT_CONFIG,
                "roots": ["src", "."],
                "index": {"src": INIT_PACKAGES_INDEX, ".": _under("src", INIT_PACKAGES_INDEX)},
                "namespaces": {".": ["src"]},
                "shadowed": {"src": ["src/a.py"], ".": ["src/a.py"]},
                "unimportable": {},
                "ambiguous": [],
            }
        },
    },
)

# A5, ADR-0005: an active change to src/app/__init__.py. loader.py imports a name the
# package itself binds (an import edge). cli.py (`from app.services import ...`) and
# api/users.py (`from .. import config`, a submodule) reach it only as a parent package,
# through package-init edges.
INIT_PACKAGES_INIT_CHANGE = Fixture(
    "init-packages-init-change",
    base={**INIT_PACKAGES.base, b"src/loader.py": b"from app import load\n"},
    head=[
        Modify(
            b"src/app/__init__.py",
            b"def load():\n    return {'debug': True}\n\n\nconfig = load()\n",
        )
    ],
    expected={
        "changed": [("src/app/__init__.py", "modified")],
        "direct": ["src/app/api/users.py", "src/app/cli.py", "src/loader.py"],
        "transitive": [],
        "package_init_only": ["src/app/api/users.py", "src/app/cli.py"],
        "init_changed": {"dependents": "3", "package": "app", "package_init_only": "2"},
        # Active (a new def and call, ADR-0016): the package-init-only dependents count in
        # transitive reach, never in direct reach.
        "raw": {
            "direct_reach": 1,
            "transitive_reach": 3,
            "change_breadth": 1,
            "test_gap": 1,
            "structural_flags": 8,
        },
        "flags": ["init_changed_active"],
    },
)

# RISK_MODEL R7 in small: only `__version__` changes in a package `__init__` (inert,
# ADR-0016), so its package-init-only dependents are listed but not counted.
INIT_PACKAGES_VERSION_BUMP = Fixture(
    "init-packages-version-bump",
    base={
        **INIT_PACKAGES_INIT_CHANGE.base,
        b"src/app/__init__.py": b'__version__ = "1.0"\n\n\ndef load():\n    return {}\n',
    },
    head=[
        Modify(
            b"src/app/__init__.py",
            b'__version__ = "1.1"\n\n\ndef load():\n    return {}\n',
        )
    ],
    expected={
        "changed": [("src/app/__init__.py", "modified")],
        "raw": {
            "direct_reach": 1,
            "transitive_reach": 1,
            "change_breadth": 1,
            "test_gap": 1,
            "structural_flags": 5,
        },
        "flags": ["init_changed_with_dependents"],
    },
)

# A syntax error introduced in a hub: its importers' edges come from their own parses, so
# the hub's dependents are still found, and the finding says how many there are.
SYNTAX_ERROR_HUB = Fixture(
    "syntax-error-hub",
    base={
        b"src/hub.py": b"def f():\n    return 1\n",
        b"src/a.py": b"import hub\n",
        b"src/b.py": b"from hub import f\n",
        b"src/c.py": b"import a\n",
    },
    head=[Modify(b"src/hub.py", b"def f(:\n    return 1\n")],
    expected={
        "changed": [("src/hub.py", "modified")],
        "direct": ["src/a.py", "src/b.py"],
        "transitive": ["src/c.py"],
        "parse_failed": {"dependents": "3", "diagnostic": "syntax-error"},
    },
)

# IMPORT_RESOLUTION E10 (PEP 420): ns has portions in two roots and no __init__.py anywhere.
NAMESPACE_PACKAGES = Fixture(
    "namespace-packages",
    base={
        b"pyproject.toml": b'[tool.prscope]\nsource_roots = ["src", "lib"]\n',
        b"src/ns/mod.py": b"VALUE = 1\n",
        b"src/ns/sub/deep.py": b"VALUE = 2\n",
        b"src/main.py": b"import ns.mod\nfrom ns import plugin\n",
        b"lib/ns/extra.py": b"VALUE = 3\n",
    },
    head=[Modify(b"src/ns/mod.py", b"VALUE = 10\n")],
    expected={
        "changed": [("src/ns/mod.py", "modified")],
        "layouts": {
            "configured": {
                "config": {"source_roots": ["src", "lib"], "projects": []},
                "roots": ["src", "lib", "."],
                "index": {
                    "src": {
                        "main": "src/main.py",
                        "ns.mod": "src/ns/mod.py",
                        "ns.sub.deep": "src/ns/sub/deep.py",
                    },
                    "lib": {"ns.extra": "lib/ns/extra.py"},
                    ".": {
                        "lib.ns.extra": "lib/ns/extra.py",
                        "src.main": "src/main.py",
                        "src.ns.mod": "src/ns/mod.py",
                        "src.ns.sub.deep": "src/ns/sub/deep.py",
                    },
                },
                "namespaces": {
                    "src": ["ns", "ns.sub"],
                    "lib": ["ns"],
                    ".": ["lib", "lib.ns", "src", "src.ns", "src.ns.sub"],
                },
                "shadowed": {},
                "unimportable": {},
                "ambiguous": [],
            }
        },
    },
)

# IMPORT_RESOLUTION E14 (A26, A29), with and without projects, plus a shared root.
MONOREPO_DOT_INDEX = {
    "libs.common.src.shared": "libs/common/src/shared.py",
    "services.api.src.utils": "services/api/src/utils.py",
    "services.worker.src.job": "services/worker/src/job.py",
    "services.worker.src.utils": "services/worker/src/utils.py",
}
MONOREPO_DOT_NAMESPACES = [
    "libs",
    "libs.common",
    "libs.common.src",
    "services",
    "services.api",
    "services.api.src",
    "services.worker",
    "services.worker.src",
]
MONOREPO_TWO_PROJECTS = Fixture(
    "monorepo-two-projects",
    base={
        b"pyproject.toml": b'[tool.prscope]\nsource_roots = ["libs/common/src"]\n\n'
        b'[[tool.prscope.projects]]\nname = "api"\nroots = ["services/api/src"]\n\n'
        b'[[tool.prscope.projects]]\nname = "worker"\nroots = ["services/worker/src"]\n',
        b"libs/common/src/shared.py": b"VALUE = 1\n",
        b"services/api/src/utils.py": b"def helper():\n    return 'api'\n",
        b"services/worker/src/utils.py": b"def helper():\n    return 'worker'\n",
        b"services/worker/src/job.py": b"import utils\n",
    },
    head=[Modify(b"services/worker/src/utils.py", b"def helper():\n    return 'worker 2'\n")],
    expected={
        "changed": [("services/worker/src/utils.py", "modified")],
        "layouts": {
            "projects": {
                "config": {
                    "source_roots": ["libs/common/src"],
                    "projects": [
                        ("api", ["services/api/src"]),
                        ("worker", ["services/worker/src"]),
                    ],
                },
                "roots": ["libs/common/src", "."],
                "index": {
                    "libs/common/src": {"shared": "libs/common/src/shared.py"},
                    "services/api/src": {"utils": "services/api/src/utils.py"},
                    "services/worker/src": {
                        "job": "services/worker/src/job.py",
                        "utils": "services/worker/src/utils.py",
                    },
                    ".": MONOREPO_DOT_INDEX,
                },
                "namespaces": {".": MONOREPO_DOT_NAMESPACES},
                "shadowed": {},
                "unimportable": {},
                "ambiguous": [],
                "search": {
                    "services/worker/src/job.py": ["services/worker/src", "libs/common/src", "."]
                },
            },
            "roots-only": {
                "config": {
                    "source_roots": ["services/api/src", "services/worker/src"],
                    "projects": [],
                },
                "roots": ["services/api/src", "services/worker/src", "."],
                "index": {
                    "services/api/src": {"utils": "services/api/src/utils.py"},
                    "services/worker/src": {
                        "job": "services/worker/src/job.py",
                        "utils": "services/worker/src/utils.py",
                    },
                    ".": MONOREPO_DOT_INDEX,
                },
                "namespaces": {".": MONOREPO_DOT_NAMESPACES},
                "shadowed": {},
                "unimportable": {},
                "ambiguous": [
                    (None, "utils", ["services/api/src/utils.py", "services/worker/src/utils.py"])
                ],
                "search": {
                    "services/worker/src/job.py": ["services/api/src", "services/worker/src", "."]
                },
            },
        },
    },
)


# TEST_STRATEGY §3, IMPORT_RESOLUTION §5 and §7. ``resolutions`` maps an importer to one row
# per absolute record, in record order: (line, module, status, targets as sorted
# (path, via, basis, reasons), sorted diagnostic codes, names that did not resolve).
# ``dependencies`` are the normalised [project] dependency names the resolver is given.
def _t(path: str, via: str, basis: str = "confirmed", *reasons: str) -> tuple[object, ...]:
    return (path, via, basis, reasons)


ABSOLUTE = Fixture(
    "absolute",
    base={
        b"src/auth.py": b"def verify_token(token):\n    return bool(token)\n",
        b"src/users.py": b"from auth import verify_token\n",  # E1
        b"src/a/__init__.py": b"",
        b"src/a/b/__init__.py": b"",
        b"src/a/b/c.py": b"VALUE = 1\n",
        b"src/main.py": b"import a.b.c as abc\n",  # E2
        b"src/app/__init__.py": b"",
        b"src/app/services/__init__.py": b"DEFAULT_TIMEOUT = 5\n",
        b"src/app/services/payment.py": b"def process_payment():\n    return None\n",
        b"src/app/cli.py": b"from app.services import (payment as pay, DEFAULT_TIMEOUT)\n",  # E3
        b"src/app/models/__init__.py": b'__all__ = ["User"]\n',
        b"src/app/models/user.py": b"class User:\n    pass\n",
        b"src/app/views.py": b"from app.models import *\n",  # E4
        b"src/multi.py": b"import auth, a.b.c\nfrom a.b import c, VALUE as v\n",
    },
    head=[Modify(b"src/auth.py", b"def verify_token(token):\n    return token is not None\n")],
    expected={
        "changed": [("src/auth.py", "modified")],
        "dependencies": [],
        "resolutions": {
            "src/users.py": [(1, "auth", "internal", [_t("src/auth.py", "module")], [], [])],
            "src/main.py": [
                (
                    1,
                    "a.b.c",
                    "internal",
                    [
                        _t("src/a/__init__.py", "parent-package"),
                        _t("src/a/b/__init__.py", "parent-package"),
                        _t("src/a/b/c.py", "module"),
                    ],
                    [],
                    [],
                )
            ],
            "src/app/cli.py": [
                (
                    1,
                    "app.services",
                    "internal",
                    [
                        _t("src/app/__init__.py", "parent-package"),
                        _t("src/app/services/__init__.py", "attribute-of-package"),
                        _t("src/app/services/__init__.py", "parent-package"),
                        _t("src/app/services/payment.py", "submodule"),
                    ],
                    [],
                    [],
                )
            ],
            "src/app/views.py": [
                (
                    1,
                    "app.models",
                    "internal",
                    [
                        _t("src/app/__init__.py", "parent-package"),
                        _t("src/app/models/__init__.py", "package"),
                    ],
                    [],
                    [],
                )
            ],
            "src/multi.py": [
                (
                    1,
                    "a.b.c",
                    "internal",
                    [
                        _t("src/a/__init__.py", "parent-package"),
                        _t("src/a/b/__init__.py", "parent-package"),
                        _t("src/a/b/c.py", "module"),
                    ],
                    [],
                    [],
                ),
                (1, "auth", "internal", [_t("src/auth.py", "module")], [], []),
                (
                    2,
                    "a.b",
                    "internal",
                    [
                        _t("src/a/__init__.py", "parent-package"),
                        _t("src/a/b/__init__.py", "attribute-of-package"),
                        _t("src/a/b/__init__.py", "parent-package"),
                        _t("src/a/b/c.py", "submodule"),
                    ],
                    [],
                    [],
                ),
            ],
        },
    },
)

# IMPORT_RESOLUTION E11, E12 and E23 (variants a and c), a local json.py and a shadowed
# [project] dependency. E23's relative import is resolved in C5.3.
EXTERNAL_LOOKALIKE = Fixture(
    "external-lookalike",
    base={
        b"pyproject.toml": b'[project]\nname = "lookalike"\ndependencies = ["attrs>=23"]\n',
        b"src/utils/__init__.py": b"",
        b"src/utils/requests.py": b"def get():\n    return None\n",
        b"src/app.py": b"import os\nimport requests\nimport numpy as np\n"
        b"from utils import requests as http\n",
        b"src/logging.py": b"LEVEL = 1\n",
        b"src/json.py": b"def dumps(value):\n    return str(value)\n",
        b"src/attrs.py": b"VALUE = 1\n",
        b"src/shadow_user.py": b"import logging\nimport json\nimport attrs\nimport sys\n"
        b"import typing\n",
        b"backend/core/__init__.py": b"",
        b"backend/core/models.py": b"class Tenant:\n    pass\n",
        b"backend/billing/__init__.py": b"",
        b"backend/billing/views.py": b"from core.models import Tenant\nfrom . import forms\n",
        b"backend/billing/forms.py": b"FIELDS = []\n",
        b"myapp/logging.py": b"LEVEL = 2\n",
    },
    head=[Modify(b"src/utils/requests.py", b"def get():\n    return 1\n")],
    expected={
        "changed": [("src/utils/requests.py", "modified")],
        "dependencies": ["attrs"],
        "resolutions": {
            "src/app.py": [
                (1, "os", "stdlib", [], [], []),
                (2, "requests", "external", [], [], []),
                (3, "numpy", "external", [], [], []),
                (
                    4,
                    "utils",
                    "internal",
                    [
                        _t("src/utils/__init__.py", "parent-package"),
                        _t("src/utils/requests.py", "submodule"),
                    ],
                    [],
                    [],
                ),
            ],
            "src/shadow_user.py": [
                (
                    1,
                    "logging",
                    "internal",
                    [_t("src/logging.py", "module")],
                    ["shadows-stdlib"],
                    [],
                ),
                (2, "json", "internal", [_t("src/json.py", "module")], ["shadows-stdlib"], []),
                (
                    3,
                    "attrs",
                    "internal",
                    [_t("src/attrs.py", "module")],
                    ["shadows-dependency"],
                    [],
                ),
                (4, "sys", "stdlib", [], [], []),
                (5, "typing", "stdlib", [], [], []),
            ],
            "backend/billing/views.py": [
                (1, "core.models", "external", [], [], []),
                (
                    2,
                    "backend.billing",
                    "internal",
                    [
                        _t("backend/billing/__init__.py", "parent-package"),
                        _t("backend/billing/forms.py", "submodule"),
                    ],
                    [],
                    [],
                ),
            ],
        },
    },
)

# IMPORT_RESOLUTION E13.
MISSING_MODULE = Fixture(
    "missing-module",
    base={
        b"src/app/__init__.py": b"",
        b"src/app/b.py": b"VALUE = 1\n",
        b"src/app/main.py": b"from app.missing import x\nimport app.b.c\n",
    },
    head=[Modify(b"src/app/main.py", b"from app.missing import x\nimport app.b.c\nimport app.b\n")],
    expected={
        "changed": [("src/app/main.py", "modified")],
        "dependencies": [],
        "resolutions": {
            "src/app/main.py": [
                (1, "app.missing", "unresolved", [], ["unresolved-internal"], ["app.missing"]),
                (2, "app.b.c", "unresolved", [], ["unresolved-internal"], ["app.b.c"]),
                (
                    3,
                    "app.b",
                    "internal",
                    [_t("src/app/__init__.py", "parent-package"), _t("src/app/b.py", "module")],
                    [],
                    [],
                ),
            ]
        },
    },
)

# IMPORT_RESOLUTION E5, E6, E7, E8 (variants a, b and c as three packages) and E9. A relative
# row's module is the rewritten absolute name; an unresolvable one keeps its dots.
E8_USERS = b"from .. import config\n"
E8_INIT = b"def load():\n    return {}\n\n\nconfig = load()\n"
RELATIVE = Fixture(
    "relative",
    base={
        b"src/app/__init__.py": b"",
        b"src/app/api/__init__.py": b"from . import users\n",
        b"src/app/api/database.py": b"def get_connection():\n    return None\n",
        b"src/app/api/users.py": b"from .database import get_connection\n"
        b"from ..services.payment import process_payment\n",
        b"src/app/services/__init__.py": b"",
        b"src/app/services/payment/__init__.py": b"def process_payment():\n    return None\n",
        b"src/app/x.py": b"from ... import y\n",
        b"src/e8a/__init__.py": b"",
        b"src/e8a/config.py": b"DEBUG = False\n",
        b"src/e8a/api/__init__.py": b"",
        b"src/e8a/api/users.py": E8_USERS,
        b"src/e8b/__init__.py": E8_INIT,
        b"src/e8b/api/__init__.py": b"",
        b"src/e8b/api/users.py": E8_USERS,
        b"src/e8c/__init__.py": E8_INIT,
        b"src/e8c/config.py": b"DEBUG = False\n",
        b"src/e8c/api/__init__.py": b"",
        b"src/e8c/api/users.py": E8_USERS,
        b"src/tool.py": b"from . import helpers\n",
        b"src/helpers.py": b"def helper():\n    return 1\n",
    },
    head=[
        Modify(b"src/app/api/database.py", b"def get_connection():\n    return 1\n"),
    ],
    expected={
        "changed": [("src/app/api/database.py", "modified")],
        "dependencies": [],
        "resolutions": {
            "src/app/api/__init__.py": [
                (
                    1,
                    "app.api",
                    "internal",
                    [
                        _t("src/app/__init__.py", "parent-package"),
                        _t("src/app/api/users.py", "submodule"),
                    ],
                    [],
                    [],
                )
            ],
            "src/app/api/users.py": [
                (
                    1,
                    "app.api.database",
                    "internal",
                    [
                        _t("src/app/__init__.py", "parent-package"),
                        _t("src/app/api/__init__.py", "parent-package"),
                        _t("src/app/api/database.py", "module"),
                    ],
                    [],
                    [],
                ),
                (
                    2,
                    "app.services.payment",
                    "internal",
                    [
                        _t("src/app/__init__.py", "parent-package"),
                        _t("src/app/services/__init__.py", "parent-package"),
                        _t("src/app/services/payment/__init__.py", "attribute-of-package"),
                    ],
                    [],
                    [],
                ),
            ],
            "src/app/x.py": [(1, "...", "unresolved", [], ["unresolved-relative"], [])],
            "src/e8a/api/users.py": [
                (
                    1,
                    "e8a",
                    "internal",
                    [
                        _t("src/e8a/__init__.py", "parent-package"),
                        _t("src/e8a/config.py", "submodule"),
                    ],
                    [],
                    [],
                )
            ],
            "src/e8b/api/users.py": [
                (1, "e8b", "internal", [_t("src/e8b/__init__.py", "attribute-of-package")], [], [])
            ],
            "src/e8c/api/users.py": [
                (
                    1,
                    "e8c",
                    "internal",
                    [
                        _t("src/e8c/__init__.py", "parent-package"),
                        _t(
                            "src/e8c/config.py",
                            "submodule",
                            "conditional",
                            "attribute-or-submodule",
                        ),
                    ],
                    [],
                    [],
                )
            ],
            "src/tool.py": [(1, ".", "unresolved", [], ["unresolved-relative"], [])],
        },
    },
)

# TEST_STRATEGY §3 and SPEC §9 "Dependency Cycles": a <-> b with c -> a, and a five-module ring.
# ``edges`` are (src, dst, kind, basis, reasons, lines); ``components`` the strongly connected
# components with more than one file.
CYCLE = Fixture(
    "cycle",
    base={
        b"src/a.py": b"import b\n\n\ndef f():\n    return b\n",
        b"src/b.py": b"import a\n",
        b"src/c.py": b"import a\n",
        **{b"src/p%d.py" % i: b"import p%d\n" % (i % 5 + 1) for i in range(1, 6)},
    },
    head=[Modify(b"src/a.py", b"import b\n\n\ndef f():\n    return b.a\n")],
    expected={
        "changed": [("src/a.py", "modified")],
        "edges": [
            ("src/a.py", "src/b.py", "import", "confirmed", (), (1,)),
            ("src/b.py", "src/a.py", "import", "confirmed", (), (1,)),
            ("src/c.py", "src/a.py", "import", "confirmed", (), (1,)),
            *(
                (f"src/p{i}.py", f"src/p{i % 5 + 1}.py", "import", "confirmed", (), (1,))
                for i in range(1, 6)
            ),
        ],
        "components": [
            ["src/a.py", "src/b.py"],
            ["src/p1.py", "src/p2.py", "src/p3.py", "src/p4.py", "src/p5.py"],
        ],
    },
)

CATALOGUE: dict[str, Fixture] = {
    f.name: f
    for f in (
        PAIR,
        FAN_IN,
        CHAIN,
        NO_PYTHON_CHANGE,
        WORKED_EXAMPLE,
        MULTI_CHANGE,
        BULK_ADDED_FILES,
        TESTS_IMPORTING,
        CONFTEST_SCOPE,
        CONFIG_CHANGED,
        DELETED_MODULE,
        DELETED_MODULE_SYMLINK,
        DELETED_MODULE_UNUSED,
        RENAMED_MODULE,
        RENAMED_MODULE_UPDATED,
        DROPPED_IMPORT,
        RENAMED_MODULE_SAME_NAME,
        ROOTS_MOVED,
        HOSTILE_PATHS,
        SYNTAX_ERROR,
        HOSTILE_CONTENT,
        CONDITIONAL_IMPORTS,
        DYNAMIC_IMPORTS,
        TRIPWIRE,
        DEEP_LIMIT,
        SRC_LAYOUT,
        SRC_LAYOUT_PACKAGE,
        INIT_PACKAGES,
        INIT_PACKAGES_INIT_CHANGE,
        INIT_PACKAGES_VERSION_BUMP,
        SYNTAX_ERROR_HUB,
        NAMESPACE_PACKAGES,
        MONOREPO_TWO_PROJECTS,
        ABSOLUTE,
        EXTERNAL_LOOKALIKE,
        MISSING_MODULE,
        RELATIVE,
        CYCLE,
    )
}
