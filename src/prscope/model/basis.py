"""Basis and reasons: why an edge or test mapping is believed (DATA_MODEL §5, ADR-0006).

``Basis`` is ordered so that the weakest of several is ``min()``: a path is as strong as its
weakest edge, and nothing ever raises a basis (honest-impact 3). JSON uses ``label``.
"""

from __future__ import annotations

from enum import IntEnum, StrEnum


class Basis(IntEnum):
    NOT_ANALYSED = 0
    HEURISTIC = 1
    CONDITIONAL = 2
    CONFIRMED = 3

    @property
    def label(self) -> str:
        """The JSON and report spelling, for example ``not-analysed``."""
        return self.name.lower().replace("_", "-")


class Reason(StrEnum):
    """Why an edge is ``conditional`` (IMPORT_RESOLUTION §8); empty exactly when confirmed."""

    TYPE_CHECKING = "type-checking"
    GUARDED = "guarded"
    LAZY = "lazy"  # written `lazy import` at top level (PEP 810): loaded on first use, if at all
    LOCAL = "local"
    AMBIGUOUS = "ambiguous"
    DYNAMIC_LITERAL = "dynamic-literal"
    ATTRIBUTE_OR_SUBMODULE = "attribute-or-submodule"
