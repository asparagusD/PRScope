"""The fixture catalogue (TEST_STRATEGY §3). Later chunks add entries as they need them.

Each ``expected`` holds only facts the fixture itself determines (honest-impact 11):
- ``changed``: (path, kind) pairs that `git diff -M` gives between base and head;
- ``direct`` and ``transitive``: the SPEC's stated blast radius, checked from C6 on.
"""

from __future__ import annotations

from support.repo_builder import Fixture, Modify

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

CATALOGUE: dict[str, Fixture] = {f.name: f for f in (PAIR, FAN_IN, CHAIN, NO_PYTHON_CHANGE)}
