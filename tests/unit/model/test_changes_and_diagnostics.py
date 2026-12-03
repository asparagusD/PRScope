"""ChangedFile invariants, diagnostic codes and severities, and the ingest policy."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from prscope.model.changes import ChangedFile, ChangeKind, Role, is_python_change
from prscope.model.diagnostics import SEVERITY, Code, Diagnostic, Severity
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INGEST, IngestPolicy

DATA_MODEL = Path(__file__).parents[3] / "docs" / "architecture" / "DATA_MODEL.md"


def _changed(path: str, kind: ChangeKind, old: str | None = None) -> ChangedFile:
    new, old_path = RepoPath(path), RepoPath(old) if old else None
    return ChangedFile(
        path=new,
        old_path=old_path,
        kind=kind,
        is_python=is_python_change(new, old_path),
        role=Role.SOURCE,
        lines_added=1,
        lines_removed=0,
    )


def test_python_filter_follows_spec_f1() -> None:
    assert _changed("x.py", ChangeKind.MODIFIED).is_python
    assert not _changed("README.md", ChangeKind.MODIFIED).is_python
    assert _changed("x.py", ChangeKind.RENAMED, old="x.txt").is_python
    assert _changed("x.txt", ChangeKind.RENAMED, old="x.py").is_python
    assert not _changed("x.pyc", ChangeKind.ADDED).is_python


def test_old_path_is_set_exactly_for_renames() -> None:
    with pytest.raises(ValueError):
        _changed("a.py", ChangeKind.MODIFIED, old="b.py")
    with pytest.raises(ValueError):
        _changed("a.py", ChangeKind.RENAMED)


def test_counts_are_both_known_or_both_unknown() -> None:
    base = _changed("a.py", ChangeKind.MODIFIED)
    unknown = ChangedFile(base.path, None, base.kind, True, base.role, None, None)
    assert unknown.lines_added is None
    for added, removed in ((None, 0), (0, None), (-1, 0), (True, 0)):
        with pytest.raises(ValueError):
            ChangedFile(base.path, None, base.kind, True, base.role, added, removed)


def test_is_python_cannot_disagree_with_the_path() -> None:
    with pytest.raises(ValueError):
        ChangedFile(RepoPath("a.md"), None, ChangeKind.ADDED, True, Role.OTHER, 0, 0)


def test_change_values_are_the_json_strings() -> None:
    assert [k.value for k in ChangeKind] == [
        "added",
        "modified",
        "deleted",
        "renamed",
        "type-changed",
    ]
    assert [r.value for r in Role] == ["source", "test", "other"]


def test_every_code_has_one_severity() -> None:
    assert set(SEVERITY) == set(Code)


def test_codes_and_severities_match_the_data_model_table() -> None:
    """Every backticked code in DATA_MODEL §3's table is in the enum, and nothing else is."""
    text = DATA_MODEL.read_text(encoding="utf-8")
    section = text.split("## 3. Diagnostics", 1)[1].split("## 4.", 1)[0]
    table = "\n".join(
        line for line in section.splitlines() if line.startswith("| ") and "`" in line
    )
    table = re.sub(r"\(detail [^)]*\)", "", table)  # detail vocabularies are not codes
    documented = set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", table))
    assert documented == {code.value for code in Code}
    assert SEVERITY[Code.SHALLOW_HISTORY] is Severity.ERROR
    assert SEVERITY[Code.PARTIAL_CLONE] is Severity.ERROR
    assert SEVERITY[Code.INTERNAL_ERROR] is Severity.ERROR
    assert SEVERITY[Code.PATH_REJECTED] is Severity.WARNING
    assert SEVERITY[Code.SYMLINK_SKIPPED] is Severity.INFO


def test_constructor_takes_the_fixed_severity() -> None:
    diagnostic = Diagnostic.of(Code.TOO_LARGE, path=RepoPath("big.py"), detail="1000001")
    assert diagnostic.severity is Severity.WARNING
    with pytest.raises(ValueError):
        Diagnostic(Code.TOO_LARGE, Severity.INFO, None, None, "")
    with pytest.raises(ValueError):
        Diagnostic.of(Code.SYNTAX_ERROR, path=RepoPath("a.py"), line=0)


def test_diagnostics_sort_by_path_line_code_detail() -> None:
    items = [
        Diagnostic.of(Code.SYNTAX_ERROR, path=RepoPath("b.py"), line=2),
        Diagnostic.of(Code.MULTIPLE_MERGE_BASES, detail="2"),
        Diagnostic.of(Code.SYNTAX_ERROR, path=RepoPath("a.py"), line=9),
        Diagnostic.of(Code.NULL_BYTES, path=RepoPath("a.py"), line=9),
        Diagnostic.of(Code.TOO_LARGE, path=RepoPath("a.py")),
    ]
    ordered = sorted(items, key=Diagnostic.sort_key)
    assert [(d.path.value if d.path else "", d.line, d.code.value) for d in ordered] == [
        ("", None, "multiple-merge-bases"),
        ("a.py", None, "too-large"),
        ("a.py", 9, "null-bytes"),
        ("a.py", 9, "syntax-error"),
        ("b.py", 2, "syntax-error"),
    ]


def test_ingest_defaults_match_the_policy_table() -> None:
    assert DEFAULT_INGEST == IngestPolicy(
        max_file_bytes=1_000_000,
        max_files=20_000,
        max_total_parse_bytes=200_000_000,
        max_path_length=1_024,
        git_timeout_seconds=60,
        git_batch_seconds=600,
        git_error_excerpt_chars=200,
        max_revision_length=256,
        rename_similarity=50,
        rename_limit=1_000,
    )
    with pytest.raises(FrozenInstanceError):
        DEFAULT_INGEST.max_files = 1  # type: ignore[misc]


@pytest.mark.parametrize("bad", [0, -1, True, 1.5])
def test_ingest_values_are_positive_integers(bad: object) -> None:
    with pytest.raises(ValueError):
        IngestPolicy(max_files=bad)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        IngestPolicy(rename_similarity=101)
