"""Repository paths (DATA_MODEL.md §1, ADR-0002, THREAT_MODEL T5).

A ``RepoPath`` is a repo-relative POSIX path taken from git's NUL-separated output. Git
allows almost any byte sequence in a name; PRScope keeps a path only when it is safe to carry
into every output (JSON, Markdown, HTML, logs) and could name an importable module:

- it decodes as strict UTF-8 (``str`` input must encode as strict UTF-8, so lone
  surrogates are refused);
- it is non-empty and at most ``max_len`` code points;
- it has no leading ``/``, no ``\\``, no NUL or other C0 control character (so no newline);
- no segment is empty, ``.`` or ``..``.

Anything else gives ``None``, and the caller records ``path-rejected``. Spaces, quotes,
backticks, a leading ``-`` and any non-control Unicode are kept as they are. Paths sort by
code point. A path is a value: never a format string, a shell fragment or markup, and never
a filesystem path.
"""

from __future__ import annotations

from dataclasses import dataclass

SEPARATOR = "/"
_FORBIDDEN_SEGMENTS = frozenset({"", ".", ".."})


def _is_valid(value: str) -> bool:
    if not value or value.startswith(SEPARATOR) or "\\" in value:
        return False
    if any(ord(char) < 0x20 for char in value):
        return False
    try:
        value.encode("utf-8", "strict")
    except UnicodeEncodeError:
        return False
    return not any(segment in _FORBIDDEN_SEGMENTS for segment in value.split(SEPARATOR))


@dataclass(frozen=True, slots=True, order=True)
class RepoPath:
    value: str

    def __post_init__(self) -> None:
        if not _is_valid(self.value):
            raise ValueError("not a valid repository path")

    @classmethod
    def parse(cls, raw: bytes | str, max_len: int) -> RepoPath | None:
        """The constructor for untrusted input: ``None`` when ``raw`` breaks any rule."""
        if isinstance(raw, bytes):
            try:
                text = raw.decode("utf-8", "strict")
            except UnicodeDecodeError:
                return None
        else:
            text = raw
        if len(text) > max_len or not _is_valid(text):
            return None
        return cls(text)
