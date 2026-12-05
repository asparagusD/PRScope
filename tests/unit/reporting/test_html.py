"""Embedding report.json in the one-file explorer (ADR-0046, THREAT_MODEL T12)."""

from __future__ import annotations

import json
import re

import pytest

from prscope.reporting import html

HOSTILE = [
    "a</script>b.py",
    "A</SCRIPT >b.py",
    "<!-- PRSCOPE_REPORT -->.py",
    "<script>alert(1)</script>.py",
    "quotes/\"double\" 'single'.py",
    "sep\u2028line\u2029para.py",
    "amp&lt;&#x3c;.py",
    "back\\slash.py",
]


def _payload(values: list[str]) -> bytes:
    return (json.dumps({"paths": values}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _block(page: bytes) -> str:
    text = page.decode("utf-8")
    found: list[str] = re.findall(
        r'<script type="application/json" id="prscope-report">(.*?)</script>', text, re.S
    )
    assert len(found) == 1
    return found[0]


def test_hostile_strings_cannot_end_the_block_and_round_trip_exactly() -> None:
    payload = _payload(HOSTILE)
    block = _block(html.render(payload))
    for character in "<>&\u2028\u2029":
        assert character not in block
    assert json.loads(block) == json.loads(payload)
    assert json.loads(block)["paths"] == HOSTILE


def test_nothing_outside_the_block_changes() -> None:
    template = html.template().decode("utf-8")
    page = html.render(_payload(HOSTILE)).decode("utf-8")
    before, after = template.split(html.EMPTY_BLOCK)
    assert page.startswith(before + html.DATA_OPEN)
    assert page.endswith(html.DATA_CLOSE + after)


def test_the_same_report_gives_the_same_bytes() -> None:
    payload = _payload(HOSTILE)
    assert html.render(payload) == html.render(payload)


def test_escape_json_is_json_preserving_and_ascii_safe_for_markup() -> None:
    text = html.escape_json(b'{"a": "</script><!--&\xe2\x80\xa8"}')
    assert text == '{"a": "\\u003c/script\\u003e\\u003c!--\\u0026\\u2028"}'
    assert json.loads(text) == {"a": "</script><!--&\u2028"}


@pytest.mark.parametrize(
    "page",
    [
        b"<html></html>",
        html.EMPTY_BLOCK.encode() * 2,
        (html.DATA_OPEN + "{}" + html.DATA_CLOSE).encode(),
    ],
)
def test_a_template_without_exactly_one_empty_block_is_refused(page: bytes) -> None:
    with pytest.raises(html.TemplateError):
        html.render(b"{}", page)
