"""Escaping for untrusted strings, one function per output (A14, static-only 10, T5).

Paths reach these functions already checked by ``RepoPath`` (no control characters), but
the escapers do not rely on that: each one is safe for any string.

- ``terminal``: for lines a person reads in a terminal or log. Backslash and every
  character Python does not call printable (controls, format characters such as
  bidirectional overrides, separators other than space, unassigned and private-use code
  points) become visible escapes, so a
  name cannot move the cursor, recolour the terminal, reorder text or forge a line.
- ``markdown_code``: a ``<code>`` element for GitHub Markdown. Every ASCII punctuation
  character except ``/``, ``.`` and ``-`` becomes a numeric character reference, so a
  name cannot open HTML, close the element, start emphasis, a link, a table cell or an
  ``@`` mention; control and format characters become visible escapes as above.
  C8.2 brings the full Markdown escaper; this is the part paths need.
- ``mermaid_label``: the text of a quoted Mermaid label; everything but a small safe set
  becomes an entity code (C5.5, `prscope graph --format mermaid`).
"""

from __future__ import annotations

import string

_KEEP = frozenset("/.-")
_ENTITY = frozenset(string.punctuation) - _KEEP


def _visible(char: str) -> str | None:
    """A visible escape for a control or format character, otherwise None."""
    if char == "\\":
        return "\\\\"
    if not char.isprintable():  # controls, format, separators, unassigned, private use
        code = ord(char)
        if code < 0x100:
            return f"\\x{code:02x}"
        return f"\\u{code:04x}" if code < 0x10000 else f"\\U{code:08x}"
    return None


def terminal(text: str) -> str:
    return "".join(_visible(char) or char for char in text)


_MERMAID_KEEP = frozenset(string.ascii_letters + string.digits + " /._-")


def mermaid_label(text: str) -> str:
    """A Mermaid node or edge label body for use inside double quotes: every character
    other than ASCII letters, digits, space, ``/``, ``.``, ``_`` and ``-`` becomes a
    Mermaid entity code ``#<decimal>;``, so a name cannot close the label, start markup or
    a link, or change the diagram."""
    return "".join(char if char in _MERMAID_KEEP else f"#{ord(char)};" for char in text)


def markdown_code(text: str) -> str:
    parts = []
    for char in text:
        escaped = _visible(char)
        if escaped is not None:
            parts.append("".join(f"&#{ord(c)};" for c in escaped))
        elif char in _ENTITY:
            parts.append(f"&#{ord(char)};")
        else:
            parts.append(char)
    return "<code>" + "".join(parts) + "</code>"
