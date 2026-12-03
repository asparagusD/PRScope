"""Command-line entry point. Argument parsing and exit codes only, never analysis logic.

Exit codes (SPEC §6, A17): 0 the analysis ran; 1 an internal error; 2 invalid usage or an
invalid commit id. Errors are one line on stderr; --debug adds the traceback.

Subcommands arrive one per feature chunk (A17): C2.4 adds ``analyze``, C3.5 ``changes``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import traceback
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from prscope import __version__
from prscope.git import runner
from prscope.pipeline import AnalyzeRequest, analyze, detect_changes
from prscope.reporting import changes as changes_output
from prscope.reporting import markdown

EXIT_OK, EXIT_INTERNAL_ERROR, EXIT_USAGE = 0, 1, 2
OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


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
    run.add_argument("--debug", action="store_true", help="print a traceback on failure")
    listing = commands.add_parser("changes", help="list the changed files (for debugging)")
    listing.add_argument("--repo", type=Path, default=Path("."), help="the repository")
    listing.add_argument("--base", type=_object_id, required=True, help="base commit id")
    listing.add_argument("--head", type=_object_id, required=True, help="head commit id")
    listing.add_argument("--json", action="store_true", help="print JSON instead of lines")
    listing.add_argument("--debug", action="store_true", help="print a traceback on failure")
    return parser


def _analyze(args: argparse.Namespace) -> int:
    report = analyze(AnalyzeRequest(repo=args.repo, base=args.base, head=args.head))
    payload = report.to_json().encode("utf-8")
    if args.json is not None:
        args.json.write_bytes(payload)
    if args.markdown is not None:
        args.markdown.write_bytes(markdown.render(report).encode("utf-8"))
    if args.json is None and args.markdown is None:
        sys.stdout.buffer.write(payload)
        sys.stdout.flush()
    return EXIT_OK


def _changes(args: argparse.Namespace) -> int:
    found = detect_changes(AnalyzeRequest(repo=args.repo, base=args.base, head=args.head))
    merge_base = found.changes.merge_base.hex if found.changes is not None else None
    files = found.changes.files if found.changes is not None else ()
    source = found.changes is not None and found.changes.has_python_source_changes
    render = changes_output.render_json if args.json else changes_output.render_text
    sys.stdout.buffer.write(render(merge_base, files, found.diagnostics, source).encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        parser.error("--repo: not a directory")
    # The only environment read for git: PATH and SYSTEMROOT, nothing else (ADR-0018).
    runner.set_host(runner.Host.from_environment(os.environ))
    try:
        return _changes(args) if args.command == "changes" else _analyze(args)
    except (runner.CommitNotFound, runner.InvalidRevision):
        sys.stderr.write("prscope: error: --base or --head is not a commit in --repo\n")
        return EXIT_USAGE
    except runner.GitTooOld as error:
        sys.stderr.write(f"prscope: {error.reason}\n")
        return EXIT_INTERNAL_ERROR
    except Exception as error:  # every failure becomes one line and exit 1
        if args.debug:
            traceback.print_exc()
        sys.stderr.write(
            f"prscope: analysis failed ({type(error).__name__}); rerun with --debug for details\n"
        )
        return EXIT_INTERNAL_ERROR
