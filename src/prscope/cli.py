"""Command-line entry point. Argument parsing and exit codes only, never analysis logic.

Exit codes (SPEC §6, A17): 0 the analysis ran; 1 an internal error; 2 invalid usage or an
invalid commit id. Errors are one line on stderr; --debug adds the traceback.

Subcommands arrive one per feature chunk (A17): C2.4 adds ``analyze``, C3.5 ``changes``,
C4.5 ``imports``, C5.5 ``graph``, C6.5 ``why``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import traceback
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn, TextIO

from prscope import __version__
from prscope.git import runner
from prscope.github import publisher
from prscope.github.artifacts import has_explorer
from prscope.github.client import Client, GitHubError
from prscope.github.context import (
    DEFAULT_API_URL,
    Context,
    ContextError,
    event_path,
    from_environment,
)
from prscope.github.run import (
    ALWAYS_PROTECTED,
    Settings,
    decide,
    parse_event,
    still_head,
)
from prscope.model.paths import RepoPath
from prscope.model.policy import (
    DEFAULT_COMMENT,
    DEFAULT_INGEST,
    DEFAULT_PUBLISH,
    DEFAULT_REPORT,
    ExitCode,
)
from prscope.model.report_schema import REPOSITORY_CAP, REPOSITORY_PATTERN, SCHEMA_VERSION
from prscope.pipeline import (
    AnalyzeRequest,
    NotAPythonFile,
    analyze,
    detect_changes,
    explain_file,
    graph_at,
    incomplete_report,
    inspect_file,
    risk_at,
    why_at,
)
from prscope.reporting import changes as changes_output
from prscope.reporting import explain_risk as explain_output
from prscope.reporting import graph as graph_output
from prscope.reporting import html, markdown, notices, report_json, summary, validate
from prscope.reporting import imports as imports_output
from prscope.reporting import why as why_output
from prscope.reporting.text import terminal
from prscope.reporting.view import ReportView, from_json

EXIT_OK = ExitCode.OK
EXIT_INTERNAL_ERROR = ExitCode.INTERNAL_ERROR
EXIT_USAGE = ExitCode.USAGE
EXIT_INVALID_REPORT = ExitCode.INVALID_REPORT
EXIT_THRESHOLD_REACHED = ExitCode.THRESHOLD_REACHED
OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
MAX_NUMBER_DIGITS = 15  # below 2**53, so the number survives JavaScript (web/)


class _Parser(argparse.ArgumentParser):
    """An ArgumentParser whose errors are a single line on stderr."""

    def error(self, message: str) -> NoReturn:
        sys.stderr.write(f"{self.prog}: error: {message}\n")
        sys.exit(EXIT_USAGE)


def _object_id(value: str) -> str:
    if not OBJECT_ID.fullmatch(value):
        raise argparse.ArgumentTypeError(
            "expected a full lowercase commit id (40 or 64 hexadecimal characters)"
        )
    return value


def _repository(value: str) -> str:
    if len(value) > REPOSITORY_CAP or re.fullmatch(REPOSITORY_PATTERN, value) is None:
        raise argparse.ArgumentTypeError("expected owner/name")
    return value


def _run_id(value: str) -> int:
    if not (value.isascii() and value.isdigit() and len(value) <= MAX_NUMBER_DIGITS):
        raise argparse.ArgumentTypeError("expected a workflow run id (digits)")
    if int(value) < 1:
        raise argparse.ArgumentTypeError("expected a workflow run id (digits)")
    return int(value)


def _pr_number(value: str) -> int:
    if not value.isascii() or not value.isdigit() or len(value) > MAX_NUMBER_DIGITS:
        raise argparse.ArgumentTypeError("expected a positive pull request number")
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive pull request number")
    return number


def _parser() -> _Parser:
    parser = _Parser(prog="prscope", description="Potential blast radius of a pull request.")
    parser.add_argument("--version", action="version", version=f"prscope {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    run = commands.add_parser("analyze", help="analyse two commits and write the report")
    run.add_argument("--repo", type=Path, default=Path("."), help="the repository (default .)")
    run.add_argument("--base", type=_object_id, required=True, help="base commit id")
    run.add_argument("--head", type=_object_id, required=True, help="head commit id")
    run.add_argument("--json", type=Path, help="write report.json here (default: stdout)")
    run.add_argument("--markdown", type=Path, help="write the Markdown comment here")
    run.add_argument("--html", type=Path, help="write the one-file HTML explorer here")
    run.add_argument(
        "--summary",
        action="store_true",
        help="append the report to the file named by GITHUB_STEP_SUMMARY, when it is set",
    )
    run.add_argument("--repository", type=_repository, help="owner/name, carried into report.json")
    run.add_argument(
        "--pr-number", type=_pr_number, help="the pull request number, carried into report.json"
    )
    run.add_argument(
        "--config",
        type=Path,
        help="local use: read [tool.prscope] from this file instead of the merge-base",
    )
    run.add_argument("--debug", action="store_true", help="print a traceback on failure")
    listing = commands.add_parser("changes", help="list the changed files (for debugging)")
    listing.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    listing.add_argument("--base", type=_object_id, required=True, help="base commit id")
    listing.add_argument("--head", type=_object_id, required=True, help="head commit id")
    listing.add_argument("--json", action="store_true", help="print JSON instead of lines")
    listing.add_argument("--debug", action="store_true", help="print a traceback on failure")
    one = commands.add_parser("imports", help="print one file's import records (debugging)")
    one.add_argument("path", help="the repository path of a .py file")
    one.add_argument("--at", type=_object_id, required=True, help="commit id")
    one.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    one.add_argument("--json", action="store_true", help="print JSON instead of lines")
    one.add_argument("--debug", action="store_true", help="print a traceback on failure")
    graph = commands.add_parser("graph", help="print one commit's import graph (debugging)")
    graph.add_argument("--at", type=_object_id, required=True, help="commit id")
    graph.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    graph.add_argument(
        "--format", choices=("text", "json", "mermaid"), default="text", help="output format"
    )
    graph.add_argument(
        "--explain", metavar="PATH", help="show how each import of one file resolves"
    )
    graph.add_argument("--debug", action="store_true", help="print a traceback on failure")
    why = commands.add_parser("why", help="explain why one file is or is not affected")
    why.add_argument("path", help="the repository path of a .py file at head")
    why.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    why.add_argument("--base", type=_object_id, required=True, help="base commit id")
    why.add_argument("--head", type=_object_id, required=True, help="head commit id")
    why.add_argument("--debug", action="store_true", help="print a traceback on failure")
    explain = commands.add_parser("explain-risk", help="show how the impact score was computed")
    explain.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    explain.add_argument("--base", type=_object_id, required=True, help="base commit id")
    explain.add_argument("--head", type=_object_id, required=True, help="head commit id")
    explain.add_argument("--config", type=Path, help="local use: [tool.prscope] from this file")
    explain.add_argument("--debug", action="store_true", help="print a traceback on failure")
    check = commands.add_parser("validate", help="check a report.json against its schema")
    check.add_argument("file", type=Path, help="the report.json to check")
    render = commands.add_parser("render", help="validate a report.json, then render it")
    render.add_argument("--from", dest="source", type=Path, required=True, help="report.json")
    render.add_argument("--markdown", type=Path, help="write the comment here")
    render.add_argument("--html", type=Path, help="write the one-file HTML explorer here")
    render.add_argument(
        "--summary", action="store_true", help="also append the job summary (GITHUB_STEP_SUMMARY)"
    )
    gate = commands.add_parser(
        "gate", help="optional: exit 4 when the impact level reaches --fail-on (ADR-0030)"
    )
    gate.add_argument("--from", dest="source", type=Path, required=True, help="report.json")
    gate.add_argument("--fail-on", choices=sorted(LEVELS), default="never")
    post = commands.add_parser(
        "publish", help="validate a report.json, render it, then create or edit the comment"
    )
    post.add_argument("source", type=Path, help="the report.json to publish")
    post.add_argument("--pr", type=_pr_number, required=True, help="pull request number")
    post.add_argument(
        "--author",
        type=_author,
        default=publisher.DEFAULT_AUTHOR,
        help="the bot login that owns the comment (default github-actions[bot])",
    )
    post.add_argument("--dry-run", action="store_true", help="read, never write")
    run = commands.add_parser(
        "publish-run", help="the privileged job: verify the workflow_run, then publish"
    )
    run.add_argument(
        "--analyze-path",
        required=True,
        help="the analyze workflow file the run must come from (ADR-0017)",
    )
    run.add_argument(
        "--base-branch",
        action="append",
        help="a base branch to publish for (repeatable; default: the default branch)",
    )
    run.add_argument(
        "--protected-path",
        action="append",
        help="another path prefix whose change gets only a notice (repeatable; .github/ is "
        "always one, ADR-0062)",
    )
    run.add_argument(
        "--author", type=_author, default=publisher.DEFAULT_AUTHOR, help="the bot login"
    )
    run.add_argument(
        "--run-id",
        type=_run_id,
        help="the triggering run's id: the footer then names its explorer artifact, if any",
    )
    run.add_argument("--dry-run", action="store_true", help="read, never write")
    return parser


def _validate(args: argparse.Namespace) -> int:
    """Exit 0 when the report is valid, 2 when it is not (invalid input, A17)."""
    limit = DEFAULT_REPORT.max_report_read_bytes
    try:
        with args.file.open("rb") as handle:
            raw = handle.read(limit + 1)  # one byte over is enough to refuse the size
    except OSError:
        sys.stderr.write("prscope: error: the report file cannot be read\n")
        return EXIT_USAGE
    result = validate.check(raw)
    if result.valid:
        sys.stdout.write(f"valid: report.json schema {SCHEMA_VERSION}\n")
        return EXIT_OK
    for problem in result.problems:
        where = terminal(problem.pointer) or "(document)"
        sys.stdout.write(f"{where}: {problem.code}: {problem.message}\n")
    sys.stdout.write(f"invalid: {len(result.problems)} problem(s)\n")
    return EXIT_INVALID_REPORT


def _explain_risk(args: argparse.Namespace) -> int:
    try:
        config = _config_file(args.config)
    except OSError:
        sys.stderr.write("prscope: error: the --config file cannot be read\n")
        return EXIT_USAGE
    request = AnalyzeRequest(repo=args.repo, base=args.base, head=args.head, config=config)
    view = risk_at(request)
    refs = (args.base, args.head, view.changes.merge_base.hex)
    text = explain_output.render_text(
        view.risk, view.config.source, view.roots, refs, view.config.risk
    )
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def _analyze(args: argparse.Namespace) -> int:
    try:
        config = _config_file(args.config)
    except OSError:
        sys.stderr.write("prscope: error: the --config file cannot be read\n")
        return EXIT_USAGE
    request = AnalyzeRequest(repo=args.repo, base=args.base, head=args.head, config=config)
    failure: str | None = None
    try:
        report = analyze(request, repository=args.repository, number=args.pr_number)
    except (runner.CommitNotFound, runner.InvalidRevision):
        raise  # a usage error: no report describes commits that are not there
    except Exception as error:  # A21: still write a report that says so, then exit 1
        if args.debug:
            traceback.print_exc()
        failure = type(error).__name__
        report = incomplete_report(
            args.base, args.head, failure, repository=args.repository, number=args.pr_number
        )
    payload = report_json.write(report)
    checked = validate.check(payload)
    if checked.report is None:  # the writer never emits what the validator refuses (C8.1)
        sys.stderr.write("prscope: error: the report failed its own validation\n")
        return EXIT_INTERNAL_ERROR
    view = from_json(checked.report)
    if failure is not None:
        sys.stderr.write(
            f"prscope: analysis failed ({failure}); an incomplete report was written\n"
        )
    if args.json is not None:
        args.json.write_bytes(payload)
    if args.markdown is not None:
        args.markdown.write_bytes(markdown.render(view).encode("utf-8"))
    if args.html is not None:
        args.html.write_bytes(html.render(payload))
    if args.summary:
        _append_summary(view)
    sys.stdout.write(summary.one_line(view) + "\n")
    return EXIT_OK if failure is None else EXIT_INTERNAL_ERROR


def _append_summary(view: ReportView) -> None:
    """Append the job summary to the file GITHUB_STEP_SUMMARY names, when it is set (A9).
    Appending keeps what earlier steps wrote; the runner owns that file."""
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if not target:
        sys.stderr.write("prscope: GITHUB_STEP_SUMMARY is not set; no job summary written\n")
        return
    with open(target, "ab") as handle:
        handle.write(summary.render(view).encode("utf-8"))


def _read_report(path: Path) -> bytes | None:
    """At most one byte over the read cap, so a larger file is refused without reading it."""
    try:
        with path.open("rb") as handle:
            return handle.read(DEFAULT_REPORT.max_report_read_bytes + 1)
    except OSError:
        sys.stderr.write("prscope: error: the report file cannot be read\n")
        return None


def _problems(problems: Sequence[validate.Problem], out: TextIO) -> None:
    for problem in problems:
        where = terminal(problem.pointer) or "(document)"
        out.write(f"{where}: {problem.code}: {problem.message}\n")
    out.write(f"invalid: {len(problems)} problem(s)\n")


def _render(args: argparse.Namespace) -> int:
    """Validate report.json strictly, then render it: what the privileged job runs."""
    if args.markdown is None and args.html is None:
        sys.stderr.write("prscope render: error: give --markdown, --html or both\n")
        return EXIT_USAGE
    raw = _read_report(args.source)
    if raw is None:
        return EXIT_USAGE
    checked = validate.check(raw)
    if checked.report is None:
        _problems(checked.problems, sys.stderr)
        return EXIT_INVALID_REPORT
    view = from_json(checked.report)
    if args.markdown is not None:
        args.markdown.write_bytes(markdown.render(view).encode("utf-8"))
    if args.html is not None:
        args.html.write_bytes(html.render(raw))
    if args.summary:
        _append_summary(view)
    return EXIT_OK


AUTHOR = re.compile(r"[A-Za-z0-9-]{1,39}(\[bot\])?")


def _author(value: str) -> str:
    if AUTHOR.fullmatch(value) is None:
        raise argparse.ArgumentTypeError("expected a GitHub login, e.g. github-actions[bot]")
    return value


def _client(context: Context) -> Client:
    """The HTTPS client for the API the workflow names (a seam for the CLI tests)."""
    return Client(context.api_url, context.token)


def _publish(args: argparse.Namespace) -> int:
    """Validate report.json, render the comment here, then create or edit the one PRScope
    comment on --pr (SPEC §7, A22). Never posts text it did not render."""
    raw = _read_report(args.source)
    if raw is None:
        return EXIT_USAGE
    checked = validate.check(raw)
    if checked.report is None:
        _problems(checked.problems, sys.stderr)
        return EXIT_INVALID_REPORT
    view = from_json(checked.report)
    try:
        context = from_environment()
    except ContextError as error:
        sys.stderr.write(f"prscope: error: {error}\n")
        return EXIT_USAGE
    if view.number is not None and view.number != args.pr:
        sys.stderr.write("prscope: error: the report names a different pull request\n")
        return EXIT_INVALID_REPORT
    if view.repository is not None and view.repository != context.repository:
        sys.stderr.write("prscope: error: the report names a different repository\n")
        return EXIT_INVALID_REPORT
    try:
        outcome = publisher.publish(
            _client(context),
            context.repository,
            args.pr,
            markdown.render(view, repository=_commit_links(context)),
            marker=markdown.MARKER,
            author=args.author,
            max_bytes=DEFAULT_COMMENT.comment_byte_budget,
            dry_run=args.dry_run,
        )
    except (GitHubError, publisher.BodyRefused) as error:
        sys.stderr.write(f"prscope: publish failed: {terminal(str(error))}\n")
        return EXIT_INTERNAL_ERROR
    sys.stdout.write(_outcome_line(outcome) + "\n")
    return EXIT_OK


def _outcome_line(outcome: publisher.Outcome) -> str:
    others = ""
    if outcome.others:
        others = f"; {outcome.others} other PRScope comment(s) left unchanged"
    if outcome.action == "skipped":
        return publisher.SKIPPED_NOTICE
    if outcome.action == "superseded":
        return "comment not written: the pull request's head moved; the newer run reports it"
    if outcome.action == "would-create":
        return "dry run: would create the comment"
    if outcome.action == "would-edit":
        return f"dry run: would edit comment {outcome.comment_id}{others}"
    return f"comment {outcome.action} (id {outcome.comment_id}){others}"


def _publish_run(args: argparse.Namespace) -> int:
    """The privileged job's one command (ADR-0012, ADR-0017): verify the triggering
    workflow_run through the API, then post the rendered report, a trusted notice, or
    nothing. Never runs or checks out pull-request code."""
    if not args.analyze_path.startswith(".github/workflows/"):
        # GitHub runs workflows only from there, and .github/ is always protected (ADR-0062).
        sys.stderr.write("prscope: error: --analyze-path must be under .github/workflows/\n")
        return EXIT_USAGE
    try:
        context = from_environment()
        event_file = Path(event_path())
    except ContextError as error:
        sys.stderr.write(f"prscope: error: {error}\n")
        return EXIT_USAGE
    try:
        with event_file.open("rb") as handle:
            raw = handle.read(DEFAULT_PUBLISH.max_event_bytes + 1)
    except OSError:
        sys.stderr.write("prscope: error: the event file cannot be read\n")
        return EXIT_USAGE
    run = parse_event(raw) if len(raw) <= DEFAULT_PUBLISH.max_event_bytes else None
    if run is None:
        sys.stdout.write("nothing: the workflow_run event could not be read\n")
        return EXIT_OK
    if args.run_id is not None and args.run_id != run.id:
        sys.stderr.write("prscope: error: --run-id is not the triggering run's id\n")
        return EXIT_USAGE
    settings = Settings(
        analyze_path=args.analyze_path,
        base_branches=tuple(args.base_branch or (run.default_branch,)),
        # ADR-0062: .github/ is always protected; the flag only adds prefixes.
        protected_paths=tuple(sorted({ALWAYS_PROTECTED, *(args.protected_path or ())})),
    )
    client = _client(context)
    try:
        decision = decide(
            client, context.repository, run, settings, lambda data: validate.check(data).report
        )
        sys.stdout.write(f"{decision.kind}: {decision.reason}\n")
        if decision.kind == "protected-notice":
            sys.stdout.write(f"protected paths: {terminal(' '.join(settings.protected_paths))}\n")
        if decision.kind == "nothing" or decision.number is None:
            return EXIT_OK
        number = decision.number
        unrendered = False
        if decision.kind == "report" and decision.report is not None:
            try:
                body = markdown.render(
                    from_json(decision.report),
                    explorer=_explorer_link(client, context, run.id, run.attempt, args.run_id),
                    repository=_commit_links(context),
                )
            except (ValueError, KeyError, IndexError, TypeError):
                # A renderer defect on a validated report: the trusted notice replaces an
                # older head's comment, and the job still fails (C13.3b). No detail is
                # printed: the exception may quote report text.
                sys.stdout.write("no-analysis-notice: the report could not be rendered\n")
                body = notices.no_analysis(run.head_sha, run.id, run.conclusion)
                unrendered = True
        elif decision.kind == "protected-notice":
            body = notices.protected_paths(run.head_sha)
        else:
            body = notices.no_analysis(run.head_sha, run.id, run.conclusion)
        outcome = publisher.publish(
            client,
            context.repository,
            decision.number,
            body,
            marker=markdown.MARKER,
            author=args.author,
            max_bytes=DEFAULT_COMMENT.comment_byte_budget,
            dry_run=args.dry_run,
            current=lambda: still_head(
                client,
                context.repository,
                number,
                run,
                settings,
                decision if decision.kind == "report" else None,
            ),
        )
    except (GitHubError, publisher.BodyRefused) as error:
        sys.stderr.write(f"prscope: publish failed: {terminal(str(error))}\n")
        return EXIT_INTERNAL_ERROR
    sys.stdout.write(_outcome_line(outcome) + "\n")
    return EXIT_INTERNAL_ERROR if unrendered else EXIT_OK


def _commit_links(context: Context) -> str | None:
    """ADR-0064: the footer links its commit ids only on github.com, to the job's own
    repository (never the report's)."""
    return context.repository if context.api_url == DEFAULT_API_URL else None


def _explorer_link(
    client: Client, context: Context, run_id: int, attempt: int, flag: int | None
) -> markdown.ExplorerLink | None:
    """ADR-0047: a link only when asked for (--run-id), on github.com, and when the run
    attempt uploaded its explorer artifact; built from the job's own repository and ids."""
    if flag is None or context.api_url != DEFAULT_API_URL:
        return None
    if not has_explorer(client, context.repository, run_id, attempt):
        return None
    return markdown.ExplorerLink(context.repository, run_id, attempt)


LEVELS = {"never": None, "medium": "medium", "high": "high"}
_ORDER = {"low": 0, "medium": 1, "high": 2}


def _gate(args: argparse.Namespace) -> int:
    """The owner's optional policy (ADR-0030): exit 4 when the level reaches --fail-on.
    PRScope itself never fails on the score; the shipped workflows do not run this."""
    raw = _read_report(args.source)
    if raw is None:
        return EXIT_USAGE
    checked = validate.check(raw)
    if checked.report is None:
        _problems(checked.problems, sys.stderr)
        return EXIT_INVALID_REPORT
    risk = from_json(checked.report).risk
    threshold = LEVELS[args.fail_on]
    if risk is None:
        sys.stdout.write("gate: no score (analysis incomplete); the threshold does not apply\n")
        return EXIT_OK
    shown = f"gate: impact {risk.score}/100 {risk.level.upper()}"
    if threshold is None:
        sys.stdout.write(f"{shown}; --fail-on never\n")
        return EXIT_OK
    if _ORDER[risk.level] >= _ORDER[threshold]:
        sys.stdout.write(f"{shown} reaches --fail-on {threshold} (the repository's policy)\n")
        return EXIT_THRESHOLD_REACHED
    sys.stdout.write(f"{shown} is below --fail-on {threshold}\n")
    return EXIT_OK


def _config_file(path: Path | None) -> bytes | None:
    """At most max_config_bytes + 1 bytes of a local configuration file, so a larger one is
    reported as `config-unreadable` without being read whole (ADR-0010)."""
    if path is None:
        return None
    with path.open("rb") as handle:
        return handle.read(DEFAULT_INGEST.max_config_bytes + 1)


def _changes(args: argparse.Namespace) -> int:
    found = detect_changes(AnalyzeRequest(repo=args.repo, base=args.base, head=args.head))
    merge_base = found.changes.merge_base.hex if found.changes is not None else None
    files = found.changes.files if found.changes is not None else ()
    source = found.changes is not None and found.changes.has_python_source_changes
    render = changes_output.render_json if args.json else changes_output.render_text
    sys.stdout.buffer.write(render(merge_base, files, found.diagnostics, source).encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def _imports(args: argparse.Namespace) -> int:
    path = RepoPath.parse(args.path, DEFAULT_INGEST.max_path_length)
    if path is None:
        sys.stderr.write("prscope: error: the path is not a repository path\n")
        return EXIT_USAGE
    try:
        found = inspect_file(args.repo, args.at, path)
    except NotAPythonFile:
        sys.stderr.write("prscope: error: the path is not a Python file at that commit\n")
        return EXIT_USAGE
    render = imports_output.render_json if args.json else imports_output.render_text
    sys.stdout.buffer.write(render(found.path, found.commit, found.result).encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def _graph(args: argparse.Namespace) -> int:
    if args.explain is not None:
        path = RepoPath.parse(args.explain, DEFAULT_INGEST.max_path_length)
        if path is None:
            sys.stderr.write("prscope: error: the path is not a repository path\n")
            return EXIT_USAGE
        try:
            found = explain_file(args.repo, args.at, path)
        except NotAPythonFile:
            sys.stderr.write("prscope: error: the path is not a Python file at that commit\n")
            return EXIT_USAGE
        text = graph_output.render_explain(
            found.path.value,
            found.commit,
            found.root,
            found.module,
            found.project,
            found.search_order,
            found.analysed,
            found.rows,
        )
    else:
        view = graph_at(args.repo, args.at)
        graph, roots = view.result.graph, view.layout.shared_roots
        if args.format == "mermaid":
            text = graph_output.render_mermaid(view.commit, graph)
        else:
            render = graph_output.render_json if args.format == "json" else graph_output.render_text
            text = render(view.commit, roots, graph, view.result.unresolved, view.diagnostics)
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def _why(args: argparse.Namespace) -> int:
    path = RepoPath.parse(args.path, DEFAULT_INGEST.max_path_length)
    if path is None:
        sys.stderr.write("prscope: error: the path is not a repository path\n")
        return EXIT_USAGE
    try:
        answer = why_at(args.repo, args.base, args.head, path)
    except NotAPythonFile:
        sys.stderr.write("prscope: error: the path is not a Python file in the head graph\n")
        return EXIT_USAGE
    sys.stdout.buffer.write(why_output.render_text(answer).encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    files_only = {
        "validate": _validate,
        "render": _render,
        "gate": _gate,
        "publish": _publish,
        "publish-run": _publish_run,
    }
    if args.command in files_only:  # they read one report.json: no repository, no git
        return files_only[args.command](args)
    if not args.repo.is_dir():
        parser.error("--repo: not a directory")
    # The only environment read for git: PATH and SYSTEMROOT, nothing else (ADR-0018).
    runner.set_host(runner.Host.from_environment(os.environ))
    try:
        command = {
            "analyze": _analyze,
            "changes": _changes,
            "imports": _imports,
            "graph": _graph,
            "why": _why,
            "explain-risk": _explain_risk,
        }
        return command[args.command](args)
    except (runner.CommitNotFound, runner.InvalidRevision):
        sys.stderr.write("prscope: error: a commit id given is not a commit in --repo\n")
        return EXIT_USAGE
    except runner.GitTooOld as error:
        sys.stderr.write(f"prscope: {error.reason}\n")
        return EXIT_INTERNAL_ERROR
    except runner.GitMissing:
        sys.stderr.write("prscope: error: git is not installed or not on PATH\n")
        return EXIT_INTERNAL_ERROR
    except Exception as error:  # every failure becomes one line and exit 1
        if args.debug:
            traceback.print_exc()
        sys.stderr.write(
            f"prscope: analysis failed ({type(error).__name__}); rerun with --debug for details\n"
        )
        return EXIT_INTERNAL_ERROR
