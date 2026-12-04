"""`prscope publish FILE --pr N` end to end against the fake GitHub API (C8.4).

Only the client seam is replaced, so the test can use the fake's plain-http loopback
address; everything else (validation, rendering, the context, the publisher) is the CLI's.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from prscope import cli
from prscope.github.client import Client
from prscope.github.context import Context, Token
from prscope.model.policy import ExitCode
from prscope.reporting.markdown import MARKER
from publish.fake_github import FakeGitHub, Scripted
from support.repo_builder import BuiltRepo

SENTINEL = "prscope-test-token-7f3a9c41"
REPO = "octo/demo"


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGitHub]:
    with FakeGitHub() as server:
        monkeypatch.setattr(
            cli,
            "_client",
            lambda context: Client(
                server.base_url, context.token, allow_loopback_http=True, sleep=lambda _: None
            ),
        )
        monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
        monkeypatch.setenv("GITHUB_TOKEN", SENTINEL)
        monkeypatch.delenv("GITHUB_API_URL", raising=False)
        yield server


@pytest.fixture
def report(repo: Callable[[str], BuiltRepo], tmp_path: Path) -> Path:
    built = repo("worked-example")
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    out = tmp_path / "report.json"
    meta = ["--repository", REPO, "--pr-number", "7"]
    assert cli.main(["analyze", *refs, *meta, "--json", str(out)]) == ExitCode.OK
    return out


def test_publish_creates_then_edits_one_comment(
    fake: FakeGitHub, report: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.OK
    first = capsys.readouterr().out
    assert first.startswith("comment created (id ")
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.OK
    assert capsys.readouterr().out.startswith("comment edited (id ")
    bodies = fake.bodies(7)
    assert len(bodies) == 1 and bodies[0].startswith(MARKER + "\n**Potential change impact")


def test_dry_run_writes_nothing(
    fake: FakeGitHub, report: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert cli.main(["publish", str(report), "--pr", "7", "--dry-run"]) == ExitCode.OK
    assert capsys.readouterr().out == "dry run: would create the comment\n"
    assert {r.method for r in fake.requests} == {"GET"}


def test_a_read_only_token_is_a_notice_and_exit_0(
    fake: FakeGitHub, report: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake.script.append(Scripted("POST", 403, body=b'{"message": "Resource not accessible"}'))
    capsys.readouterr()
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.OK
    assert capsys.readouterr().out == (
        "comment skipped: this run's token cannot write; the report is in the job summary\n"
    )


def test_a_report_for_another_pull_request_is_refused(
    fake: FakeGitHub, report: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["publish", str(report), "--pr", "8"]) == ExitCode.INVALID_REPORT
    assert fake.requests == []
    data = json.loads(report.read_bytes())
    data["pull_request"]["repository"] = "someone/else"
    report.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.INVALID_REPORT
    assert fake.requests == []


def test_a_tampered_report_is_never_posted(fake: FakeGitHub, report: Path) -> None:
    data = json.loads(report.read_bytes())
    data["risk"]["score"] = 3
    report.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.INVALID_REPORT
    assert fake.requests == []


def test_a_missing_token_is_a_usage_error_without_any_request(
    fake: FakeGitHub,
    report: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN")
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.USAGE
    assert "GITHUB_TOKEN must be set" in capsys.readouterr().err
    assert fake.requests == []


def test_failures_never_print_the_token(
    fake: FakeGitHub, report: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake.script += [Scripted("GET", 500)] * 3
    assert cli.main(["publish", str(report), "--pr", "7"]) == ExitCode.INTERNAL_ERROR
    out, err = capsys.readouterr()
    assert "publish failed: GitHub API 500" in err
    assert SENTINEL not in out + err


@pytest.mark.parametrize("author", ["", "a b", "x" * 60, "evil[bot]]", "@user"])
def test_a_bad_author_is_a_usage_error(report: Path, author: str) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.main(["publish", str(report), "--pr", "7", "--author", author])
    assert raised.value.code == ExitCode.USAGE


def test_the_cli_uses_https_from_the_environment() -> None:
    context = Context("o/r", "https://api.github.com", Token("t"))
    assert cli._client(context).base_url == "https://api.github.com"
