"""Build real git repositories for tests from a declarative description (TEST_STRATEGY §2).

The builder writes git objects only: blobs with ``hash-object -w``, trees with ``mktree -z``,
commits with ``commit-tree``. It never creates a working tree, so a commit can hold names that
no filesystem would accept (a newline, a leading dash, ``con.py`` on Windows).

It is hermetic and deterministic:
- a bare repository created with no template, so no hooks and no sample files;
- an environment built from scratch: no system configuration, an empty global configuration,
  HOME and the temporary directory inside the build directory, a fixed locale;
- fixed author, committer and dates, so the same description gives the same commit ids on
  every machine.

This is test code. Like the product's git runner it uses argument lists, never a shell.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

GIT_TIMEOUT_SECONDS = 60
BASE_DATE = "1767225600 +0000"  # 2026-01-01T00:00:00Z
HEAD_DATE = "1767229200 +0000"  # one hour later
IDENTITY = ("PRScope Fixture", "fixture@prscope.invalid")
PASSED_THROUGH = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC")

ObjectFormat = Literal["sha1", "sha256"]


@dataclass(frozen=True)
class Symlink:
    target: bytes


@dataclass(frozen=True)
class Gitlink:
    oid: str


@dataclass(frozen=True)
class Executable:
    content: bytes


Content = bytes | Symlink | Gitlink | Executable


@dataclass(frozen=True)
class Add:
    path: bytes
    content: Content


@dataclass(frozen=True)
class Modify:
    path: bytes
    content: bytes


@dataclass(frozen=True)
class Delete:
    path: bytes


@dataclass(frozen=True)
class Rename:
    old: bytes
    new: bytes
    content: bytes | None = None


@dataclass(frozen=True)
class ChangeMode:
    path: bytes
    executable: bool


@dataclass(frozen=True)
class AddSymlink:
    path: bytes
    target: bytes


@dataclass(frozen=True)
class AddSubmodule:
    path: bytes
    oid: str


Change = Add | Modify | Delete | Rename | ChangeMode | AddSymlink | AddSubmodule


@dataclass(frozen=True)
class Fixture:
    """A base tree (path -> content) and the changes that turn it into the head tree."""

    name: str
    base: Mapping[bytes, Content]
    head: Sequence[Change]
    expected: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class BuiltRepo:
    path: Path  # the bare repository
    base: str  # commit id
    head: str  # commit id


# (mode, payload): payload is blob bytes, or the object id for a gitlink.
Entry = tuple[str, bytes]


def _entry(content: Content) -> Entry:
    if isinstance(content, Symlink):
        return ("120000", content.target)
    if isinstance(content, Gitlink):
        return ("160000", content.oid.encode("ascii"))
    if isinstance(content, Executable):
        return ("100755", content.content)
    return ("100644", content)


def _check_path(path: bytes) -> bytes:
    segments = path.split(b"/")
    if not path or b"\0" in path or any(s in (b"", b".", b"..") for s in segments):
        raise ValueError(f"path cannot be stored in a git tree: {path!r}")
    return path


def apply_changes(base: Mapping[bytes, Content], changes: Sequence[Change]) -> dict[bytes, Entry]:
    tree = {_check_path(p): _entry(c) for p, c in base.items()}

    def need(path: bytes, present: bool) -> None:
        if (path in tree) != present:
            raise ValueError(f"{path!r} is {'missing' if present else 'already present'}")

    for change in changes:
        if isinstance(change, Add | AddSymlink | AddSubmodule):
            need(_check_path(change.path), present=False)
            if isinstance(change, Add):
                tree[change.path] = _entry(change.content)
            elif isinstance(change, AddSymlink):
                tree[change.path] = _entry(Symlink(change.target))
            else:
                tree[change.path] = _entry(Gitlink(change.oid))
        elif isinstance(change, Modify):
            need(change.path, present=True)
            tree[change.path] = (tree[change.path][0], change.content)
        elif isinstance(change, Delete):
            need(change.path, present=True)
            del tree[change.path]
        elif isinstance(change, Rename):
            need(change.old, present=True)
            need(_check_path(change.new), present=False)
            mode, payload = tree.pop(change.old)
            tree[change.new] = (mode, payload if change.content is None else change.content)
        else:
            need(change.path, present=True)
            mode = tree[change.path][0]
            if mode not in ("100644", "100755"):
                raise ValueError(f"{change.path!r} is not a regular file")
            tree[change.path] = ("100755" if change.executable else "100644", tree[change.path][1])
    return tree


def _environment(env_dir: Path, date: str = BASE_DATE) -> dict[str, str]:
    home, tmp = env_dir / "home", env_dir / "tmp"
    env = {key: os.environ[key] for key in PASSED_THROUGH if key in os.environ}
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        TMPDIR=str(tmp),
        TMP=str(tmp),
        TEMP=str(tmp),
        LC_ALL="C",
        LANG="C",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=str(env_dir / "gitconfig"),
        GIT_TERMINAL_PROMPT="0",
        GIT_AUTHOR_NAME=IDENTITY[0],
        GIT_AUTHOR_EMAIL=IDENTITY[1],
        GIT_COMMITTER_NAME=IDENTITY[0],
        GIT_COMMITTER_EMAIL=IDENTITY[1],
        GIT_AUTHOR_DATE=date,
        GIT_COMMITTER_DATE=date,
    )
    return env


def git(repo: Path, *args: str, stdin: bytes = b"", date: str = BASE_DATE) -> bytes:
    """Run git on a built repository with the hermetic environment; returns stdout."""
    command = ["git", "-c", "core.autocrlf=false", "-c", "gc.auto=0", f"--git-dir={repo}", *args]
    result = subprocess.run(
        command,
        input=stdin,
        capture_output=True,
        env=_environment(repo.parent / "env", date),
        cwd=repo.parent,
        timeout=GIT_TIMEOUT_SECONDS,
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {args[0]} failed ({result.returncode}): {message}")
    return result.stdout


def _write_blobs(repo: Path, scratch: Path, payloads: list[bytes]) -> list[str]:
    """One hash-object process for every blob; files in scratch are named by index only."""
    names = []
    for index, payload in enumerate(payloads):
        name = scratch / f"{index}"
        name.write_bytes(payload)
        names.append(str(name))
    stdin = "".join(f"{name}\n" for name in names).encode()
    out = git(repo, "hash-object", "-w", "--no-filters", "--stdin-paths", stdin=stdin)
    return out.decode("ascii").split()


def _write_tree(repo: Path, scratch: Path, entries: dict[bytes, Entry]) -> str:
    blob_paths = sorted(p for p, (mode, _) in entries.items() if mode != "160000")
    blob_ids = dict(
        zip(
            blob_paths,
            _write_blobs(repo, scratch, [entries[p][1] for p in blob_paths]),
            strict=True,
        )
    )

    # Directory -> {name: (mode, type, oid) | subdirectory marker}.
    directories: dict[bytes, dict[bytes, tuple[str, str, str] | None]] = {b"": {}}
    for path in sorted(entries):
        parts = path.split(b"/")
        for depth in range(1, len(parts)):
            parent, name = b"/".join(parts[: depth - 1]), parts[depth - 1]
            here = b"/".join(parts[:depth])
            if directories.setdefault(parent, {}).get(name, None) is not None:
                raise ValueError(f"{here!r} is both a file and a directory")
            directories[parent][name] = None
            directories.setdefault(here, {})
        parent, name = b"/".join(parts[:-1]), parts[-1]
        if name in directories.setdefault(parent, {}) or path in directories:
            raise ValueError(f"{path!r} is both a file and a directory")
        mode, payload = entries[path]
        if mode == "160000":
            directories[parent][name] = (mode, "commit", payload.decode("ascii"))
        else:
            directories[parent][name] = (mode, "blob", blob_ids[path])

    tree_ids: dict[bytes, str] = {}
    for directory in sorted(directories, key=lambda d: (-d.count(b"/"), d) if d else (1, d)):
        lines = []
        for name, value in sorted(directories[directory].items()):
            child = directory + b"/" + name if directory else name
            mode, kind, oid = value if value is not None else ("040000", "tree", tree_ids[child])
            lines.append(f"{mode} {kind} {oid}\t".encode() + name + b"\0")
        tree_ids[directory] = (
            git(repo, "mktree", "-z", "--missing", stdin=b"".join(lines)).decode().strip()
        )
    return tree_ids[b""]


def build(fixture: Fixture, root: Path, object_format: ObjectFormat = "sha1") -> BuiltRepo:
    """Build ``fixture`` under ``root`` (created, must not exist); returns the bare repository."""
    base_entries = apply_changes(fixture.base, [])
    head_entries = apply_changes(fixture.base, fixture.head)
    root.mkdir(parents=True)
    env_dir, scratch, repo = root / "env", root / "scratch", root / "repo.git"
    for directory in (env_dir / "home", env_dir / "tmp", scratch):
        directory.mkdir(parents=True)
    (env_dir / "gitconfig").write_bytes(b"")
    git(
        repo,
        "init",
        "--bare",
        "--quiet",
        "--template=",
        f"--object-format={object_format}",
        str(repo),
    )
    try:
        base_tree = _write_tree(repo, scratch, base_entries)
        head_tree = _write_tree(repo, scratch, head_entries)
    finally:
        shutil.rmtree(scratch)
    base = git(repo, "commit-tree", base_tree, "-m", "base", date=BASE_DATE).decode().strip()
    head = (
        git(repo, "commit-tree", head_tree, "-p", base, "-m", "head", date=HEAD_DATE)
        .decode()
        .strip()
    )
    git(repo, "update-ref", "refs/heads/base", base)
    git(repo, "update-ref", "refs/heads/head", head)
    return BuiltRepo(repo, base, head)


def large_synthetic(n: int, seed: int) -> Fixture:
    """n modules in packages of about 20; each imports up to three earlier modules (seeded).

    Every 15th module is also imported back by one of its own imports, which makes a two-module
    cycle. The head change appends a comment to the first module.
    """
    rng = random.Random(seed)  # seeded test data, not security
    packages = max(1, n // 20)
    names = [f"pkg{i % packages}.mod{i}" for i in range(n)]
    imports: list[set[str]] = [set() for _ in range(n)]
    for i in range(1, n):
        for j in rng.sample(range(i), rng.randint(1, min(3, i))):
            imports[i].add(names[j])
    for i in range(14, n, 15):
        j = names.index(sorted(imports[i])[0])
        imports[j].add(names[i])
    base: dict[bytes, bytes] = {f"pkg{k}/__init__.py".encode(): b"" for k in range(packages)}
    for i, name in enumerate(names):
        body = "".join(f"import {target}\n" for target in sorted(imports[i]))
        base[name.replace(".", "/").encode() + b".py"] = body.encode()
    ordered = dict(sorted(base.items()))
    first = next(p for p in ordered if not p.endswith(b"__init__.py"))
    return Fixture(
        f"large-synthetic-{n}-{seed}", ordered, [Modify(first, ordered[first] + b"# changed\n")]
    )
