"""Guarded parsing of untrusted bytes (static-only 1–3 and 9, THREAT_MODEL T1 and T7, SPEC §10.6).

``parse_module`` turns any bytes into an ``ast.Module`` or one ``Diagnostic``; it never
raises for anything in the bytes. In order:

1. **Size cap first.** Only the length is read; an oversize file is refused unscanned.
2. **NUL bytes.** Checked before parsing, because 3.11 raises ``ValueError`` and 3.12+
   ``SyntaxError`` for the same bytes (whatsnew 3.12), and the diagnostic must not depend
   on the Python version.
3. **Encoding.** ``tokenize.detect_encoding`` applies PEP 263 and the byte-order mark,
   then a strict decode, so a bad declaration or undecodable bytes are named
   ``decode-error``. The codec is looked up by name in the standard library only (the
   actions run ``python -I``). This step classifies; it does not parse.
4. **``ast.parse`` on the bytes** themselves, so Python's own BOM and declaration rules
   apply. It builds a syntax tree and nothing else: no bytecode, nothing evaluated. The
   filename is a fixed placeholder, never the real path, and warnings are suppressed so
   no text from the file reaches stderr.

Exception messages are never kept: a ``SyntaxError`` message can quote the source. A
diagnostic holds the code, the line where known, and the exception's type name.
"""

from __future__ import annotations

import ast
import io
import tokenize
import warnings

from prscope.model.diagnostics import Code, Diagnostic
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INGEST, IngestPolicy

PLACEHOLDER_FILENAME = "<prscope-analysed-file>"


def _line(error: SyntaxError) -> int | None:
    line = error.lineno
    return line if isinstance(line, int) and not isinstance(line, bool) and line >= 1 else None


def _decode_failure(data: bytes) -> str | None:
    """The type name of the first decoding problem, or None if the bytes decode."""
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    except SyntaxError as error:
        # An unknown codec name, or undecodable bytes in the first two lines, surface as a
        # SyntaxError raised while handling LookupError or UnicodeDecodeError: name the cause.
        cause = error.__context__
        if isinstance(cause, (LookupError, UnicodeDecodeError)):
            return type(cause).__name__
        return type(error).__name__
    try:
        data.decode(encoding)
    except (UnicodeDecodeError, LookupError) as error:
        return type(error).__name__
    return None


def parse_module(
    data: bytes, path: RepoPath | None, policy: IngestPolicy = DEFAULT_INGEST
) -> ast.Module | Diagnostic:
    """Parse one file's bytes; every failure becomes a diagnostic on ``path``."""
    size = len(data)
    if size > policy.max_file_bytes:
        return Diagnostic.of(Code.TOO_LARGE, path=path, detail=str(size))
    try:
        if b"\x00" in data:
            return Diagnostic.of(Code.NULL_BYTES, path=path)
        problem = _decode_failure(data)
        if problem is not None:
            return Diagnostic.of(Code.DECODE_ERROR, path=path, detail=problem)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(data, filename=PLACEHOLDER_FILENAME)
    except SyntaxError as error:  # includes IndentationError and TabError
        return Diagnostic.of(
            Code.SYNTAX_ERROR, path=path, line=_line(error), detail=type(error).__name__
        )
    except (UnicodeDecodeError, LookupError) as error:  # before ValueError: a subclass of it
        return Diagnostic.of(Code.DECODE_ERROR, path=path, detail=type(error).__name__)
    except ValueError as error:  # NUL bytes on 3.11, should the check above ever miss one
        return Diagnostic.of(Code.NULL_BYTES, path=path, detail=type(error).__name__)
    except (RecursionError, MemoryError, OverflowError) as error:
        # The parser's own nesting and size limits (compile() docs); never a crash.
        return Diagnostic.of(Code.TOO_DEEP, path=path, detail=type(error).__name__)
    except Exception as error:  # a parser defect: this file only, never the run
        return Diagnostic.of(Code.INTERNAL_ERROR, path=path, detail=type(error).__name__)
