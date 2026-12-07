"""tools/limitations.py: the explorer and IMPORT_RESOLUTION.md copy one source (C13.4)."""

from __future__ import annotations

from pathlib import Path

import pytest

import limitations as tool
from prscope.model.report_schema import PERMANENT_LIMITATIONS
from prscope.reporting.limitations import LIMITATION_TEXT, UNSUPPORTED_IMPORTS, plain


def test_the_explorer_copy_is_up_to_date() -> None:
    assert tool.TS.read_text(encoding="utf-8") == tool.typescript(), (
        "run: uv run python tools/limitations.py"
    )


@pytest.mark.parametrize("path", sorted(tool.DOCS), ids=lambda p: p.name)
def test_each_document_list_is_up_to_date(path: Path) -> None:
    current = path.read_text(encoding="utf-8")
    wanted = tool.document(current, tool.DOCS[path])
    assert current == wanted, "run: uv run python tools/limitations.py"
    for form in UNSUPPORTED_IMPORTS:
        assert f"- {form}" in current


def test_every_permanent_limitation_has_words_and_every_report_names_each_form() -> None:
    assert sorted(LIMITATION_TEXT) == sorted(PERMANENT_LIMITATIONS)
    sentence = LIMITATION_TEXT["unsupported-imports"]
    assert all(form in sentence for form in UNSUPPORTED_IMPORTS)
    assert all("`" not in plain(form) for form in UNSUPPORTED_IMPORTS)
