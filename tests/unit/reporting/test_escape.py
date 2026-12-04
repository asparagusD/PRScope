"""Markdown escaping of untrusted text (SPEC §5 F6, A14, T5): reporting/escape.py."""

from __future__ import annotations

import html
import re
import string

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.reporting.escape import ELLIPSIS, code, mermaid_label, middle, plain

MARKUP = set("<>`|@*_[]()!.:#&\n\r")


def _body(rendered: str) -> str:
    assert rendered.startswith("<code>") and rendered.endswith("</code>")
    return rendered[len("<code>") : -len("</code>")]


def test_code_neutralises_markup_and_round_trips() -> None:
    hostile = "we`ird|<b>@user_*x*[l](u)!www.evil.com:x:.py"
    body = _body(code(hostile))
    for char in "`|<>@_*[]()!.:":  # "#" and "&" appear only inside character references
        assert char not in body
    assert html.unescape(body) == hostile
    assert code("<!-- PRSCOPE_REPORT -->.py").count("<") == 2  # only the element's own


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("evil‮gnp.py", "evil\\u202egnp.py"),  # right-to-left override
        ("a⁦b", "a\\u2066b"),  # isolate
        ("zero​width", "zero\\u200bwidth"),
        ("tab\there", "tab\\x09here"),
    ],
)
def test_invisible_characters_become_visible_escapes(raw: str, shown: str) -> None:
    assert html.unescape(_body(code(raw))) == shown


def test_long_paths_are_middle_truncated_to_the_cap() -> None:
    long = "src/" + "a" * 300 + "/end.py"
    shown = middle(long, 40)
    assert len(shown) == 40 and ELLIPSIS in shown
    assert shown.startswith("src/aaa") and shown.endswith("end.py")
    assert middle("short.py", 40) == "short.py"
    assert html.unescape(_body(code(long, 40))) == shown


@given(st.text(max_size=200), st.integers(min_value=1, max_value=50))
def test_middle_never_exceeds_the_cap(text: str, cap: int) -> None:
    shown = middle(text, cap)
    assert len(shown) <= cap if len(text) > cap else shown == text


@given(st.text(max_size=200))
def test_code_never_lets_markup_characters_through(text: str) -> None:
    body = _body(code(text))
    assert not set(body) & set("<>`|@*_[]\n\r!:")
    assert all(char.isprintable() for char in body)


@given(st.text(max_size=200))
def test_plain_text_cannot_form_markup(text: str) -> None:
    out = plain(text)
    # Only character references carry punctuation: strip them and nothing is left.
    stripped = re.sub(r"&#[0-9]+;", "", out)
    assert not set(stripped) & set(string.punctuation)
    assert all(char.isprintable() or char == " " for char in out)


def test_plain_text_blocks_mentions_links_tags_and_the_marker() -> None:
    title = (
        "@octocat see [x](javascript:alert(1)) <img src=x> www.evil.com :+1: "
        "<!-- PRSCOPE_REPORT -->"
    )
    out = plain(title)
    for token in ("@octocat", "[x]", "<img", "www.", ":+1:", "<!--", "](", "javascript:"):
        assert token not in out
    assert html.unescape(out) == title


@given(st.text(max_size=100))
def test_mermaid_labels_keep_only_safe_characters(text: str) -> None:
    out = mermaid_label(text)
    assert not set(out) & set('"<>[](){}|`@\n\\')
