"""Changed files between the merge-base and the head (SPEC §5 F1, A1, ADR-0003, ADR-0018).

The merge-base comes from ``git merge-base --all``. With several, the smallest id wins and
``multiple-merge-bases`` is recorded. With none (a shallow clone or unrelated histories),
``ShallowHistory`` is raised.

The diff is ``git diff --raw -z`` with rename detection at the policy similarity and limit
and no copy detection; ``--raw`` is name-status plus both modes, which symlinks and
submodules need. Its records are parsed by NUL only:
``:<old mode> <new mode> <old id> <new id> <status> NUL <path> NUL`` with a second path
for ``R`` and ``C``. Line counts come from ``--numstat -z``, where a rename is
``<added> TAB <removed> TAB NUL <old> NUL <new> NUL``.

Mapping:
- ``A``/``C`` added, ``M`` modified, ``D`` deleted (the old path), ``T`` type-changed,
  ``R`` renamed; ``U``, ``X`` and anything else give ``ignored-status``.
- A path that ``RepoPath`` refuses gives ``path-rejected``. If one side of a rename is
  refused, the other side stays as an added or deleted file.
- **Role** comes from the regular-file side. With no regular file on either side (a
  symlink or submodule only) the role is ``other``, with ``symlink-skipped`` or
  ``submodule-skipped``. A ``.py`` file that becomes a symlink keeps its source role,
  because its module disappears (ADR-0007) and the diagnostic says why it is not read.
- **``x.py`` renamed to ``x.txt``** stays one ``renamed`` record, as git paired it, with
  ``is_python`` true and the role of ``x.py``. For Python this is a deletion: ``x.py`` is
  the old side and becomes a ghost in C6, and ``x.txt`` is never a module.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from prscope.git.runner import GitError, run, run_with_stderr
from prscope.model.changes import PYTHON_SUFFIX, ChangedFile, ChangeKind, Changes, Role
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INGEST, IngestPolicy

REGULAR = frozenset({"100644", "100755"})
SYMLINK, GITLINK, ABSENT = "120000", "160000", "000000"
RENAME_LIMIT_WARNING = b"rename detection was skipped"  # git's warning, LC_ALL=C
_KIND = {"A": ChangeKind.ADDED, "C": ChangeKind.ADDED, "M": ChangeKind.MODIFIED}
_KIND |= {"D": ChangeKind.DELETED, "T": ChangeKind.TYPE_CHANGED, "R": ChangeKind.RENAMED}

RoleOf = Callable[[RepoPath], Role]


class ShallowHistory(Exception):
    """Base and head share no history in this clone (Code.SHALLOW_HISTORY)."""

    code = Code.SHALLOW_HISTORY

    def __init__(self) -> None:
        super().__init__(
            "base and head have no merge-base in this clone: the clone is shallow, or the two "
            "commits share no history. Fetch the full history (actions/checkout with "
            "fetch-depth: 0, or git fetch --unshallow) and rerun; unrelated commits cannot be "
            "compared."
        )


@dataclass(frozen=True, slots=True)
class RawRecord:
    old_mode: str
    new_mode: str
    status: str  # one letter; the score is dropped
    paths: tuple[bytes, ...]  # (path,) or (old, new) for R and C


def merge_base(base: Sha, head: Sha, *, cwd: Path) -> tuple[Sha, tuple[Diagnostic, ...]]:
    """The merge-base of ``base`` and ``head`` (ADR-0003)."""
    try:
        output = run(["merge-base", "--all", "--end-of-options", base.hex, head.hex], cwd=cwd)
    except GitError as error:
        if error.returncode == 1:
            raise ShallowHistory() from error
        raise
    found = sorted({Sha(line) for line in output.decode("ascii").split()})
    if not found:
        raise ShallowHistory()
    extra: tuple[Diagnostic, ...] = ()
    if len(found) > 1:
        extra = (Diagnostic.of(Code.MULTIPLE_MERGE_BASES, detail=str(len(found))),)
    return found[0], extra


def behind_base(base: Sha, head: Sha, *, cwd: Path) -> int:
    """Commits reachable from ``base`` but not from ``head`` (ADR-0003's behind-base count)."""
    output = run(["rev-list", "--count", "--end-of-options", f"{head.hex}..{base.hex}"], cwd=cwd)
    text = output.decode("ascii", "replace").strip()
    if not text.isdigit():
        raise GitError("unexpected rev-list --count output")
    return int(text)


def parse_raw(data: bytes) -> Iterator[RawRecord]:
    """Records of ``git diff --raw -z``; ``GitError`` if the output breaks the format."""
    fields = data.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    index = 0
    while index < len(fields):
        header = fields[index].decode("ascii", "replace").split(" ")
        if len(header) != 5 or not header[0].startswith(":") or not header[4]:
            raise GitError("unexpected diff --raw output")
        status = header[4][0]
        count = 2 if status in ("R", "C") else 1
        paths = tuple(fields[index + 1 : index + 1 + count])
        if len(paths) != count:
            raise GitError("truncated diff --raw output")
        yield RawRecord(header[0][1:], header[1], status, paths)
        index += 1 + count


def parse_numstat(data: bytes) -> dict[tuple[bytes, ...], tuple[int | None, int | None]]:
    """Counts of ``git diff --numstat -z`` keyed like ``RawRecord.paths``."""
    fields = data.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    counts: dict[tuple[bytes, ...], tuple[int | None, int | None]] = {}
    index = 0
    while index < len(fields):
        parts = fields[index].split(b"\t", 2)
        if len(parts) != 3:
            raise GitError("unexpected diff --numstat output")
        added, removed, path = parts
        if path:
            key: tuple[bytes, ...] = (path,)
            index += 1
        else:
            key = tuple(fields[index + 1 : index + 3])
            index += 3
        counts[key] = (_count(added), _count(removed))
    return counts


def _count(field: bytes) -> int | None:
    return int(field) if field.isdigit() else None


def _diff_args(policy: IngestPolicy, merge: Sha, head: Sha, *output: str) -> list[str]:
    return [
        "diff",
        *output,
        "-z",
        "--no-abbrev",
        f"-M{policy.rename_similarity}%",
        f"-l{policy.rename_limit}",
        "--no-ext-diff",
        "--no-textconv",
        "--no-relative",
        "--no-color",
        "--ignore-submodules=none",
        "--end-of-options",
        merge.hex,
        head.hex,
        "--",
    ]


def changed_files(
    base: Sha,
    head: Sha,
    *,
    cwd: Path,
    role_of: RoleOf,
    policy: IngestPolicy = DEFAULT_INGEST,
) -> Changes:
    """Every file changed between the merge-base of ``base`` and ``head``, and ``head``."""
    merge, diagnostics = merge_base(base, head, cwd=cwd)
    raw, stderr = run_with_stderr(_diff_args(policy, merge, head, "--raw"), cwd=cwd)
    counts = parse_numstat(run(_diff_args(policy, merge, head, "--numstat"), cwd=cwd))
    found: list[Diagnostic] = list(diagnostics)
    if RENAME_LIMIT_WARNING in stderr:
        found.append(Diagnostic.of(Code.RENAME_LIMIT_HIT, detail=str(policy.rename_limit)))
    files: list[ChangedFile] = []
    for record in parse_raw(raw):
        changed = _to_changed(record, counts.get(record.paths), role_of, policy, found)
        if changed is not None:
            files.append(changed)
    files.sort(key=lambda changed: changed.path)
    found.sort(key=Diagnostic.sort_key)
    return Changes(merge_base=merge, files=tuple(files), diagnostics=tuple(found))


def _to_changed(
    record: RawRecord,
    counts: tuple[int | None, int | None] | None,
    role_of: RoleOf,
    policy: IngestPolicy,
    found: list[Diagnostic],
) -> ChangedFile | None:
    parsed = [RepoPath.parse(raw, policy.max_path_length) for raw in record.paths]
    for path in parsed:
        if path is None:
            found.append(Diagnostic.of(Code.PATH_REJECTED))
    kind = _KIND.get(record.status)
    if kind is None:
        found.append(Diagnostic.of(Code.IGNORED_STATUS, path=parsed[-1], detail=record.status))
        return None
    old: RepoPath | None = None
    old_mode, new_mode = record.old_mode, record.new_mode
    if record.status in ("R", "C"):
        old, path = parsed
        if record.status == "C":
            old = None
        elif old is None and path is not None:
            kind, old_mode = ChangeKind.ADDED, ABSENT  # the old name was refused
        elif path is None and old is not None:
            kind, path, old, new_mode = ChangeKind.DELETED, old, None, ABSENT
    else:
        path = parsed[0]
    if path is None:
        return None
    if counts is None or None in counts:
        found.append(Diagnostic.of(Code.NUMSTAT_UNKNOWN, path=path))
        counts = (None, None)
    return ChangedFile(
        path=path,
        old_path=old,
        kind=kind,
        is_python=_is_python(path, old),
        role=_role(path, old, old_mode, new_mode, role_of, found),
        lines_added=counts[0],
        lines_removed=counts[1],
    )


def _is_python(path: RepoPath, old: RepoPath | None) -> bool:
    return path.value.endswith(PYTHON_SUFFIX) or (
        old is not None and old.value.endswith(PYTHON_SUFFIX)
    )


def _role(
    path: RepoPath,
    old: RepoPath | None,
    old_mode: str,
    new_mode: str,
    role_of: RoleOf,
    found: list[Diagnostic],
) -> Role:
    modes = {old_mode, new_mode} - {ABSENT}
    if SYMLINK in modes:
        found.append(Diagnostic.of(Code.SYMLINK_SKIPPED, path=path))
    if GITLINK in modes:
        found.append(Diagnostic.of(Code.SUBMODULE_SKIPPED, path=path))
    if not modes & REGULAR:
        return Role.OTHER
    python_side = path if path.value.endswith(PYTHON_SUFFIX) or old is None else old
    return role_of(python_side)
