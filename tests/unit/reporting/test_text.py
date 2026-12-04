"""The terminal escaper for untrusted strings (A14, T5); Markdown is test_escape.py."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.reporting.text import terminal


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


@given(st.text(max_size=200))
def test_terminal_output_has_no_control_characters(text: str) -> None:
    assert all(char.isprintable() for char in terminal(text))
