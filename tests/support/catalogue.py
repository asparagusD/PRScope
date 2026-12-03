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
    )
}
