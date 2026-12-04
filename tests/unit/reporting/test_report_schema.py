"""The generated JSON Schema stays equal to the field table (ADR-0011 drift check)."""

from __future__ import annotations

import json
from pathlib import Path

from prscope.model.report_schema import SCHEMA_VERSION, emit_json_schema

SCHEMA_FILE = Path(__file__).resolve().parents[3] / "src/prscope/reporting/report.schema.json"


def test_the_schema_file_is_what_the_table_emits() -> None:
    """The format tools/report_schema.py writes: sorted keys, two-space indent, UTF-8."""
    text = json.dumps(emit_json_schema(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    assert SCHEMA_FILE.read_bytes() == text.encode("utf-8"), "run: tools/report_schema.py"


def test_the_schema_is_closed_and_capped_everywhere() -> None:
    schema = emit_json_schema()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    work: list[object] = [schema]
    while work:
        node = work.pop()
        if isinstance(node, list):
            work.extend(node)
            continue
        if not isinstance(node, dict):
            continue
        kind = node.get("type")
        if kind == "object":
            assert node.get("additionalProperties") is False or "maxProperties" in node, node
        if kind == "array":
            assert "maxItems" in node, node
        if kind == "string":
            assert "maxLength" in node, node
        work.extend(node.values())
    properties = schema["properties"]
    assert isinstance(properties, dict)
    assert properties["schema_version"]["enum"] == [SCHEMA_VERSION]


def test_the_schema_file_is_valid_json_with_the_version() -> None:
    data = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    assert data["$id"].endswith(SCHEMA_VERSION)
