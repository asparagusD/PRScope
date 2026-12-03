"""Commit and object ids (DATA_MODEL.md §1, SPEC §10.5).

A ``Sha`` holds a full lowercase hexadecimal object id: 40 characters for SHA-1 repositories,
64 for SHA-256. Abbreviations, uppercase, ref names and anything with a leading dash are
rejected, so a ``Sha`` can never be read by git as an option or a pattern. The git layer
builds one only after ``rev-parse --verify <id>^{commit}`` (static-only 7).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_FULL_HEX = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
SHORT_LENGTH = 7  # displays only; never used to look anything up


@dataclass(frozen=True, slots=True, order=True)
class Sha:
    hex: str

    def __post_init__(self) -> None:
        if _FULL_HEX.fullmatch(self.hex) is None:
            raise ValueError("not a full lowercase hexadecimal object id")

    @classmethod
    def parse(cls, text: str) -> Sha | None:
        """Return a ``Sha`` for a full lowercase hex id, otherwise ``None``."""
        if _FULL_HEX.fullmatch(text) is not None:
            return cls(text)
        return None

    @property
    def short(self) -> str:
        return self.hex[:SHORT_LENGTH]
