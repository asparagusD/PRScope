"""Sha: full lowercase hexadecimal object ids only (DATA_MODEL §1, SPEC §10.5)."""

from __future__ import annotations

import pytest

from prscope.model.ids import Sha

SHA1 = "3d1bdc573632b1b3a2a20ea6f31126a0c9554aa7"
SHA256 = "a" * 64


@pytest.mark.parametrize("text", [SHA1, SHA256, "0" * 40])
def test_accepts_full_length_lowercase_hex(text: str) -> None:
    sha = Sha.parse(text)
    assert sha is not None and sha.hex == text
    assert Sha(text) == sha


@pytest.mark.parametrize(
    "text",
    [
        "",
        SHA1[:7],
        SHA1[:39],
        SHA1 + "0",
        "a" * 63,
        "a" * 65,
        SHA1.upper(),
        "g" * 40,
        "-" + SHA1[1:],
        "--output=" + SHA1[:31],
        SHA1 + "\n",
        " " + SHA1[1:],
        "HEAD",
        "main",
        SHA1 + "^{commit}",
        "@{-1}" + "0" * 35,
    ],
)
def test_rejects_anything_that_is_not_full_length_hex(text: str) -> None:
    assert Sha.parse(text) is None
    with pytest.raises(ValueError):
        Sha(text)


def test_short_form_is_for_display() -> None:
    assert Sha(SHA1).short == "3d1bdc5"


def test_orders_by_hex() -> None:
    assert sorted([Sha("b" * 40), Sha("a" * 40)]) == [Sha("a" * 40), Sha("b" * 40)]
