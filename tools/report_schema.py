#!/usr/bin/env python3
"""Write src/prscope/reporting/report.schema.json from the field table (ADR-0011).

Usage: uv run python tools/report_schema.py [--check]
The file is generated; tests/unit/reporting/test_report_schema.py fails when it drifts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from prscope.model.report_schema import emit_json_schema

TARGET = Path(__file__).resolve().parent.parent / "src/prscope/reporting/report.schema.json"


def rendered() -> bytes:
    text = json.dumps(emit_json_schema(), indent=2, ensure_ascii=False, sort_keys=True)
    return (text + "\n").encode("utf-8")


def main(argv: list[str]) -> int:
    if argv == ["--check"]:
        same = TARGET.read_bytes() == rendered()
        print("report schema OK" if same else "report schema STALE: run tools/report_schema.py")
        return 0 if same else 1
    TARGET.write_bytes(rendered())
    print(f"wrote {TARGET.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
