"""The fixture repository builder: deterministic, object-only, hermetic (TEST_STRATEGY §2)."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import pytest

from support.repo_builder import (
    AddSubmodule,
    AddSymlink,
    ChangeMode,
    Delete,
    Fixture,
    Modify,
    Rename,
    build,
    git,
    large_synthetic,
)

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

ODD_NAMES = {
    b"with space.py": b"x = 1\n",
    "café/模块.py".encode(): b"y = 2\n",
    b"-leading-dash.py": b"z = 3\n",
    b"new\nline.py": b"n = 4\n",
    b"con.py": b"c = 5\n",
    b'quote"star*.py': b"q = 6\n",
}


def _ls_tree(repo: Path, commit: str) -> dict[bytes, tuple[str, str]]:
    out = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    entries: dict[bytes, tuple[str, str]] = {}
    for record in out.split(b"\0"):
        if record:
            meta, path = record.split(b"\t", 1)
            mode, kind, _oid = meta.decode().split(" ")
            entries[path] = (mode, kind)
    return entries


def _blob(repo: Path, commit: str, path: bytes) -> bytes:
    return git(repo, "cat-file", "blob", f"{commit}:{path.decode()}")


def test_identical_ids_across_two_builds(tmp_path: Path) -> None:
    fixture = Fixture(
        "ids", base={b"a.py": b"", b"b.py": b"import a\n"}, head=[Modify(b"a.py", b"x = 1\n")]
    )
    first = build(fixture, tmp_path / "one")
    second = build(fixture, tmp_path / "two")
    assert (first.base, first.head) == (second.base, second.head)
    assert HEX40.match(first.base) and HEX40.match(first.head)
    assert first.base != first.head


def test_sha256_object_format(tmp_path: Path) -> None:
    fixture = Fixture("sha256", base={b"a.py": b""}, head=[Modify(b"a.py", b"x = 1\n")])
    built = build(fixture, tmp_path / "repo", object_format="sha256")
    assert HEX64.match(built.base) and HEX64.match(built.head)


def test_odd_paths_round_trip_through_ls_tree(tmp_path: Path) -> None:
    built = build(Fixture("odd", base=dict(ODD_NAMES), head=[]), tmp_path / "repo")
    entries = _ls_tree(built.path, built.base)
    assert set(entries) == set(ODD_NAMES)
    assert all(entry == ("100644", "blob") for entry in entries.values())
    assert _blob(built.path, built.base, b"with space.py") == b"x = 1\n"


def test_rename_is_reported_as_a_rename(tmp_path: Path) -> None:
    content = b"".join(b"def f%d():\n    return %d\n" % (i, i) for i in range(20))
    fixture = Fixture(
        "rename", base={b"src/auth.py": content}, head=[Rename(b"src/auth.py", b"src/login.py")]
    )
    built = build(fixture, tmp_path / "repo")
    out = git(built.path, "diff", "-M", "--name-status", "-z", built.base, built.head)
    assert out.split(b"\0")[:3] == [b"R100", b"src/auth.py", b"src/login.py"]


def test_modes_symlinks_submodules_and_deletes(tmp_path: Path) -> None:
    oid = "1" * 40
    fixture = Fixture(
        "modes",
        base={b"run.sh": b"echo\n", b"gone.py": b"", b"keep.py": b""},
        head=[
            ChangeMode(b"run.sh", executable=True),
            AddSymlink(b"link.py", b"../../etc/passwd"),
            AddSubmodule(b"vendor/lib", oid),
            Delete(b"gone.py"),
        ],
    )
    built = build(fixture, tmp_path / "repo")
    head = _ls_tree(built.path, built.head)
    assert head == {
        b"keep.py": ("100644", "blob"),
        b"link.py": ("120000", "blob"),
        b"run.sh": ("100755", "blob"),
        b"vendor/lib": ("160000", "commit"),
    }
    assert _blob(built.path, built.head, b"link.py") == b"../../etc/passwd"


@pytest.mark.parametrize(
    "head",
    [[Modify(b"missing.py", b"")], [Delete(b"missing.py")], [Rename(b"a.py", b"a.py")]],
)
def test_inconsistent_changes_are_rejected(
    tmp_path: Path, head: list[Modify | Delete | Rename]
) -> None:
    with pytest.raises(ValueError):
        build(Fixture("bad", base={b"a.py": b""}, head=head), tmp_path / "repo")


@pytest.mark.parametrize("path", [b"", b"/abs.py", b"a//b.py", b"a/../b.py", b"./a.py", b"a\0b.py"])
def test_unrepresentable_paths_are_rejected(tmp_path: Path, path: bytes) -> None:
    with pytest.raises(ValueError):
        build(Fixture("bad", base={path: b""}, head=[]), tmp_path / "repo")


def test_file_and_directory_with_the_same_name_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build(Fixture("bad", base={b"a": b"", b"a/b.py": b""}, head=[]), tmp_path / "repo")


def test_builder_leaves_nothing_outside_its_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    system_temp = Path(tempfile.gettempdir())
    before = set(system_temp.iterdir())
    built = build(
        Fixture("hermetic", base=dict(ODD_NAMES), head=[Delete(b"con.py")]), tmp_path / "repo"
    )
    assert set(system_temp.iterdir()) - before == set()
    assert list(cwd.iterdir()) == []
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cwd", "repo"]
    assert built.path == tmp_path / "repo" / "repo.git"
    assert not (tmp_path / "repo" / "scratch").exists()
    assert not (built.path / "hooks").exists()


def test_large_synthetic_is_seeded_and_has_cycles() -> None:
    first = large_synthetic(60, seed=7)
    assert first == large_synthetic(60, seed=7)
    assert first != large_synthetic(60, seed=8)
    texts = {p: c for p, c in first.base.items() if isinstance(c, bytes)}
    assert len(texts) == len(first.base)
    modules = [p for p in texts if p.endswith(b".py") and not p.endswith(b"__init__.py")]
    assert len(modules) == 60
    imports = {
        p.decode()[: -len(".py")].replace("/", "."): {
            line.split(b" ")[1].decode()
            for line in texts[p].splitlines()
            if line.startswith(b"import ")
        }
        for p in modules
    }
    cycles = [
        (a, b) for a, targets in imports.items() for b in targets if a in imports.get(b, set())
    ]
    assert cycles, "expected at least one two-module cycle"
    assert first.head == [Modify(modules[0], texts[modules[0]] + b"# changed\n")]


def test_large_synthetic_builds(tmp_path: Path) -> None:
    built = build(large_synthetic(200, seed=1), tmp_path / "repo")
    paths = _ls_tree(built.path, built.head)
    assert sum(1 for p in paths if not p.endswith(b"__init__.py")) == 200
