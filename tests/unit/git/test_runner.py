"""The git runner: argument lists, a scrubbed environment, isolation and typed errors.

THREAT_MODEL T3 (option injection), ADR-0002 (PR attributes cannot steer git), ADR-0018.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from prscope.git import runner
from prscope.git.runner import (
    MIN_VERSION,
    CommitNotFound,
    GitError,
    GitTimeout,
    GitTooOld,
    Host,
    InvalidRevision,
    check_version,
    excerpt,
    resolve_commit,
    run,
)
from prscope.model.ids import Sha
from support.repo_builder import BuiltRepo, Fixture, Modify, build

HOSTILE_ATTRIBUTES = b"*.py -diff\n"  # marks a.py binary, so numstat prints "-"
ATTRIBUTES_FIXTURE = Fixture(
    name="attributes",
    base={b"a.py": b"x = 1\n"},
    head=[Modify(b"a.py", b"x = 2\ny = 3\n")],
)


@pytest.fixture(scope="module")
def sha1_repo(tmp_path_factory: pytest.TempPathFactory) -> BuiltRepo:
    return build(ATTRIBUTES_FIXTURE, tmp_path_factory.mktemp("runner") / "sha1", "sha1")


@pytest.fixture(scope="module")
def sha256_repo(tmp_path_factory: pytest.TempPathFactory) -> BuiltRepo:
    return build(ATTRIBUTES_FIXTURE, tmp_path_factory.mktemp("runner") / "sha256", "sha256")


def _numstat(built: BuiltRepo) -> list[str]:
    return ["diff", "--numstat", "-z", "--end-of-options", built.base, built.head]


def _plain_git(cwd: Path, *args: str, env: dict[str, str]) -> bytes:
    """Unisolated git, to show that a hostile setup really steers git."""
    return subprocess.run(
        ["git", *args], cwd=cwd, env=env, capture_output=True, check=True, timeout=60
    ).stdout


@pytest.fixture
def hostile_checkout(sha1_repo: BuiltRepo, tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """A non-bare clone whose work tree and $HOME both say `*.py -diff`."""
    home = tmp_path / "home"
    (home / ".config" / "git").mkdir(parents=True)
    (home / ".config" / "git" / "attributes").write_bytes(HOSTILE_ATTRIBUTES)
    (home / "gitconfig").write_bytes(b"")
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT") if key in os.environ}
    env.update(HOME=str(home), USERPROFILE=str(home), GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")
    env["GIT_CONFIG_GLOBAL"] = str(home / "gitconfig")
    checkout = tmp_path / "checkout"
    _plain_git(tmp_path, "clone", "--quiet", str(sha1_repo.path), str(checkout), env=env)
    (checkout / ".gitattributes").write_bytes(HOSTILE_ATTRIBUTES)
    return checkout, env


def test_pr_and_home_attributes_do_not_steer_git(
    sha1_repo: BuiltRepo, hostile_checkout: tuple[Path, dict[str, str]]
) -> None:
    checkout, env = hostile_checkout
    diff = _numstat(sha1_repo)
    assert _plain_git(checkout, *diff, env=env) == b"-\t-\ta.py\x00"  # the attack works...
    assert run(diff, cwd=checkout) == b"2\t1\ta.py\x00"  # ...and the runner defeats it
    (checkout / ".gitattributes").unlink()
    assert _plain_git(checkout, *diff, env=env) == b"-\t-\ta.py\x00"  # $HOME attributes
    assert run(diff, cwd=checkout) == b"2\t1\ta.py\x00"


def test_info_attributes_belong_to_the_operator_and_still_apply(sha1_repo: BuiltRepo) -> None:
    """$GIT_DIR/info/attributes is in no commit, so a PR cannot write it (ADR-0018)."""
    info = sha1_repo.path / "info"
    info.mkdir(exist_ok=True)
    try:
        (info / "attributes").write_bytes(HOSTILE_ATTRIBUTES)
        assert run(_numstat(sha1_repo), cwd=sha1_repo.path) == b"-\t-\ta.py\x00"
    finally:
        (info / "attributes").unlink()
    assert run(_numstat(sha1_repo), cwd=sha1_repo.path) == b"2\t1\ta.py\x00"


@pytest.mark.parametrize("name", ["sha1_repo", "sha256_repo"])
def test_attr_source_is_the_empty_tree_of_the_repository_format(
    name: str, request: pytest.FixtureRequest
) -> None:
    built: BuiltRepo = request.getfixturevalue(name)
    argv = runner.command(["version"], built.path)
    empty = run(["hash-object", "-t", "tree", "--stdin"], cwd=built.path, stdin=b"")
    assert f"--attr-source={empty.decode().strip()}" in argv
    assert Path(argv[0]).is_absolute()
    assert f"--git-dir={built.path.resolve()}" in argv
    assert not [arg for arg in argv if arg.startswith("safe.directory")]


def test_resolves_commits_in_both_object_formats(
    sha1_repo: BuiltRepo, sha256_repo: BuiltRepo
) -> None:
    assert resolve_commit(sha1_repo.head, cwd=sha1_repo.path) == Sha(sha1_repo.head)
    assert resolve_commit("head", cwd=sha1_repo.path) == Sha(sha1_repo.head)
    assert resolve_commit("head~1", cwd=sha1_repo.path) == Sha(sha1_repo.base)
    assert resolve_commit(sha256_repo.base, cwd=sha256_repo.path) == Sha(sha256_repo.base)


@pytest.mark.parametrize(
    "text",
    ["--upload-pack=touch x", "-h", "--output=/tmp/x", "", "a b", "a\nb", "a\x00b", "x" * 257],
)
def test_option_like_or_malformed_revisions_are_refused_before_git_runs(
    text: str, sha1_repo: BuiltRepo, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("git must not run")

    monkeypatch.setattr(subprocess, "run", forbidden)
    with pytest.raises(InvalidRevision):
        resolve_commit(text, cwd=sha1_repo.path)


@pytest.mark.parametrize("text", ["0" * 40, "no-such-branch", "head^{tree}", "head~5"])
def test_missing_or_non_commit_names_are_a_typed_error(text: str, sha1_repo: BuiltRepo) -> None:
    with pytest.raises(CommitNotFound):
        resolve_commit(text, cwd=sha1_repo.path)


def test_a_tree_id_is_not_a_commit(sha1_repo: BuiltRepo) -> None:
    tree = run(["rev-parse", "--verify", "--end-of-options", "head^{tree}"], cwd=sha1_repo.path)
    with pytest.raises(CommitNotFound):
        resolve_commit(tree.decode().strip(), cwd=sha1_repo.path)


def test_a_slow_command_is_a_typed_timeout(sha1_repo: BuiltRepo) -> None:
    with pytest.raises(GitTimeout):
        run(["log", "--oneline"], cwd=sha1_repo.path, timeout=1e-6)


def test_a_failing_command_carries_the_exit_code_and_a_short_reason(
    sha1_repo: BuiltRepo,
) -> None:
    with pytest.raises(GitError) as raised:
        run(["cat-file", "-t", "--end-of-options", "é" * 500], cwd=sha1_repo.path)
    assert raised.value.returncode == 128
    reason = raised.value.reason
    assert 0 < len(reason) <= 200 and all(" " <= char <= "~" for char in reason)


def test_child_environment_is_built_from_scratch(
    sha1_repo: BuiltRepo, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("GITHUB_TOKEN", "MY_SECRET_KEY", "token_lower", "GIT_DIR", "GIT_EXTERNAL_DIFF"):
        monkeypatch.setenv(name, "leak")
    monkeypatch.setenv("HOME", "leak")
    runner.set_host(Host.from_environment(os.environ))
    seen: list[dict[str, str]] = []
    real = subprocess.run

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(kwargs["env"])
        assert kwargs["shell"] is False and isinstance(args[0], list)
        assert Path(args[0][0]).is_absolute()
        return real(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", spy)
    run(["rev-parse", "--git-dir"], cwd=sha1_repo.path)
    assert seen
    allowed = set(runner.FIXED_ENVIRONMENT) | {"HOME", "USERPROFILE", "PATH", "SYSTEMROOT"}
    for env in seen:
        assert not [k for k in env if "TOKEN" in k.upper() or "SECRET" in k.upper()]
        assert "leak" not in env.values()
        assert set(env) <= allowed
        assert env["GIT_CONFIG_NOSYSTEM"] == "1" and env["LC_ALL"] == "C"
        assert not any(Path(env["HOME"]).iterdir())  # an empty HOME, not the parent's


def test_arguments_must_be_a_list_of_str_without_nul(sha1_repo: BuiltRepo) -> None:
    with pytest.raises(TypeError):
        run("log", cwd=sha1_repo.path)
    with pytest.raises(ValueError):
        run(["log", "a\x00b"], cwd=sha1_repo.path)


def test_version_floor() -> None:
    assert check_version(b"git version 2.54.0.windows.1\n").number == (2, 54, 0)
    assert check_version(b"git version 2.43.0\n").number == MIN_VERSION
    with pytest.raises(GitTooOld):
        check_version(b"git version 2.42.9\n")
    with pytest.raises(GitError):
        check_version(b"something else")
    assert runner.git_version().number >= MIN_VERSION


def test_excerpt_is_short_printable_ascii() -> None:
    assert excerpt(b"fatal: bad \x1b[31mthing\nsecond line") == "fatal: bad ?[31mthing"
    assert len(excerpt(b"x" * 1000)) == 200


def test_git_is_found_only_in_absolute_path_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = runner.git_executable()
    planted = tmp_path / Path(real).name
    planted.write_bytes(b"not git")
    planted.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    runner.set_host(Host(path=os.pathsep.join([".", "", str(Path(real).parent)])))
    assert runner.git_executable() == real


def test_nothing_runs_before_the_host_is_set(sha1_repo: BuiltRepo) -> None:
    runner._host = None
    runner.git_executable.cache_clear()
    with pytest.raises(GitError):
        run(["version"], cwd=sha1_repo.path)
