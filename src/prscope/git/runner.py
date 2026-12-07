"""The only module that runs git (static-only 5, THREAT_MODEL T3, ADR-0002, ADR-0018).

Every call:
- runs one git binary, found once on the absolute entries of PATH (never the current
  directory), with an argument list and ``shell=False``. PATH and SYSTEMROOT come from
  ``set_host``, which only cli.py calls: no other module reads the environment;
- names the repository with ``--git-dir`` instead of discovering it;
- has a timeout from policy;
- gets an environment built from scratch: only ``PATH`` (and ``SYSTEMROOT`` on Windows) is
  passed on, so no token, secret or ``GIT_*`` variable of the parent reaches git; HOME is
  an empty directory; system and global configuration, the pager, terminal prompts,
  optional locks and replace objects are off, and the locale is C;
- reads attributes from the empty tree (``--attr-source``) and from no global or system
  file, so a ``.gitattributes`` in the pull request cannot change git's output;
- pins the configuration that changes diff output (algorithm, binary threshold, relative
  paths, quoting, colour).

``safe.directory`` is passed, for this one repository path, only when git refuses the
repository for dubious ownership. Git's stderr is captured and only a short printable
excerpt is kept, inside the error. Revision names are checked before git runs, and a
commit is accepted only as a full id after ``rev-parse --verify --end-of-options``.
"""

from __future__ import annotations

import functools
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import weakref
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from prscope.model.ids import Sha
from prscope.model.policy import DEFAULT_INGEST

MIN_VERSION = (2, 43, 0)  # --attr-source (2.41) without its segfault (fixed in 2.43), ADR-0018
EMPTY_TREE = {
    "sha1": "4b825dc642cb6eb9a060e54bf8d69288fbee4904",
    "sha256": "6ef19b41225c5369f1c104d45d8d85efa9b057b53b14b4b9b939dd74decc5321",
}
NULL_FILE = "/dev/null"  # understood by git on every platform, including Git for Windows
GLOBAL_OPTIONS = ("--no-pager", "--no-replace-objects", "--no-optional-locks")
CONFIG = (
    "core.attributesFile=" + NULL_FILE,
    "core.bigFileThreshold=512m",
    "core.fsmonitor=false",
    "core.quotePath=false",
    "color.ui=false",
    "diff.algorithm=myers",
    "diff.relative=false",
)
FIXED_ENVIRONMENT = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_SYSTEM": NULL_FILE,
    "GIT_CONFIG_GLOBAL": NULL_FILE,
    "GIT_ATTR_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_PAGER": "cat",
    "PAGER": "cat",
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "LC_ALL": "C",
    "LANG": "C",
}
DUBIOUS_OWNERSHIP = b"detected dubious ownership"
_VERSION = re.compile(rb"git version (\d+)\.(\d+)\.(\d+)")
_REVISION = re.compile(r"[\x21-\x7e]+")  # printable ASCII without space; refs allow no more


class GitError(Exception):
    """Git failed. ``reason`` is a short printable excerpt of stderr, never the raw bytes."""

    def __init__(self, reason: str, returncode: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.returncode = returncode


class GitTimeout(GitError):
    """Git did not finish within the policy timeout and was killed."""


class GitMissing(GitError):
    """No git executable on PATH: the environment, never the commits, is at fault."""


class GitTooOld(GitError):
    """The installed git lacks an option the runner depends on."""


class CommitNotFound(GitError):
    """The revision does not name a commit in this repository."""


class InvalidRevision(ValueError):
    """The revision text was refused before git ran (it could be read as an option)."""


@dataclass(frozen=True, slots=True)
class Host:
    """The two values git needs from the parent environment; nothing else is passed on."""

    path: str
    systemroot: str | None = None  # Windows processes need it to start

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> Host:
        return cls(path=environ.get("PATH", ""), systemroot=environ.get("SYSTEMROOT"))


_host: Host | None = None


def set_host(host: Host) -> None:
    """Called once by cli.py with values from the environment, before any git call."""
    global _host
    _host = host
    git_executable.cache_clear()
    git_version.cache_clear()


def _require_host() -> Host:
    if _host is None:
        raise GitError("the git host environment was not set (runner.set_host)")
    return _host


@dataclass(frozen=True, slots=True)
class GitVersion:
    text: str  # the full `git version` line, recorded in the report (A16)
    number: tuple[int, int, int]


def check_version(output: bytes) -> GitVersion:
    """Parse ``git version`` output and refuse versions older than ``MIN_VERSION``."""
    match = _VERSION.match(output)
    if match is None:
        raise GitError("unrecognised `git version` output")
    number = (int(match[1]), int(match[2]), int(match[3]))
    text = excerpt(output, 64)
    if number < MIN_VERSION:
        minimum = ".".join(str(part) for part in MIN_VERSION)
        raise GitTooOld(f"git {minimum} or newer is required; found {text}")
    return GitVersion(text=text, number=number)


def excerpt(stderr: bytes, limit: int = DEFAULT_INGEST.git_error_excerpt_chars) -> str:
    """The first line of ``stderr`` as printable ASCII, at most ``limit`` characters."""
    first = stderr.strip().split(b"\n", 1)[0].decode("ascii", "replace")
    printable = "".join(char if " " <= char <= "~" else "?" for char in first)
    return printable[:limit]


@functools.cache
def git_executable() -> str:
    """The absolute path of git, searched only in absolute PATH entries."""
    name = "git.exe" if sys.platform == "win32" else "git"
    for entry in _require_host().path.split(os.pathsep):
        directory = Path(entry)
        if not entry or not directory.is_absolute():
            continue
        candidate = directory / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise GitMissing("git is not installed or not on PATH")


@functools.cache
def _home() -> tempfile.TemporaryDirectory[str]:
    """An empty directory used as HOME, created on first use, removed at process exit."""
    return tempfile.TemporaryDirectory(prefix="prscope-home-")


def _empty_home() -> str:
    return _home().name


def _environment() -> dict[str, str]:
    host = _require_host()
    env = {"PATH": host.path}
    if host.systemroot is not None:
        env["SYSTEMROOT"] = host.systemroot
    env.update(FIXED_ENVIRONMENT)
    env["HOME"] = env["USERPROFILE"] = _empty_home()
    return env


def _spawn(
    argv: list[str], cwd: Path, stdin: bytes | None, timeout: float
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            argv,
            input=stdin,
            stdin=None if stdin is not None else subprocess.DEVNULL,
            capture_output=True,
            env=_environment(),
            cwd=cwd,
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as error:
        raise GitTimeout(f"git timed out after {timeout:g} s") from error


@functools.cache
def git_version() -> GitVersion:
    """Checked once per process: the installed git, or ``GitTooOld``."""
    home = Path(_empty_home())
    result = _spawn([git_executable(), "version"], home, None, DEFAULT_INGEST.git_timeout_seconds)
    if result.returncode != 0:
        raise GitError(excerpt(result.stderr), result.returncode)
    return check_version(result.stdout)


def git_dir(repo: Path) -> Path:
    """The repository's git directory: ``repo/.git`` for a checkout, else ``repo`` (bare)."""
    dot_git = repo / ".git"
    return dot_git if dot_git.exists() else repo


def _base_argv(repo: Path, trust: bool) -> list[str]:
    argv = [git_executable(), *GLOBAL_OPTIONS, "--git-dir=" + str(git_dir(repo))]
    if trust:
        argv += ["-c", "safe.directory=" + repo.as_posix()]
    for setting in CONFIG:
        argv += ["-c", setting]
    return argv


_trusted: set[Path] = set()  # repositories git accepted only with safe.directory


def _execute(
    repo: Path, args: Sequence[str], stdin: bytes | None, timeout: float, attr_source: bool
) -> subprocess.CompletedProcess[bytes]:
    def once(trust: bool) -> subprocess.CompletedProcess[bytes]:
        argv = _base_argv(repo, trust)
        if attr_source:
            argv.append("--attr-source=" + EMPTY_TREE[_object_format(repo)])
        return _spawn([*argv, *args], repo, stdin, timeout)

    result = once(trust=repo in _trusted)
    if result.returncode != 0 and DUBIOUS_OWNERSHIP in result.stderr and repo not in _trusted:
        result = once(trust=True)  # this one path, never "*" (ADR-0018)
        if result.returncode == 0:
            _trusted.add(repo)
    if result.returncode != 0:
        raise GitError(excerpt(result.stderr), result.returncode)
    return result


@functools.cache
def _object_format(repo: Path) -> str:
    output = _execute(
        repo,
        ["rev-parse", "--show-object-format"],
        None,
        DEFAULT_INGEST.git_timeout_seconds,
        attr_source=False,
    ).stdout
    name = output.decode("ascii", "replace").strip()
    if name not in EMPTY_TREE:
        raise GitError("unsupported object format")
    return name


def _check_arguments(args: Sequence[str]) -> None:
    if isinstance(args, str) or not all(isinstance(arg, str) for arg in args):
        raise TypeError("git arguments are a sequence of str")
    if any("\x00" in arg for arg in args):
        raise ValueError("git arguments cannot contain NUL")


def command(args: Sequence[str], repo: Path) -> list[str]:
    """The argv ``run`` executes for ``args`` in ``repo``."""
    _check_arguments(args)
    repo = repo.resolve()
    attr_source = "--attr-source=" + EMPTY_TREE[_object_format(repo)]
    return [*_base_argv(repo, trust=repo in _trusted), attr_source, *args]


def run(
    args: Sequence[str],
    *,
    cwd: Path,
    stdin: bytes | None = None,
    timeout: float | None = None,
) -> bytes:
    """Run ``git <args>`` on the repository at ``cwd`` and return stdout.

    Raises ``GitTooOld`` before anything else runs on an old git, ``GitTimeout`` when the
    policy timeout passes and ``GitError`` (with the exit code) on a non-zero exit.
    """
    return run_with_stderr(args, cwd=cwd, stdin=stdin, timeout=timeout)[0]


def run_with_stderr(
    args: Sequence[str],
    *,
    cwd: Path,
    stdin: bytes | None = None,
    timeout: float | None = None,
) -> tuple[bytes, bytes]:
    """``run``, also returning stderr of a successful call so the caller can look for a
    known warning. The stderr bytes are matched, never printed or logged."""
    _check_arguments(args)
    git_version()
    limit = DEFAULT_INGEST.git_timeout_seconds if timeout is None else timeout
    result = _execute(cwd.resolve(), args, stdin, limit, attr_source=True)
    return result.stdout, result.stderr


def resolve_commit(text: str, *, cwd: Path) -> Sha:
    """The full id of the commit ``text`` names, or ``InvalidRevision``/``CommitNotFound``.

    Text that could be read as an option, or that holds a space or control character, is
    refused before git runs. ``--end-of-options`` and ``^{commit}`` then make git accept
    only a name that resolves to a commit.
    """
    if (
        not text
        or len(text) > DEFAULT_INGEST.max_revision_length
        or text.startswith("-")
        or _REVISION.fullmatch(text) is None
    ):
        raise InvalidRevision("not a revision name")
    try:
        output = run(
            ["rev-parse", "--verify", "--quiet", "--end-of-options", text + "^{commit}"],
            cwd=cwd,
        )
    except (GitTimeout, GitMissing):
        raise  # not an answer about the commit: a missing git is never "no such commit"
    except GitError as error:
        raise CommitNotFound("no commit with that name", error.returncode) from error
    sha = Sha.parse(output.decode("ascii", "replace").strip())
    if sha is None:
        raise GitError("rev-parse did not print a full object id")
    return sha


@dataclass(frozen=True, slots=True)
class BlobReply:
    """One ``cat-file --batch`` reply: ``None`` content means git reported it missing."""

    type: str
    content: bytes | None


class BatchReader:
    """One long-lived ``git cat-file --batch`` for a repository (ADR-0019).

    - **One request in flight:** a full hexadecimal id and a newline; the reply is read to
      its end before the next request. git flushes after each object unless ``--buffer``
      is given, so the reader never waits on unflushed output.
    - **Strict framing:** the header must end in a newline within ``HEADER_LIMIT`` bytes,
      echo the requested id, name a known type and give a size no larger than
      ``max_size``; then exactly that many bytes and one newline follow. Anything else is
      a ``GitError``.
    - **Dead after any fault:** a framing error, a broken pipe or a timeout closes git,
      and every later read raises, so a stream that is out of step is never used again.
    - **Time:** each read gets the per-call timeout, never more than what is left of
      ``git_batch_seconds`` for the whole reader. A timer kills git when it passes; a
      lock and a token stop a late timer from killing a healthy process.
    - **Lifetime:** stderr goes nowhere, so it cannot fill a pipe. ``close`` (or leaving
      the ``with`` block, or garbage collection) closes both pipes, waits, and kills.
    """

    HEADER_LIMIT = 256  # "<64 hex> <type> <decimal size>\n" is far shorter
    TYPES = frozenset({b"blob", b"tree", b"commit", b"tag"})

    def __init__(self, repo: Path, timeout: float | None = None) -> None:
        git_version()
        self._repo = repo.resolve()
        self._timeout = DEFAULT_INGEST.git_timeout_seconds if timeout is None else timeout
        self._deadline = time.monotonic() + DEFAULT_INGEST.git_batch_seconds
        self._process: subprocess.Popen[bytes] | None = None
        self._finalizer: weakref.finalize[[subprocess.Popen[bytes], float], BatchReader] | None = (
            None
        )
        self._lock = threading.Lock()
        self._active: object | None = None
        self._dead = False
        self.requests = 0

    def __enter__(self) -> BatchReader:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _start(self) -> subprocess.Popen[bytes]:
        if self._dead:
            raise GitError("the cat-file reader was closed after an error")
        if self._process is None:
            argv = command(["cat-file", "--batch"], self._repo)
            self._process = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=_environment(),
                cwd=self._repo,
                shell=False,
            )
            self._finalizer = weakref.finalize(self, _end_process, self._process, 0.0)
        return self._process

    def read(self, oid: Sha, max_size: int) -> BlobReply:
        """The object ``oid``; a size above ``max_size`` is refused (and ends the reader)."""
        process = self._start()
        stdin, stdout = process.stdin, process.stdout
        if stdin is None or stdout is None:
            raise GitError("cat-file has no pipes")
        limit = min(self._timeout, self._deadline - time.monotonic())
        if limit <= 0:
            self._fail()
            raise GitTimeout("the cat-file reader used up its time budget")
        token, expired = object(), threading.Event()

        def kill() -> None:
            with self._lock:
                if self._active is token:
                    expired.set()
                    process.kill()

        with self._lock:
            self._active = token
        timer = threading.Timer(limit, kill)
        timer.start()
        try:
            self.requests += 1
            stdin.write(oid.hex.encode("ascii") + b"\n")
            stdin.flush()
            reply = self._reply(stdout, oid, max_size)
            if expired.is_set():  # the reply was already in the pipe, but git is gone
                raise GitError("cat-file read passed its deadline")
            return reply
        except (OSError, ValueError, GitError) as error:
            self._fail()
            if expired.is_set():
                raise GitTimeout(f"git cat-file timed out after {limit:g} s") from error
            if isinstance(error, GitError):
                raise
            raise GitError("git cat-file --batch stopped") from error
        finally:
            with self._lock:
                self._active = None
            timer.cancel()

    def _reply(self, stdout: IO[bytes], oid: Sha, max_size: int) -> BlobReply:
        header = stdout.readline(self.HEADER_LIMIT)
        if not header.endswith(b"\n"):
            raise GitError("truncated cat-file header")
        fields = header[:-1].split(b" ")
        if fields[0] != oid.hex.encode("ascii"):
            raise GitError("cat-file answered a different object")
        if fields[1:] == [b"missing"]:
            return BlobReply(type="missing", content=None)
        if len(fields) != 3 or fields[1] not in self.TYPES or not fields[2].isdigit():
            raise GitError("unexpected cat-file header")
        size = int(fields[2])
        if size > max_size:
            raise GitError("cat-file object is larger than allowed")
        content = stdout.read(size)
        if len(content) != size or stdout.read(1) != b"\n":
            raise GitError("truncated cat-file reply")
        return BlobReply(type=fields[1].decode("ascii"), content=content)

    def _fail(self) -> None:
        self._dead = True
        self.close()

    def close(self) -> None:
        """End git deterministically; safe to call more than once."""
        process, self._process = self._process, None
        if self._finalizer is not None:
            self._finalizer.detach()
            self._finalizer = None
        if process is not None:
            _end_process(process, self._timeout)


def _end_process(process: subprocess.Popen[bytes], wait: float) -> None:
    """Close both pipes first (so git cannot block writing), then wait, then kill."""
    for pipe in (process.stdin, process.stdout):
        if pipe is not None:
            try:
                pipe.close()
            except OSError:
                pass
    try:
        process.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
