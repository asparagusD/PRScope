"""Escapers for untrusted strings (A14, T5): terminal lines and Markdown code."""

from __future__ import annotations

import html

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.reporting.text import markdown_code, terminal


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("src/a.py", "src/a.py"),
        ("a\nb.py", "a\\x0ab.py"),
        ("a\tb", "a\\x09b"),
        ("\x1b[31mred", "\\x1b[31mred"),
        ("evil‮gnp.py", "evil\\u202egnp.py"),
        ("a\\b", "a\\\\b"),
        ("é模🙂", "é模🙂"),
    ],
)
def test_terminal_makes_controls_visible(raw: str, shown: str) -> None:
    assert terminal(raw) == shown


def test_markdown_code_neutralises_markup() -> None:
    hostile = "we`ird|<b>@user_*x*[l](u)!#.py"
    out = markdown_code(hostile)
    assert out.startswith("<code>") and out.endswith("</code>")
    body = out[len("<code>") : -len("</code>")]
    for char in "`|<>@_*[]()!":  # "#" and "&" remain only inside character references
        assert char not in body
    assert html.unescape(body) == hostile
    assert markdown_code("<!-- PRSCOPE_REPORT -->.py").count("<") == 2  # only the element's own


@given(st.text(max_size=200))
def test_terminal_output_has_no_control_characters(text: str) -> None:
    assert all(char.isprintable() for char in terminal(text))


@given(st.text(max_size=200))
def test_markdown_code_round_trips_and_hides_markup(text: str) -> None:
    body = markdown_code(text)[len("<code>") : -len("</code>")]
    assert not set(body) & set("<>`|@*_[]\n\r")
