"""The one-file HTML explorer with a report embedded (ADR-0013, ADR-0046, THREAT_MODEL T12).

The template is the packaged ``assets/explorer.html``, built and committed from web/ with a
CSP that hashes its own inline script and style. The validated report.json goes between the
tags of its one empty data block, ``<script type="application/json" id="prscope-report">``,
and nothing else in the template changes, so the hashes still match.

Inside a script element only ``</script`` (any case) or ``<!--`` could end the block or change
how it is parsed. Every ``<``, ``>`` and ``&`` becomes a ``\\u`` escape, so neither can appear,
and U+2028 and U+2029 too, so no JavaScript reader can break a line inside a string. These
characters can only occur inside JSON strings, where a ``\\u`` escape means the same character:
``JSON.parse`` of the block gives back exactly the report.
"""

from __future__ import annotations

from importlib.resources import files

DATA_OPEN = '<script type="application/json" id="prscope-report">'
DATA_CLOSE = "</script>"
EMPTY_BLOCK = DATA_OPEN + DATA_CLOSE
TEMPLATE_NAME = "explorer.html"
_ESCAPES = str.maketrans(
    {
        "<": "\\u003c",
        ">": "\\u003e",
        "&": "\\u0026",
        " ": "\\u2028",
        " ": "\\u2029",
    }
)


class TemplateError(RuntimeError):
    """The packaged template is missing or does not hold exactly one empty data block."""


def template() -> bytes:
    """The packaged explorer, as committed (package data, never the web/ build directory)."""
    try:
        return files("prscope.reporting").joinpath("assets", TEMPLATE_NAME).read_bytes()
    except OSError as error:
        raise TemplateError("the packaged explorer template cannot be read") from error


def escape_json(payload: bytes) -> str:
    """report.json text with every character that could end or alter a script block escaped."""
    return payload.decode("utf-8").translate(_ESCAPES)


def render(payload: bytes, page: bytes | None = None) -> bytes:
    """The explorer page for one validated report.json; the same bytes in give the same page."""
    text = (template() if page is None else page).decode("utf-8")
    if text.count(EMPTY_BLOCK) != 1 or text.count(DATA_OPEN) != 1:
        raise TemplateError("the explorer template does not hold exactly one empty data block")
    before, after = text.split(EMPTY_BLOCK)
    return (before + DATA_OPEN + escape_json(payload) + DATA_CLOSE + after).encode("utf-8")
