"""Snapshots read from git objects: listing, skipping, size cap, one batch process."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from prscope.git import runner
from prscope.git.runner import BatchReader, GitError, GitTimeout
from prscope.git.snapshot import EntryKind, Snapshot, read_root_file
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import IngestPolicy
from support.catalogue import HOSTILE_NAMES
from support.repo_builder import (
    BuiltRepo,
    Executable,
    Fixture,
    Gitlink,
    Modify,
    Symlink,
    build,
    git,
)

GITLINK = {"sha1": "1" * 40, "sha256": "1" * 64}  # a commit that need not exist
LISTING = Fixture(
    name="listing",
    base={
        b"src/app.py": b"import util\n",
        b"src/util.py": b"",
        b"bin/run.py": Executable(b"#!/usr/bin/env python\n"),
        b"src/link.py": Symlink(b"app.py"),
        b"README.md": b"# Listing\n",
        b".venv/lib/site.py": b"x = 1\n",
        b"pkg.egg-info/meta.py": b"x = 1\n",
        b"src/no_newline.py": b"x = 1",
        b"src/fake_header.py": b"",  # replaced below with a header-shaped body
    },
    head=[Modify(b"src/app.py", b"import util\n\nutil = None\n")],
)


def _blob_id(built: BuiltRepo, content: bytes) -> str:
    return git(built.path, "hash-object", "--stdin", stdin=content).decode().strip()


@pytest.fixture(scope="module", params=["sha1", "sha256"])
def listing(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> BuiltRepo:
    fake = b"0" * 40 + b" blob 5\nhello\n" + b"0" * 40 + b" missing\n"
    base = {
        **LISTING.base,
        b"src/fake_header.py": fake,
        b"vendor/lib": Gitlink(GITLINK[request.param]),
    }
    fixture = Fixture(LISTING.name, base, LISTING.head)
    return build(fixture, tmp_path_factory.mktemp("snap") / request.param, request.param)


def test_listing_matches_the_fixture_exactly(listing: BuiltRepo) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        got = {(e.path.value, e.mode, e.kind, e.size) for e in snapshot.entries}
        assert snapshot.reads == 0  # listing reads no blob
    fake = b"0" * 40 + b" blob 5\nhello\n" + b"0" * 40 + b" missing\n"
    assert got == {
        ("src/app.py", "100644", EntryKind.FILE, 12),
        ("src/util.py", "100644", EntryKind.FILE, 0),
        ("bin/run.py", "100755", EntryKind.FILE, 22),
        ("src/link.py", "120000", EntryKind.SYMLINK, 6),
        ("vendor/lib", "160000", EntryKind.SUBMODULE, None),
        ("README.md", "100644", EntryKind.FILE, 10),
        (".venv/lib/site.py", "100644", EntryKind.FILE, 6),
        ("pkg.egg-info/meta.py", "100644", EntryKind.FILE, 6),
        ("src/no_newline.py", "100644", EntryKind.FILE, 5),
        ("src/fake_header.py", "100644", EntryKind.FILE, len(fake)),
    }
    assert [e.path.value for e in snapshot.entries] == sorted(p for p, *_ in got)
    by_path = {e.path.value: e for e in snapshot.entries}
    assert by_path["src/app.py"].blob == Sha(_blob_id(listing, b"import util\n"))
    assert by_path["vendor/lib"].blob.hex in GITLINK.values()


def test_symlinks_and_submodules_are_skipped_and_never_read(listing: BuiltRepo) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        assert [(d.code, d.path) for d in snapshot.diagnostics] == [
            (Code.SYMLINK_SKIPPED, RepoPath("src/link.py")),
            (Code.SUBMODULE_SKIPPED, RepoPath("vendor/lib")),
        ]
        link = next(e for e in snapshot.entries if e.kind is EntryKind.SYMLINK)
        assert snapshot.read(link) == Diagnostic.of(Code.SYMLINK_SKIPPED, path=link.path)
        assert snapshot.reads == 0


def test_python_files_are_regular_and_not_excluded(listing: BuiltRepo) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        assert [e.path.value for e in snapshot.python_files()] == [
            "bin/run.py",
            "src/app.py",
            "src/fake_header.py",
            "src/no_newline.py",
            "src/util.py",
        ]


def test_count_cap_keeps_first_paths_first_and_says_so(listing: BuiltRepo) -> None:
    policy = IngestPolicy(max_files=2)
    with Snapshot.open(listing.path, Sha(listing.base), policy) as snapshot:
        kept = list(snapshot.python_files({RepoPath("src/util.py")}))
        assert [e.path.value for e in kept] == ["src/util.py", "bin/run.py"]
        assert Diagnostic.of(Code.TOO_MANY_FILES, detail="5") in snapshot.diagnostics


def test_reads_return_exact_bytes_including_header_shaped_content(listing: BuiltRepo) -> None:
    fake = b"0" * 40 + b" blob 5\nhello\n" + b"0" * 40 + b" missing\n"
    expected = {
        "src/fake_header.py": fake,
        "src/no_newline.py": b"x = 1",
        "src/util.py": b"",
        "src/app.py": b"import util\n",
    }
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        by_path = {e.path.value: e for e in snapshot.entries}
        for _ in range(2):  # the stream stays in step after every reply
            for path, content in expected.items():
                assert snapshot.read(by_path[path]) == content


def test_an_oversized_file_is_refused_without_being_read(listing: BuiltRepo) -> None:
    policy = IngestPolicy(max_file_bytes=11)
    with Snapshot.open(listing.path, Sha(listing.base), policy) as snapshot:
        by_path = {e.path.value: e for e in snapshot.entries}
        refused = snapshot.read(by_path["src/app.py"])  # 12 bytes
        assert refused == Diagnostic.of(Code.TOO_LARGE, path=RepoPath("src/app.py"), detail="12")
        assert snapshot.reads == 0
        assert snapshot.read(by_path["README.md"]) == b"# Listing\n"  # 10 bytes, under the cap


def test_one_hundred_reads_use_one_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = {f"m/mod_{n:03d}.py".encode(): b"value = %d\n" % n for n in range(100)}
    built = build(Fixture("hundred", files, []), tmp_path / "r")
    started: list[subprocess.Popen[bytes]] = []
    real = subprocess.Popen

    def spy(*args: Any, **kwargs: Any) -> Any:
        process = real(*args, **kwargs)
        if "cat-file" in args[0]:
            started.append(process)
        return process

    monkeypatch.setattr(subprocess, "Popen", spy)
    with Snapshot.open(built.path, Sha(built.base)) as snapshot:
        contents = [snapshot.read(entry) for entry in snapshot.python_files()]
        assert snapshot.reads == 100
    assert contents == [files[path] for path in sorted(files)]
    assert len(started) == 1
    assert started[0].poll() is not None  # closed when the snapshot closed


def test_the_same_blob_reads_the_same_from_base_and_head(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("pair")
    with (
        Snapshot.open(built.path, Sha(built.base)) as base,
        Snapshot.open(built.path, Sha(built.head)) as head,
    ):
        before = next(e for e in base.entries if e.path.value == "b.py")
        after = next(e for e in head.entries if e.path.value == "b.py")
        assert before.blob == after.blob
        assert base.read(before) == head.read(after) == b"import a\n"


def test_hostile_names_are_listed_or_rejected(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("hostile-paths")
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        assert sorted(e.path.value for e in snapshot.entries) == sorted(
            name.decode() for name in HOSTILE_NAMES[:-2]
        )
        assert [d.code for d in snapshot.diagnostics] == [Code.PATH_REJECTED] * 2
        assert all(snapshot.read(e) == b"x = 2\n" for e in snapshot.entries)


def test_reader_reports_missing_and_stays_usable(listing: BuiltRepo) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        app = next(e for e in snapshot.entries if e.path.value == "src/app.py")
    with BatchReader(listing.path) as reader:
        zero = Sha("0" * len(app.blob.hex))
        assert reader.read(zero, max_size=100).content is None
        assert reader.read(app.blob, max_size=100).content == b"import util\n"
        tree = runner.run(["rev-parse", f"{listing.base}^{{tree}}"], cwd=listing.path)
        assert reader.read(Sha(tree.decode().strip()), max_size=10_000).type == "tree"


def test_a_header_over_the_cap_ends_the_reader(listing: BuiltRepo) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        app = next(e for e in snapshot.entries if e.path.value == "src/app.py")
    with BatchReader(listing.path) as reader:
        with pytest.raises(GitError):
            reader.read(app.blob, max_size=3)
        with pytest.raises(GitError):  # dead: an out-of-step stream is never reused
            reader.read(app.blob, max_size=100)


def test_a_timeout_mid_read_is_typed_and_ends_the_reader(
    listing: BuiltRepo, monkeypatch: pytest.MonkeyPatch
) -> None:
    with Snapshot.open(listing.path, Sha(listing.base)) as snapshot:
        app = next(e for e in snapshot.entries if e.path.value == "src/app.py")
    real_reply = BatchReader._reply

    def slow_reply(self: BatchReader, *args: Any) -> Any:
        time.sleep(1.0)  # git has answered; the timer fires first and kills it
        return real_reply(self, *args)

    monkeypatch.setattr(BatchReader, "_reply", slow_reply)
    with BatchReader(listing.path, timeout=0.05) as reader:
        with pytest.raises(GitTimeout):
            reader.read(app.blob, max_size=100)
        with pytest.raises(GitError):
            reader.read(app.blob, max_size=100)


ROOT_FILES = Fixture(
    name="root-files",
    base={
        b"pyproject.toml": b"[tool.prscope]\nexclude = []\n",
        b"sub/setup.cfg": b"[x]\n",
        b"setup.cfg": Symlink(b"sub/setup.cfg"),
        b"tox.ini/inner.py": b"",
    },
    head=[Modify(b"pyproject.toml", b"[tool.prscope]\nexclude = ['x']\n")],
)


@pytest.fixture(scope="module")
def root_files(tmp_path_factory: pytest.TempPathFactory) -> BuiltRepo:
    return build(ROOT_FILES, tmp_path_factory.mktemp("root") / "repo")


def test_read_root_file_reads_one_top_level_regular_file(root_files: BuiltRepo) -> None:
    repo, base, head = root_files.path, Sha(root_files.base), Sha(root_files.head)
    assert read_root_file(repo, base, "pyproject.toml") == b"[tool.prscope]\nexclude = []\n"
    assert read_root_file(repo, head, "pyproject.toml") == b"[tool.prscope]\nexclude = ['x']\n"
    assert read_root_file(repo, base, "README.md") is None  # absent
    assert read_root_file(repo, base, "inner.py") is None  # only the top level is read
    assert read_root_file(repo, base, "tox.ini") is None  # a directory is not a file
    assert read_root_file(repo, base, "setup.cfg") is None  # a symlink is never read


def test_read_root_file_refuses_an_oversized_blob(root_files: BuiltRepo) -> None:
    small = IngestPolicy(max_file_bytes=4)
    found = read_root_file(root_files.path, Sha(root_files.base), "pyproject.toml", small)
    assert isinstance(found, Diagnostic) and found.code is Code.TOO_LARGE
