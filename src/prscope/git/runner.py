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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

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
    raise GitError("git is not installed or not on PATH")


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


def _execute(
    repo: Path, args: Sequence[str], stdin: bytes | None, timeout: float, attr_source: bool
) -> subprocess.CompletedProcess[bytes]:
    def once(trust: bool) -> subprocess.CompletedProcess[bytes]:
        argv = _base_argv(repo, trust)
        if attr_source:
            argv.append("--attr-source=" + EMPTY_TREE[_object_format(repo)])
        return _spawn([*argv, *args], repo, stdin, timeout)

    result = once(trust=False)
    if result.returncode != 0 and DUBIOUS_OWNERSHIP in result.stderr:
        result = once(trust=True)  # this one path, never "*" (ADR-0018)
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
    """The argv ``run`` executes first for ``args`` in ``repo`` (without safe.directory)."""
    _check_arguments(args)
    repo = repo.resolve()
    attr_source = "--attr-source=" + EMPTY_TREE[_object_format(repo)]
    return [*_base_argv(repo, trust=False), attr_source, *args]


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
    except GitTimeout:
        raise
    except GitError as error:
        raise CommitNotFound("no commit with that name", error.returncode) from error
    sha = Sha.parse(output.decode("ascii", "replace").strip())
    if sha is None:
        raise GitError("rev-parse did not print a full object id")
    return sha
