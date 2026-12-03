"""A snapshot: the tree of one commit, read from git objects only (ADR-0002, A18, ADR-0019).

``Snapshot.open`` lists the whole tree once with ``ls-tree -r -l -z --full-tree``. Each
NUL-terminated record is ``<mode> SP <type> SP <id> SP <padded size> TAB <path>``; the path
is read verbatim (git does not quote it with ``-z``) and must pass ``RepoPath``.

- Regular files (``100644``, ``100755``) are entries of kind ``file``.
- Symlinks (``120000``) and submodules (``160000``) are listed with their kind and a
  ``symlink-skipped`` or ``submodule-skipped`` diagnostic, and are never read.
- ``python_files`` yields regular ``.py`` files that policy does not exclude, at most
  ``max_files`` of them; beyond that a ``too-many-files`` diagnostic is recorded.
- ``read`` refuses a blob over ``max_file_bytes`` from the listed size, before anything is
  read, and otherwise asks the snapshot's one ``cat-file --batch`` reader by blob id.

Use a snapshot as a context manager so its reader is closed deterministically.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from prscope.git.runner import BatchReader, GitError, run
from prscope.model.changes import PYTHON_SUFFIX
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INDEX, DEFAULT_INGEST, IndexPolicy, IngestPolicy

REGULAR_MODES = frozenset({"100644", "100755"})


class EntryKind(StrEnum):
    FILE = "file"
    SYMLINK = "symlink"
    SUBMODULE = "submodule"


_KINDS = {
    ("100644", "blob"): EntryKind.FILE,
    ("100755", "blob"): EntryKind.FILE,
    ("120000", "blob"): EntryKind.SYMLINK,
    ("160000", "commit"): EntryKind.SUBMODULE,
}
_SKIPPED = {EntryKind.SYMLINK: Code.SYMLINK_SKIPPED, EntryKind.SUBMODULE: Code.SUBMODULE_SKIPPED}


@dataclass(frozen=True, slots=True)
class TreeEntry:
    path: RepoPath
    mode: str
    kind: EntryKind
    blob: Sha  # the object id; a commit id for a submodule
    size: int | None  # None for a submodule ("-" in ls-tree)


def parse_tree(
    data: bytes, policy: IngestPolicy
) -> tuple[tuple[TreeEntry, ...], tuple[Diagnostic, ...]]:
    """Entries and diagnostics from ``ls-tree -r -l -z`` output; ``GitError`` if malformed."""
    entries: list[TreeEntry] = []
    diagnostics: list[Diagnostic] = []
    records = data.split(b"\0")
    if records and records[-1] == b"":
        records.pop()
    for record in records:
        meta, tab, raw_path = record.partition(b"\t")
        fields = meta.decode("ascii", "replace").split()
        if not tab or len(fields) != 4:
            raise GitError("unexpected ls-tree output")
        mode, kind_name, oid, size_text = fields
        kind = _KINDS.get((mode, kind_name))
        blob = Sha.parse(oid)
        if kind is None or blob is None or not (size_text.isdigit() or size_text == "-"):
            raise GitError("unexpected ls-tree entry")
        path = RepoPath.parse(raw_path, policy.max_path_length)
        if path is None:
            diagnostics.append(Diagnostic.of(Code.PATH_REJECTED))
            continue
        size = int(size_text) if size_text.isdigit() else None
        entries.append(TreeEntry(path, mode, kind, blob, size))
        if kind in _SKIPPED:
            diagnostics.append(Diagnostic.of(_SKIPPED[kind], path=path))
    entries.sort(key=lambda entry: entry.path)
    return tuple(entries), tuple(diagnostics)


class Snapshot:
    """The tree of ``commit`` with a lazily started, deterministically closed blob reader."""

    def __init__(
        self,
        repo: Path,
        commit: Sha,
        entries: tuple[TreeEntry, ...],
        diagnostics: tuple[Diagnostic, ...],
        policy: IngestPolicy,
        index: IndexPolicy,
    ) -> None:
        self.repo, self.commit, self.entries = repo, commit, entries
        self._diagnostics = list(diagnostics)
        self._policy, self._index = policy, index
        self._reader = BatchReader(repo, timeout=policy.git_timeout_seconds)

    @classmethod
    def open(
        cls,
        repo: Path,
        commit: Sha,
        policy: IngestPolicy = DEFAULT_INGEST,
        index: IndexPolicy = DEFAULT_INDEX,
    ) -> Snapshot:
        listing = run(
            ["ls-tree", "-r", "-l", "-z", "--full-tree", "--end-of-options", commit.hex], cwd=repo
        )
        entries, diagnostics = parse_tree(listing, policy)
        return cls(repo, commit, entries, diagnostics, policy, index)

    def __enter__(self) -> Snapshot:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._reader.close()

    @property
    def diagnostics(self) -> tuple[Diagnostic, ...]:
        return tuple(sorted(self._diagnostics, key=Diagnostic.sort_key))

    @property
    def reads(self) -> int:
        """Blob requests sent to git so far (one process serves all of them)."""
        return self._reader.requests

    def python_files(self, *priority: Collection[RepoPath]) -> Iterator[TreeEntry]:
        """Regular, non-excluded ``.py`` files: those in the first ``priority`` group first,
        then the next group, then the rest, each group sorted by path; at most
        ``max_files`` (the caller supplies ADR-0007's order). Hitting the cap records
        ``too-many-files`` with the total as detail."""
        candidates = [
            entry
            for entry in self.entries
            if entry.kind is EntryKind.FILE
            and entry.path.value.endswith(PYTHON_SUFFIX)
            and not self._index.excluded(entry.path.value)
        ]
        ordered: list[TreeEntry] = []
        placed: set[RepoPath] = set()
        for group in (*priority, None):
            for entry in candidates:
                if entry.path not in placed and (group is None or entry.path in group):
                    ordered.append(entry)
                    placed.add(entry.path)
        cap = self._policy.max_files
        if len(ordered) > cap:
            note = Diagnostic.of(Code.TOO_MANY_FILES, detail=str(len(ordered)))
            if note not in self._diagnostics:
                self._diagnostics.append(note)
        yield from ordered[:cap]

    def read(self, entry: TreeEntry) -> bytes | Diagnostic:
        """The blob's bytes, or a diagnostic when it is skipped, too large or missing."""
        if entry.kind in _SKIPPED:
            return Diagnostic.of(_SKIPPED[entry.kind], path=entry.path)
        cap = self._policy.max_file_bytes
        if entry.size is None or entry.size > cap:
            return Diagnostic.of(Code.TOO_LARGE, path=entry.path, detail=str(entry.size))
        reply = self._reader.read(entry.blob, max_size=cap)
        if reply.content is None:
            return Diagnostic.of(Code.PARTIAL_CLONE, path=entry.path)
        if reply.type != "blob" or len(reply.content) != entry.size:
            raise GitError("cat-file returned a different object than ls-tree listed")
        return reply.content


def read_root_file(
    repo: Path, commit: Sha, name: str, policy: IngestPolicy = DEFAULT_INGEST
) -> bytes | Diagnostic | None:
    """The bytes of one regular file at the top of ``commit``'s tree, such as
    ``pyproject.toml`` (ADR-0010); None when there is no such regular file (absent, a
    directory, a symlink or a submodule), or a diagnostic when it is refused as too large.

    ``name`` is PRScope's own constant, never repository data. Only the top level is
    listed (``ls-tree`` without ``-r``), so a directory entry is dropped before parsing.
    """
    listing = run(
        ["ls-tree", "-l", "-z", "--full-tree", "--end-of-options", commit.hex, "--", name],
        cwd=repo,
    )
    records = [r for r in listing.split(b"\0") if r and not r.startswith(b"040000 tree ")]
    entries, notes = parse_tree(b"\0".join(records) + (b"\0" if records else b""), policy)
    entry = next((e for e in entries if e.path.value == name and e.kind is EntryKind.FILE), None)
    if entry is None:
        return None
    with Snapshot(repo, commit, entries, notes, policy, DEFAULT_INDEX) as snapshot:
        return snapshot.read(entry)
