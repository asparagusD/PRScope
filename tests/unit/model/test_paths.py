"""RepoPath: the only way an untrusted git path enters PRScope (DATA_MODEL §1, ADR-0002, T5)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_INGEST

MAX = DEFAULT_INGEST.max_path_length


@pytest.mark.parametrize(
    "raw",
    [
        "a.py",
        "src/app/api/users.py",
        "dir with spaces/my file.py",
        "pkg/é/模块/🙂.py",
        "-leading-dash.py",
        "--output=x.py",
        "src/-x/y.py",
        "quotes/\"double\" and 'single'.py",
        "we`ird|<b>@user.py",
        "<!-- PRSCOPE_REPORT -->.py",
        "a</script>b.py",
        "trailing.dot./x.py",
        "...py",
        "C:/not-absolute-in-git.py",
    ],
)
def test_accepts_names_git_allows_that_are_safe_to_carry(raw: str) -> None:
    from_text = RepoPath.parse(raw, MAX)
    from_bytes = RepoPath.parse(raw.encode("utf-8"), MAX)
    assert from_text is not None and from_text.value == raw
    assert from_bytes == from_text


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"/etc/passwd",
        b"a/../b",
        b"../a.py",
        b"a/..",
        b"./a.py",
        b"a/./b.py",
        b"a//b.py",
        b"a/",
        b"a\x00b.py",
        b"a\nb.py",  # THREAT_MODEL T5: a newline is rejected, never escaped downstream
        b"x\n## Fake.py",
        b"a\rb.py",
        b"a\tb.py",
        b"a\x1fb.py",
        b"a\\b.py",
        b"\xff.py",  # invalid UTF-8 (ADR-0002: strict decoding)
        b"caf\xe9.py",  # latin-1
        b"\xed\xa0\x80.py",  # an encoded surrogate is not UTF-8
    ],
)
def test_rejects_unsafe_or_undecodable_paths(raw: bytes) -> None:
    assert RepoPath.parse(raw, MAX) is None


def test_rejects_lone_surrogates_in_text() -> None:
    assert RepoPath.parse("\udcff.py", MAX) is None


def test_length_counts_code_points() -> None:
    assert RepoPath.parse("é" * 8, 8) is not None
    assert RepoPath.parse("é" * 9, 8) is None


def test_direct_construction_enforces_the_same_rules() -> None:
    for bad in ("", "/etc/passwd", "a/../b", "a\x00b", "a\nb", "a\\b", "\udcff"):
        with pytest.raises(ValueError):
            RepoPath(bad)


def test_sorts_by_code_point() -> None:
    names = ["b.py", "B.py", "a/b.py", "a.py", "é.py", "z.py", "a-b.py", "_.py", "🙂.py"]
    paths = [RepoPath(name) for name in names]
    assert [p.value for p in sorted(paths)] == sorted(names)
    assert sorted(names) == [
        "B.py",
        "_.py",
        "a-b.py",
        "a.py",
        "a/b.py",
        "b.py",
        "z.py",
        "é.py",
        "🙂.py",
    ]


@given(st.binary(max_size=256))
def test_parse_never_raises_on_bytes(raw: bytes) -> None:
    path = RepoPath.parse(raw, MAX)
    if path is not None:
        assert path.value.encode("utf-8") == raw
        assert RepoPath.parse(path.value, MAX) == path


@given(st.text(max_size=256))
def test_accepted_text_is_utf8_without_controls(raw: str) -> None:
    path = RepoPath.parse(raw, MAX)
    if path is not None:
        path.value.encode("utf-8", "strict")
        assert all(ord(char) >= 0x20 for char in path.value)
        assert not path.value.startswith("/")
        assert ".." not in path.value.split("/")
