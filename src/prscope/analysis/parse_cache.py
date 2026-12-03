"""Parse outcomes cached by blob id (DATA_MODEL §4, A6, ADR-0007).

A parse depends on the blob's bytes alone: no path, no roots, no configuration. So the
merge-base and head snapshots share one cache, and a file unchanged between them is parsed
once. The cache is a plain value the caller creates and passes on, never a global, so two
analyses never share state. It holds only immutable outcomes.
"""

from __future__ import annotations

from prscope.analysis.imports import extract_imports
from prscope.analysis.parser import parse_module
from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.ids import Sha
from prscope.model.imports import FileFlags, ParseOutcome
from prscope.model.policy import DEFAULT_INGEST, DEFAULT_PARSE, IngestPolicy, ParsePolicy


class ParseCache:
    def __init__(
        self, ingest: IngestPolicy = DEFAULT_INGEST, parse: ParsePolicy = DEFAULT_PARSE
    ) -> None:
        self._ingest, self._parse = ingest, parse
        self._outcomes: dict[Sha, ParseOutcome] = {}
        self.parses = 0  # blobs parsed
        self.hits = 0  # outcomes served from the cache

    def outcome(self, blob: Sha, data: bytes) -> ParseOutcome | Diagnostic:
        """The blob's outcome, parsed at most once. An oversize blob is refused with
        ``too-large`` and not cached; the snapshot normally refuses it first."""
        cached = self._outcomes.get(blob)
        if cached is not None:
            self.hits += 1
            return cached
        tree = parse_module(data, None, self._ingest)
        if isinstance(tree, Diagnostic) and tree.code is Code.TOO_LARGE:
            return tree
        self.parses += 1
        if isinstance(tree, Diagnostic):
            result = ParseOutcome((), FileFlags(), (tree,), analysed=False)
        else:
            try:
                result = extract_imports(tree, self._parse)
            except Exception as error:  # a defect of ours: this blob only, never the run
                failure = Diagnostic.of(Code.INTERNAL_ERROR, detail=type(error).__name__)
                result = ParseOutcome((), FileFlags(), (failure,), analysed=False)
        self._outcomes[blob] = result
        return result
