"""Escaping for untrusted strings, one function per output (A14, static-only 10, T5).

Paths reach these functions already checked by ``RepoPath`` (no control characters), but
the escapers do not rely on that: each one is safe for any string.

- ``terminal``: for lines a person reads in a terminal or log. Backslash and every
  character Python does not call printable (controls, format characters such as
  bidirectional overrides, separators other than space, unassigned and private-use code
  points) become visible escapes, so a
  name cannot move the cursor, recolour the terminal, reorder text or forge a line.
The Markdown escapers live in ``escape.py``, the only place untrusted text becomes
Markdown (C8.2).
"""

from __future__ import annotations


def visible(char: str) -> str | None:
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
    return "".join(visible(char) or char for char in text)
