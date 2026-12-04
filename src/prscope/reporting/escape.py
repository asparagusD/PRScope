"""The only place untrusted text becomes Markdown (SPEC §5 F6, A14, THREAT_MODEL T5).

GitHub renders comment Markdown and a limited set of HTML. Untrusted text is a path, a
module name or (never today, A25) a pull-request title. Each function here is safe for any
string, not only for checked paths:

- ``code(text)``: an inline ``<code>`` element, the form SPEC §5 F6 and A14 fix. Markdown
  is still parsed inside inline HTML, so every ASCII punctuation character except ``/`` and
  ``-`` becomes a numeric character reference: the text cannot close the element, open
  HTML or a comment (``<!--``), start emphasis (``_``, ``*``), a link or a ``www.``
  autolink (``.``), a code span (backticks), a table cell (``|``, also in a table) or an
  ``@`` mention. Control,
  format (bidirectional overrides included), separator and unassigned characters become
  visible escapes such as ``\\u202e``. A path longer than the display cap keeps its start
  and end around ``…``.
- ``plain(text)``: running text that must not become markup at all: every ASCII
  punctuation character becomes a reference (so no ``www.`` autolink, no ``:emoji:``, no
  mention, link, tag or marker), and invisible characters become visible escapes.
- ``mermaid_label(text)``: the body of a double-quoted Mermaid label.

Backtick-fenced code spans were not used: their content is literal, so a file named
``<!-- PRSCOPE_REPORT -->.py`` would put the marker's text into the comment's source.
"""

from __future__ import annotations

import string

from prscope.reporting.text import visible

ELLIPSIS = "…"
_CODE_KEEP = frozenset("/-")
_CODE_ENTITY = frozenset(string.punctuation) - _CODE_KEEP
_PLAIN_ENTITY = frozenset(string.punctuation)
_MERMAID_KEEP = frozenset(string.ascii_letters + string.digits + " /._-")


def middle(text: str, cap: int) -> str:
    """``text`` when it has at most ``cap`` code points, else its start and end around
    ``…`` in exactly ``cap`` code points."""
    if len(text) <= cap:
        return text
    head = (cap - 1) // 2
    tail = cap - 1 - head
    return text[:head] + ELLIPSIS + (text[-tail:] if tail else "")


def _references(text: str, entities: frozenset[str]) -> str:
    parts = []
    for char in text:
        escaped = visible(char)
        if escaped is not None:
            parts.append("".join(f"&#{ord(c)};" for c in escaped))
        elif char in entities:
            parts.append(f"&#{ord(char)};")
        else:
            parts.append(char)
    return "".join(parts)


def code(text: str, cap: int | None = None) -> str:
    """Untrusted text as ``<code>…</code>``, middle-truncated to ``cap`` code points."""
    shown = text if cap is None else middle(text, cap)
    return "<code>" + _references(shown, _CODE_ENTITY) + "</code>"


def plain(text: str) -> str:
    """Untrusted text as running text that cannot form any markup."""
    return _references(text, _PLAIN_ENTITY)


def mermaid_label(text: str) -> str:
    """A Mermaid label body for use inside double quotes: every character other than ASCII
    letters, digits, space, ``/``, ``.``, ``_`` and ``-`` becomes ``#<decimal>;``, so a
    name cannot close the label, start markup or a link, or change the diagram."""
    return "".join(char if char in _MERMAID_KEEP else f"#{ord(char)};" for char in text)
