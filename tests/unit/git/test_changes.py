"""Changed files between the merge-base and the head (SPEC §5 F1, A1, ADR-0003)."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from prscope.analysis.classify import role
from prscope.git.changes import ShallowHistory, changed_files, merge_base, parse_numstat, parse_raw
from prscope.git.runner import GitError, run
from prscope.model.changes import ChangedFile, ChangeKind, Changes, Role
from prscope.model.diagnostics import Code
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import IngestPolicy
from support.catalogue import HOSTILE_NAMES
from support.repo_builder import (
    Add,
    AddSymlink,
    BuiltRepo,
    Delete,
    Fixture,
    Modify,
    Rename,
    build,
    git,
)

BODY = b"".join(b"line_%d = %d\n" % (n, n) for n in range(20))
KINDS = Fixture(
    name="kinds",
    base={
        b"src/mod.py": BODY,
        b"src/gone.py": b"".join(b"gone_%d = None\n" % n for n in range(21)),  # pairs with nothing
        b"src/link.py": BODY + b"link = 1\n",
        b"src/moved.py": BODY + b"moved = 1\n",
        b"src/old_dir/across.py": BODY + b"across = 1\n",
        b"src/script.py": BODY + b"script = 1\n",
        b"README.md": b"# Kinds\n",
    },
    head=[
        Modify(b"src/mod.py", BODY + b"extra = 1\n"),
        Delete(b"src/gone.py"),
        Delete(b"src/link.py"),
        AddSymlink(b"src/link.py", b"mod.py"),
        Rename(b"src/moved.py", b"src/renamed.py", BODY + b"moved = 2\n"),
        Rename(b"src/old_dir/across.py", b"lib/new_dir/across.py"),
        Rename(b"src/script.py", b"src/script.txt"),
        Add(b"src/new.py", b"new = 1\n"),
        Add(b"tests/test_new.py", b"import new\n"),
        Modify(b"README.md", b"# Kinds\n\nMore.\n"),
    ],
)


def _changes(built: BuiltRepo, **policy: int) -> Changes:
    return changed_files(
        Sha(built.base),
        Sha(built.head),
        cwd=built.path,
        role_of=role,
        policy=IngestPolicy(**policy),
    )


def _file(
    path: str,
    kind: ChangeKind,
    role_: Role,
    counts: tuple[int | None, int | None],
    old: str | None = None,
) -> ChangedFile:
    new_path, old_path = RepoPath(path), RepoPath(old) if old else None
    is_python = path.endswith(".py") or bool(old and old.endswith(".py"))
    return ChangedFile(new_path, old_path, kind, is_python, role_, *counts)


@pytest.fixture(scope="module", params=["sha1", "sha256"])
def kinds(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> BuiltRepo:
    return build(KINDS, tmp_path_factory.mktemp("kinds") / request.param, request.param)


def test_every_change_kind_maps_exactly(kinds: BuiltRepo) -> None:
    changes = _changes(kinds)
    assert changes.merge_base == Sha(kinds.base)
    assert changes.files == (
        _file("README.md", ChangeKind.MODIFIED, Role.OTHER, (2, 0)),
        _file(
            "lib/new_dir/across.py",
            ChangeKind.RENAMED,
            Role.SOURCE,
            (0, 0),
            old="src/old_dir/across.py",
        ),
        _file("src/gone.py", ChangeKind.DELETED, Role.SOURCE, (0, 21)),
        _file("src/link.py", ChangeKind.TYPE_CHANGED, Role.SOURCE, (1, 21)),
        _file("src/mod.py", ChangeKind.MODIFIED, Role.SOURCE, (1, 0)),
        _file("src/new.py", ChangeKind.ADDED, Role.SOURCE, (1, 0)),
        _file("src/renamed.py", ChangeKind.RENAMED, Role.SOURCE, (1, 1), old="src/moved.py"),
        _file("src/script.txt", ChangeKind.RENAMED, Role.SOURCE, (0, 0), old="src/script.py"),
        _file("tests/test_new.py", ChangeKind.ADDED, Role.TEST, (1, 0)),
    )
    assert [(d.code, d.path) for d in changes.diagnostics] == [
        (Code.SYMLINK_SKIPPED, RepoPath("src/link.py"))
    ]
    assert changes.has_python_source_changes


def test_py_renamed_to_txt_is_a_python_deletion_by_its_old_side(kinds: BuiltRepo) -> None:
    """One renamed record, as git paired it; Python sees x.py leave (ADR-0007 ghost)."""
    (script,) = [f for f in _changes(kinds).files if f.path == RepoPath("src/script.txt")]
    assert script.kind is ChangeKind.RENAMED and script.old_path == RepoPath("src/script.py")
    assert script.is_python and script.role is Role.SOURCE


def test_renamed_module_records_both_paths(repo: Callable[[str], BuiltRepo]) -> None:
    changes = _changes(repo("renamed-module"))
    assert [(f.path.value, f.kind, f.old_path) for f in changes.files] == [
        ("src/authentication.py", ChangeKind.RENAMED, RepoPath("src/auth.py")),
        ("src/users.py", ChangeKind.MODIFIED, None),
    ]


def test_a_py_file_turned_symlink_is_type_changed_and_skipped(
    repo: Callable[[str], BuiltRepo],
) -> None:
    changes = _changes(repo("deleted-module-symlink"))
    (auth,) = changes.files
    assert (auth.kind, auth.role, auth.is_python) == (ChangeKind.TYPE_CHANGED, Role.SOURCE, True)
    assert [d.code for d in changes.diagnostics] == [Code.SYMLINK_SKIPPED]


def test_hostile_names_parse_one_record_each(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("hostile-paths")
    raw = run(["diff", "--raw", "-z", "--no-abbrev", built.base, built.head], cwd=built.path)
    records = list(parse_raw(raw))
    assert sorted(path for record in records for path in record.paths) == sorted(HOSTILE_NAMES)
    changes = _changes(built)
    kept = sorted(name.decode() for name in HOSTILE_NAMES[:-2])
    assert [f.path.value for f in changes.files] == kept
    assert all(f.kind is ChangeKind.MODIFIED and f.lines_added == 1 for f in changes.files)
    assert [d.code for d in changes.diagnostics] == [Code.PATH_REJECTED] * 2


@pytest.mark.parametrize(
    ("name", "expected"),
    [("no-python-change", False), ("fan-in", True), ("multi-change", True)],
)
def test_has_python_source_changes(
    name: str, expected: bool, repo: Callable[[str], BuiltRepo]
) -> None:
    assert _changes(repo(name)).has_python_source_changes is expected


def test_test_only_changes_are_not_source_changes(tmp_path: Path) -> None:
    fixture = Fixture(
        "tests-only",
        base={b"tests/test_a.py": b"x = 1\n", b"conftest.py": b""},
        head=[Modify(b"tests/test_a.py", b"x = 2\n"), Modify(b"conftest.py", b"y = 1\n")],
    )
    changes = _changes(build(fixture, tmp_path / "r"))
    assert [f.role for f in changes.files] == [Role.TEST, Role.TEST]
    assert not changes.has_python_source_changes


def test_a_shallow_clone_gives_the_typed_error(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("pair")
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--quiet", "--bare", "--depth", "1", "--no-single-branch"]
        + [built.path.resolve().as_uri(), str(shallow)],
        check=True,
        capture_output=True,
        timeout=60,
    )
    with pytest.raises(ShallowHistory) as raised:
        changed_files(Sha(built.base), Sha(built.head), cwd=shallow, role_of=role)
    assert raised.value.code is Code.SHALLOW_HISTORY
    assert "fetch-depth: 0" in str(raised.value)


def test_criss_cross_history_picks_the_smallest_merge_base(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("pair")
    tree = git(built.path, "rev-parse", f"{built.base}^{{tree}}").decode().strip()

    def commit(message: str, *parents: str) -> str:
        args = [arg for parent in parents for arg in ("-p", parent)]
        return git(built.path, "commit-tree", tree, *args, "-m", message).decode().strip()

    a1, b1 = commit("a1", built.base), commit("b1", built.base)
    a2, b2 = commit("a2", a1, b1), commit("b2", b1, a1)
    found, diagnostics = merge_base(Sha(a2), Sha(b2), cwd=built.path)
    assert found == min(Sha(a1), Sha(b1))
    assert [(d.code, d.detail) for d in diagnostics] == [(Code.MULTIPLE_MERGE_BASES, "2")]


def test_rename_limit_hit_is_a_diagnostic(kinds: BuiltRepo) -> None:
    changes = _changes(kinds, rename_limit=1)
    assert Code.RENAME_LIMIT_HIT in [d.code for d in changes.diagnostics]


def test_parsers_refuse_malformed_output_and_read_unknown_counts() -> None:
    with pytest.raises(GitError):
        list(parse_raw(b"not a record\x00a.py\x00"))
    with pytest.raises(GitError):
        list(parse_raw(b":100644 100644 aa bb R100\x00only-one-path\x00"))
    assert parse_numstat(b"-\t-\tbin.py\x002\t1\t\x00old.py\x00new.py\x00") == {
        (b"bin.py",): (None, None),
        (b"old.py", b"new.py"): (2, 1),
    }
