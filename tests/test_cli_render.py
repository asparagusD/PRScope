"""C8.3: `analyze` outputs and its one line, `render`, `gate` and the job summary (A9,
A17, ADR-0030). Runs the CLI in process; the subprocess path is test_cli_analyze.py."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from prscope import cli
from prscope.model.policy import ExitCode
from prscope.reporting import html
from prscope.reporting.summary import WHERE_IS_THE_COMMENT
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


def _analyze(built: BuiltRepo, out: Path, *extra: str) -> int:
    refs = ["--repo", str(built.path), "--base", built.base, "--head", built.head]
    return cli.main(
        [
            "analyze",
            *refs,
            "--json",
            str(out / "report.json"),
            "--markdown",
            str(out / "a.md"),
            *extra,
        ]
    )


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_render_of_the_json_equals_what_analyze_wrote(
    name: str, repo: Callable[[str], BuiltRepo], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _analyze(repo(name), tmp_path) == ExitCode.OK
    rendered = tmp_path / "r.md"
    code = cli.main(
        ["render", "--from", str(tmp_path / "report.json"), "--markdown", str(rendered)]
    )
    assert code == ExitCode.OK
    assert rendered.read_bytes() == (tmp_path / "a.md").read_bytes()
    out = capsys.readouterr().out
    assert len(out.splitlines()) == 1 and out.startswith("analysed ")


def test_analyze_prints_one_line_and_nothing_else(
    repo: Callable[[str], BuiltRepo], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _analyze(repo("worked-example"), tmp_path) == ExitCode.OK
    captured = capsys.readouterr()
    assert captured.out == "analysed 8 modules, 4 potentially affected, impact 43/100 MEDIUM\n"
    assert captured.err == ""


def test_render_refuses_a_tampered_report(
    repo: Callable[[str], BuiltRepo], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _analyze(repo("worked-example"), tmp_path)
    data = json.loads((tmp_path / "report.json").read_bytes())
    data["risk"]["score"] = 5  # a forged LOW
    data["risk"]["level"] = "low"
    (tmp_path / "forged.json").write_text(json.dumps(data), encoding="utf-8")
    capsys.readouterr()
    target = tmp_path / "forged.md"
    code = cli.main(["render", "--from", str(tmp_path / "forged.json"), "--markdown", str(target)])
    assert code == ExitCode.INVALID_REPORT and int(code) == 3
    assert not target.exists()
    err = capsys.readouterr().err
    assert "/risk/score: risk-arithmetic" in err and err.endswith("problem(s)\n")


def test_render_refuses_an_unreadable_file(tmp_path: Path) -> None:
    code = cli.main(["render", "--from", str(tmp_path / "absent.json"), "--markdown", "x.md"])
    assert code == ExitCode.USAGE


@pytest.mark.parametrize(
    ("name", "fail_on", "expected"),
    [
        ("worked-example", "never", ExitCode.OK),  # 43 MEDIUM
        ("worked-example", "medium", ExitCode.THRESHOLD_REACHED),
        ("worked-example", "high", ExitCode.OK),
        ("pair", "medium", ExitCode.OK),  # 28 LOW
        ("pair", "never", ExitCode.OK),
    ],
)
def test_gate_thresholds(
    name: str,
    fail_on: str,
    expected: ExitCode,
    repo: Callable[[str], BuiltRepo],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _analyze(repo(name), tmp_path)
    capsys.readouterr()
    code = cli.main(["gate", "--from", str(tmp_path / "report.json"), "--fail-on", fail_on])
    assert code == expected
    line = capsys.readouterr().out
    assert line.startswith("gate: impact ") and len(line.splitlines()) == 1


def test_gate_is_never_by_default_and_refuses_an_invalid_report(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    _analyze(repo("worked-example"), tmp_path)
    assert cli.main(["gate", "--from", str(tmp_path / "report.json")]) == ExitCode.OK
    (tmp_path / "bad.json").write_text("{}", encoding="utf-8")
    assert cli.main(["gate", "--from", str(tmp_path / "bad.json"), "--fail-on", "high"]) == 3


def test_the_job_summary_is_appended_not_overwritten(
    repo: Callable[[str], BuiltRepo], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary = tmp_path / "step_summary.md"
    summary.write_text("# An earlier step\n\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    built = repo("worked-example")
    assert _analyze(built, tmp_path, "--summary") == ExitCode.OK
    assert _analyze(built, tmp_path, "--summary") == ExitCode.OK
    text = summary.read_text(encoding="utf-8")
    assert text.startswith("# An earlier step\n\n<!-- PRSCOPE_REPORT -->")
    assert text.count("<!-- PRSCOPE_REPORT -->") == 2
    assert text.count(WHERE_IS_THE_COMMENT) == 2
    comment = (tmp_path / "a.md").read_text(encoding="utf-8")
    assert text == "# An earlier step\n\n" + 2 * (comment + "\n" + WHERE_IS_THE_COMMENT)


def test_without_the_variable_no_summary_is_written(
    repo: Callable[[str], BuiltRepo],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert _analyze(repo("pair"), tmp_path, "--summary") == ExitCode.OK
    assert "GITHUB_STEP_SUMMARY is not set" in capsys.readouterr().err


def test_an_internal_error_still_writes_an_incomplete_report(
    repo: Callable[[str], BuiltRepo],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A21: the comment must never keep describing an older head."""

    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("secret text from a file that must not be echoed")

    monkeypatch.setattr(cli, "analyze", broken)
    assert _analyze(repo("pair"), tmp_path) == ExitCode.INTERNAL_ERROR
    captured = capsys.readouterr()
    assert captured.out == "analysed 0 modules, 0 potentially affected, analysis incomplete\n"
    assert "RuntimeError" in captured.err and "secret text" not in captured.err
    data = json.loads((tmp_path / "report.json").read_bytes())
    assert data["status"] == "incomplete" and data["risk"] is None
    assert [(d["code"], d["detail"]) for d in data["diagnostics"]] == [
        ("internal-error", "RuntimeError")
    ]
    comment = (tmp_path / "a.md").read_text(encoding="utf-8")
    assert comment.splitlines()[1].startswith("**Analysis did not complete** · head <code>")
    code = cli.main(["validate", str(tmp_path / "report.json")])
    assert code == ExitCode.OK


def _embedded(page: bytes) -> object:
    text = page.decode("utf-8")
    start = text.index(html.DATA_OPEN) + len(html.DATA_OPEN)
    return json.loads(text[start : text.index(html.DATA_CLOSE, start)])


def test_html_from_analyze_and_render_is_the_same_page(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    page = tmp_path / "a.html"
    assert _analyze(repo("hostile-paths"), tmp_path, "--html", str(page)) == ExitCode.OK
    report = json.loads((tmp_path / "report.json").read_bytes())
    assert _embedded(page.read_bytes()) == report
    again = tmp_path / "r.html"
    source = str(tmp_path / "report.json")
    assert cli.main(["render", "--from", source, "--html", str(again)]) == ExitCode.OK
    assert again.read_bytes() == page.read_bytes()
    assert cli.main(["render", "--from", source, "--html", str(again)]) == ExitCode.OK
    assert again.read_bytes() == page.read_bytes()  # byte-identical for the same report


def test_render_needs_an_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["render", "--from", str(tmp_path / "x.json")]) == ExitCode.USAGE
    assert "give --markdown, --html or both" in capsys.readouterr().err


def test_render_html_refuses_a_tampered_report(tmp_path: Path) -> None:
    (tmp_path / "bad.json").write_text('{"schema_version": "0.1"}', encoding="utf-8")
    page = tmp_path / "x.html"
    code = cli.main(["render", "--from", str(tmp_path / "bad.json"), "--html", str(page)])
    assert code == ExitCode.INVALID_REPORT and not page.exists()
