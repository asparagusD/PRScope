"""Gate G1 (TEST_STRATEGY §5, C3.G): the git layer is exact and injection-proof.

Each test is one gate condition. Independent computations here use the fixture builder's
own git helper (a different environment) and their own parsing, never prscope.git.
"""

from __future__ import annotations

import ast
import builtins
import io
import json
import os
import shutil
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from prscope.analysis.classify import role
from prscope.git.changes import behind_base, changed_files, merge_base
from prscope.git.runner import BatchReader, CommitNotFound, GitError, InvalidRevision
from prscope.git.snapshot import EntryKind, Snapshot
from prscope.model.changes import Changes
from prscope.model.diagnostics import Code
from prscope.model.ids import Sha
from prscope.model.policy import DEFAULT_INGEST
from prscope.pipeline import AnalyzeRequest, analyze, detect_changes
from prscope.reporting import report_json
from support.catalogue import CATALOGUE, HOSTILE_NAMES
from support.goldens import cli
from support.repo_builder import (
    AddSymlink,
    BuiltRepo,
    Fixture,
    Modify,
    Rename,
    build,
    git,
)

SRC = Path(__file__).resolve().parents[2] / "src" / "prscope"
KIND = {"A": "added", "M": "modified", "D": "deleted", "T": "type-changed", "R": "renamed"}


def _acceptable(name: bytes) -> bool:
    """The RepoPath rules, restated independently: strict UTF-8 and no C0 control."""
    try:
        text = name.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return not any(ord(char) < 0x20 for char in text)


def _independent(built: BuiltRepo) -> tuple[str, set[tuple[str, bytes, bytes | None]], int]:
    """merge-base and (kind, path, old) from plain git name-status, parsed separately."""
    merge = git(built.path, "merge-base", built.base, built.head).decode().strip()
    out = git(built.path, "diff", "--name-status", "-z", "-M50%", merge, built.head)
    tokens = out.split(b"\0")
    found: set[tuple[str, bytes, bytes | None]] = set()
    rejected, position = 0, 0
    while position < len(tokens) - 1:
        status = tokens[position].decode()
        if status[0] == "R":
            old, new = tokens[position + 1], tokens[position + 2]
            position += 3
            if _acceptable(old) and _acceptable(new):
                found.add(("renamed", new, old))
            else:
                rejected += 1
        else:
            path = tokens[position + 1]
            position += 2
            if _acceptable(path):
                found.add((KIND[status[0]], path, None))
            else:
                rejected += 1
    return merge, found, rejected


def _ours(changes: Changes) -> set[tuple[str, bytes, bytes | None]]:
    return {
        (
            c.kind.value,
            c.path.value.encode(),
            c.old_path.value.encode() if c.old_path is not None else None,
        )
        for c in changes.files
    }


@pytest.fixture(scope="module", params=["sha1", "sha256"])
def object_format(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_every_fixture_matches_an_independent_computation(
    name: str, object_format: str, tmp_path: Path
) -> None:
    built = build(CATALOGUE[name], tmp_path / "r", object_format)  # type: ignore[arg-type]
    changes = changed_files(Sha(built.base), Sha(built.head), cwd=built.path, role_of=role)
    merge, expected, rejected = _independent(built)
    assert changes.merge_base.hex == merge
    assert _ours(changes) == expected
    assert [d.code for d in changes.diagnostics if d.code is Code.PATH_REJECTED] == [
        Code.PATH_REJECTED
    ] * rejected
    for changed in changes.files:
        names = [changed.path.value] + ([changed.old_path.value] if changed.old_path else [])
        assert changed.is_python == any(n.endswith(".py") for n in names)


def test_hostile_paths_round_trip_byte_for_byte(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("hostile-paths")
    kept = {name for name in HOSTILE_NAMES if _acceptable(name)}
    changes = changed_files(Sha(built.base), Sha(built.head), cwd=built.path, role_of=role)
    assert {c.path.value.encode("utf-8") for c in changes.files} == kept
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        assert {e.path.value.encode("utf-8") for e in snapshot.entries} == kept
        assert all(snapshot.read(e) == b"x = 2\n" for e in snapshot.entries)
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    assert cli(tmp_path, "analyze", *refs, "--json", "report.json").returncode == 0
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert {c["path"].encode("utf-8") for c in report["changed"]} == kept
    listing = cli(tmp_path, "changes", *refs).stdout.split(b"\n")
    assert {line.split(b"\t")[2] for line in listing if line[:8] == b"modified"} == kept


def _calls(tree: ast.AST) -> Iterator[ast.Call]:
    return (node for node in ast.walk(tree) if isinstance(node, ast.Call))


def test_no_path_is_ever_part_of_a_shell_string() -> None:
    process_calls = []
    for source in sorted(SRC.rglob("*.py")):
        tree = ast.parse(source.read_bytes())
        for call in _calls(tree):
            for keyword in call.keywords:
                if keyword.arg == "shell":
                    assert isinstance(keyword.value, ast.Constant), source
                    assert keyword.value.value is False, source
            func = call.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
                assert (func.value.id, func.attr) not in {("os", "system"), ("os", "popen")}
                if func.value.id == "subprocess" and func.attr in ("run", "Popen"):
                    process_calls.append((source.name, call))
    assert {name for name, _ in process_calls} == {"runner.py"}
    for _, call in process_calls:
        first = call.args[0]
        assert isinstance(first, ast.Name) and first.id == "argv"  # a list built in runner.py
        assert any(k.arg == "shell" for k in call.keywords)


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    seen: list[list[str]] = []
    real_run, real_popen = subprocess.run, subprocess.Popen

    def run(*args: Any, **kwargs: Any) -> Any:
        seen.append(list(args[0]))
        return real_run(*args, **kwargs)

    def popen(*args: Any, **kwargs: Any) -> Any:
        seen.append(list(args[0]))
        return real_popen(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", popen)
    return seen


@pytest.mark.parametrize("bad", ["--upload-pack=touch x", "-n1", "a b", "main\ttab"])
def test_option_like_or_spaced_refs_run_no_git_at_all(
    bad: str, repo: Callable[[str], BuiltRepo], spawned: list[list[str]]
) -> None:
    built = repo("pair")
    spawned.clear()  # building the fixture ran git; the check starts here
    with pytest.raises(InvalidRevision):
        detect_changes(AnalyzeRequest(repo=built.path, base=bad, head=built.head))
    assert spawned == []


def test_a_blob_id_is_rejected_before_any_other_git_command(
    repo: Callable[[str], BuiltRepo], spawned: list[list[str]]
) -> None:
    built = repo("pair")
    blob = git(built.path, "rev-parse", f"{built.base}:a.py").decode().strip()
    spawned.clear()
    with pytest.raises(CommitNotFound):
        detect_changes(AnalyzeRequest(repo=built.path, base=blob, head=built.head))
    assert spawned  # rev-parse ran and refused the blob...
    later = {"diff", "merge-base", "ls-tree", "cat-file", "rev-list"}
    assert not [argv for argv in spawned if later & set(argv)]  # ...and nothing else did


def _report(repo: Path, built: BuiltRepo) -> str:
    return report_json.write(
        analyze(AnalyzeRequest(repo=repo, base=built.base, head=built.head))
    ).decode()


def test_no_content_is_read_from_the_working_tree(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    built = repo("fan-in")
    bare = _report(built.path, built)
    checkout = tmp_path / "checkout"
    subprocess.run(
        ["git", "clone", "--quiet", "--branch", "head", str(built.path), str(checkout)],
        check=True,
        capture_output=True,
        timeout=60,
    )
    assert _report(checkout, built) == bare
    for path in checkout.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(checkout).parts:
            path.write_bytes(b"\x00 tampered\n" * 1000)
    (checkout / ".gitattributes").write_bytes(b"* -diff\n")
    assert _report(checkout, built) == bare
    for path in checkout.iterdir():
        if path.name != ".git":
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    assert [p.name for p in checkout.iterdir()] == [".git"]
    assert _report(checkout, built) == bare


def test_a_symlink_to_etc_passwd_is_never_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = Fixture(
        "symlinks",
        base={b"src/app.py": b"x = 1\n"},
        head=[
            Modify(b"src/app.py", b"x = 2\n"),
            AddSymlink(b"src/secret.py", b"/etc/passwd"),
            AddSymlink(b"src/config.py", b"../../.git/config"),
        ],
    )
    built = build(fixture, tmp_path / "r")
    opened: list[str] = []
    real_open, real_os_open = builtins.open, os.open

    def guard(path: Any) -> None:
        text = os.fsdecode(path) if isinstance(path, str | bytes | os.PathLike) else ""
        opened.append(text)
        assert "passwd" not in text and "config" not in Path(text).name

    def checked_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        guard(file)
        return real_open(file, *args, **kwargs)

    def checked_os_open(path: Any, *args: Any, **kwargs: Any) -> Any:
        guard(path)
        return real_os_open(path, *args, **kwargs)

    read: list[Sha] = []
    real_read = BatchReader.read

    def recording_read(self: BatchReader, oid: Sha, max_size: int) -> Any:
        read.append(oid)
        return real_read(self, oid, max_size)

    monkeypatch.setattr(builtins, "open", checked_open)
    monkeypatch.setattr(io, "open", checked_open)
    monkeypatch.setattr(os, "open", checked_os_open)
    monkeypatch.setattr(BatchReader, "read", recording_read)
    report = analyze(AnalyzeRequest(repo=built.path, base=built.base, head=built.head))
    with Snapshot.open(built.path, Sha(built.head)) as snapshot:
        links = [e for e in snapshot.entries if e.kind is EntryKind.SYMLINK]
        results = [snapshot.read(entry) for entry in snapshot.entries]
    assert len(links) == 2 and not {e.blob for e in links} & set(read)
    assert results.count(b"x = 2\n") == 1
    codes = [d.code for d in report.diagnostics]
    assert codes.count(Code.SYMLINK_SKIPPED) == 4  # two from changes, two from the snapshot


def test_rename_limit_and_behind_base(tmp_path: Path) -> None:
    """ADR-0003: 1,200 edited renames pass -l1000; a head 3 commits behind its base."""
    base = {
        f"old/m{n:04d}.py".encode(): b"".join(b"v%d = %d\n" % (n, k) for k in range(8))
        for n in range(1200)
    }
    # New base names: git pairs files with the same base name before the limit applies.
    head = [Rename(p, p.replace(b"old/m", b"new/n"), c + b"edit = 1\n") for p, c in base.items()]
    built = build(Fixture("renames-1200", base, head), tmp_path / "r")
    changes = changed_files(Sha(built.base), Sha(built.head), cwd=built.path, role_of=role)
    assert Code.RENAME_LIMIT_HIT in [d.code for d in changes.diagnostics]
    assert DEFAULT_INGEST.rename_limit == 1000
    tree = git(built.path, "rev-parse", f"{built.base}^{{tree}}").decode().strip()
    tip = built.base
    for message in ("b1", "b2", "b3"):
        tip = git(built.path, "commit-tree", tree, "-p", tip, "-m", message).decode().strip()
    assert behind_base(Sha(tip), Sha(built.head), cwd=built.path) == 3
    assert merge_base(Sha(tip), Sha(built.head), cwd=built.path)[0] == Sha(built.base)


def test_the_batch_reader_checks_the_echoed_id(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("pair")
    wanted, other = Sha("a" * 40), "b" * 40
    with BatchReader(built.path) as reader:
        with pytest.raises(GitError):
            reader._reply(io.BytesIO(f"{other} blob 1\nx\n".encode()), wanted, 10)
        assert (
            reader._reply(io.BytesIO(f"{wanted.hex} missing\n".encode()), wanted, 10).content
            is None
        )


def test_two_runs_give_identical_reports(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("renamed-module")
    assert _report(built.path, built) == _report(built.path, built)
