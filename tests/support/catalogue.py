"""The fixture catalogue (TEST_STRATEGY §3). Later chunks add entries as they need them.

Each ``expected`` holds only facts the fixture itself determines (honest-impact 11):
- ``changed``: (path, kind) pairs that `git diff -M` gives between base and head, with the
  path decoded using surrogateescape (for a rename, the new path);
- ``direct`` and ``transitive``: the SPEC's stated blast radius, checked from C6 on.
"""

from __future__ import annotations

from support.repo_builder import AddSymlink, Delete, Fixture, Modify, Rename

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
    expected={"changed": [("src/auth.py", "deleted")]},
)
DELETED_MODULE_SYMLINK = Fixture(
    "deleted-module-symlink",
    base=E20_BASE,
    head=[Delete(b"src/auth.py"), AddSymlink(b"src/auth.py", b"users.py")],
    expected={"changed": [("src/auth.py", "type-changed")]},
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

CATALOGUE: dict[str, Fixture] = {
    f.name: f
    for f in (
        PAIR,
        FAN_IN,
        CHAIN,
        NO_PYTHON_CHANGE,
        MULTI_CHANGE,
        DELETED_MODULE,
        DELETED_MODULE_SYMLINK,
        RENAMED_MODULE,
        HOSTILE_PATHS,
        SYNTAX_ERROR,
        HOSTILE_CONTENT,
        CONDITIONAL_IMPORTS,
        DYNAMIC_IMPORTS,
        TRIPWIRE,
        DEEP_LIMIT,
    )
}
