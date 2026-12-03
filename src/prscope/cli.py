"""Command-line entry point. Argument parsing and exit codes only, never analysis logic.

Exit codes (SPEC §6, A17): 0 the analysis ran; 1 an internal error; 2 invalid usage or an
invalid commit id. Errors are one line on stderr; --debug adds the traceback.

Subcommands arrive one per feature chunk (A17); C2.4 adds ``analyze``.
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
from prscope.pipeline import AnalyzeRequest, analyze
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        parser.error("--repo: not a directory")
    # The only environment read for git: PATH and SYSTEMROOT, nothing else (ADR-0018).
    runner.set_host(runner.Host.from_environment(os.environ))
    try:
        return _analyze(args)
    except Exception as error:  # every failure becomes one line and exit 1
        if args.debug:
            traceback.print_exc()
        sys.stderr.write(
            f"prscope: analysis failed ({type(error).__name__}); rerun with --debug for details\n"
        )
        return EXIT_INTERNAL_ERROR
