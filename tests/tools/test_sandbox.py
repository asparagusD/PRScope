"""tools/sandbox.py's pure parts: the pinned workflows and the log and HTML readers."""

from __future__ import annotations

import pytest

import sandbox

SHA = "0123456789abcdef0123456789abcdef01234567"


def test_workflows_pin_both_actions_to_the_given_commit() -> None:
    files = sandbox.workflows(SHA)
    assert sorted(files) == [sandbox.ANALYZE, sandbox.PUBLISH]
    for text in files.values():
        assert f"actions/analyze@{SHA}" in text or f"actions/publish@{SHA}" in text
        assert "pull_request_target" not in text
    assert "permissions:\n      contents: read\n" in files[sandbox.ANALYZE]
    assert "checkout" not in files[sandbox.PUBLISH].split("jobs:", 1)[1]


@pytest.mark.parametrize("sha", ["HEAD", "0123abc", SHA.upper()])
def test_workflows_refuse_anything_but_a_full_sha(sha: str) -> None:
    with pytest.raises(ValueError, match="40-character"):
        sandbox.workflows(sha)


LOG = """analyze\tSet up job\t2026-12-04T10:00:00.1Z Current runner version: '2.330.0'
analyze\tSet up job\t2026-12-04T10:00:00.2Z ##[group]GITHUB_TOKEN Permissions
analyze\tSet up job\t2026-12-04T10:00:00.3Z Contents: read
analyze\tSet up job\t2026-12-04T10:00:00.4Z Metadata: read
analyze\tSet up job\t2026-12-04T10:00:00.5Z ##[endgroup]
analyze\tSet up job\t2026-12-04T10:00:00.6Z Secret source: Actions
"""


def test_permissions_reads_the_token_block_only() -> None:
    assert sandbox.permissions(LOG) == {"Contents": "read", "Metadata": "read"}
    assert sandbox.permissions("no block here") == {}


def test_outcome_reads_the_decision_and_the_comment_id() -> None:
    log = (
        "publish\tVerify\t2026-12-04T10:00:01.0Z report: the run and the pull request match\n"
        "publish\tVerify\t2026-12-04T10:00:02.0Z comment edited (id 42)\n"
    )
    assert sandbox.outcome(log) == ("report: the run and the pull request match", 42)
    assert sandbox.outcome("") == ("", None)


def test_checks_out_and_mentions() -> None:
    assert sandbox.checks_out("x\tRun actions/checkout@abc\n")
    assert not sandbox.checks_out(LOG)
    assert sandbox.mentions('<a class="user-mention notranslate" href="/x">@x</a>') == 1
    assert sandbox.mentions("<code>&#64;asparagusD</code>") == 0
