"""The blob-keyed parse cache (DATA_MODEL §4, A6, ADR-0007)."""

from __future__ import annotations

import ast

import pytest

from prscope.analysis import parse_cache
from prscope.analysis.parse_cache import ParseCache
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.policy import IngestPolicy

A, B = Sha("a" * 40), Sha("b" * 40)


def test_each_blob_is_parsed_once() -> None:
    cache = ParseCache()
    first = cache.outcome(A, b"import os\n")
    assert cache.outcome(A, b"import os\n") is first
    cache.outcome(B, b"import sys\n")
    assert (cache.parses, cache.hits) == (2, 1)


def test_a_failed_parse_is_a_failed_outcome_without_a_path() -> None:
    outcome = ParseCache().outcome(A, b"def broken(:\n")
    assert not isinstance(outcome, Diagnostic)
    assert not outcome.analysed
    assert outcome.diagnostics == (Diagnostic.of(Code.SYNTAX_ERROR, line=1, detail="SyntaxError"),)


def test_a_parser_defect_is_a_failed_outcome_for_that_blob(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def explode(*args: object, **kwargs: object) -> None:
        raise SystemError("defect")

    monkeypatch.setattr(ast, "parse", explode)
    outcome = ParseCache().outcome(A, b"x = 1\n")
    assert not isinstance(outcome, Diagnostic)
    assert outcome.diagnostics == (Diagnostic.of(Code.INTERNAL_ERROR, detail="SystemError"),)


def test_an_oversize_blob_is_refused_not_cached() -> None:
    cache = ParseCache(IngestPolicy(max_file_bytes=4))
    refused = cache.outcome(A, b"x = 12345\n")
    assert refused == Diagnostic.of(Code.TOO_LARGE, detail="10")
    assert cache.parses == 0


def test_an_extractor_defect_is_a_failed_outcome_for_that_blob(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # static-only 2: one file's failure never costs the others, even a defect of ours.
    def broken(*args: object, **kwargs: object) -> None:
        raise ValueError("record invariant")

    monkeypatch.setattr(parse_cache, "extract_imports", broken)
    cache = ParseCache()
    outcome = cache.outcome(A, b"import os\n")
    assert not isinstance(outcome, Diagnostic)
    assert not outcome.analysed
    assert outcome.diagnostics == (Diagnostic.of(Code.INTERNAL_ERROR, detail="ValueError"),)
    assert cache.parses == 1
