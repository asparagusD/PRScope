"""Command-line entry point. Argument parsing and exit codes only, never analysis logic.

The subcommands arrive one per feature chunk (A17); C2.1 provides only ``--version``.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from prscope import __version__


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prscope")
    parser.add_argument("--version", action="version", version=f"prscope {__version__}")
    parser.parse_args(argv)
    parser.print_help()
    return 0
