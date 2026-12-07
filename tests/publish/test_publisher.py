"""The publisher and its client against a local fake GitHub API (SPEC §7, A22, T10, T11)."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator

import pytest

from prscope.github.client import API_VERSION, Client, GitHubError
from prscope.github.context import ContextError, Token, from_environment
from prscope.github.publisher import BodyRefused, Outcome, publish
from publish.fake_github import BOT, FakeGitHub, Scripted

SENTINEL = "prscope-test-token-7f3a9c41"  # never a real token; searched for in every output
MARKER = "<!-- PRSCOPE_REPORT -->"
BODY = MARKER + "\n**Potential change impact: 43/100 · MEDIUM**\n"
REPO = "octo/demo"
PR = 7


@pytest.fixture
def fake() -> Iterator[FakeGitHub]:
    with FakeGitHub() as server:
        yield server


@pytest.fixture
def waits() -> list[float]:
    return []


def _client(fake: FakeGitHub, waits: list[float], now: float = 1_000.0) -> Client:
    return Client(
        fake.base_url,
        Token(SENTINEL),
        allow_loopback_http=True,
        sleep=waits.append,
        now=lambda: now,
        timeout_seconds=5,
    )


def _publish(client: Client, body: str = BODY, dry_run: bool = False) -> Outcome:
    return publish(client, REPO, PR, body, marker=MARKER, max_bytes=60_000, dry_run=dry_run)


# --- the brief's cases ---------------------------------------------------------------------


def test_creates_a_comment_when_none_exists(fake: FakeGitHub, waits: list[float]) -> None:
    outcome = _publish(_client(fake, waits))
    assert outcome.action == "created" and outcome.others == 0
    assert fake.bodies(PR) == [BODY]
    methods = [(r.method, r.path.split("?")[0]) for r in fake.requests]
    assert methods == [
        ("GET", f"/repos/{REPO}/issues/{PR}/comments"),
        ("POST", f"/repos/{REPO}/issues/{PR}/comments"),
    ]


def test_edits_our_comment_when_one_exists(fake: FakeGitHub, waits: list[float]) -> None:
    ours = fake.add_comment(PR, MARKER + "\nold report\n")
    outcome = _publish(_client(fake, waits))
    assert (outcome.action, outcome.comment_id) == ("edited", ours)
    assert fake.bodies(PR) == [BODY]
    assert fake.requests[-1].method == "PATCH"
    assert fake.requests[-1].path == f"/repos/{REPO}/issues/comments/{ours}"


@pytest.mark.parametrize(
    "stranger",
    [
        {"login": "mallory", "type": "User", "id": 1},  # a user pasting the marker
        {"login": "github-actions[bot]", "type": "User", "id": 2},  # same login text, a user
        {"login": "other-bot[bot]", "type": "Bot", "id": 3},  # another bot
    ],
)
def test_a_strangers_marked_comment_is_ignored(
    fake: FakeGitHub, waits: list[float], stranger: dict[str, object]
) -> None:
    theirs = fake.add_comment(PR, MARKER + "\nforged LOW\n", stranger)
    outcome = _publish(_client(fake, waits))
    assert outcome.action == "created"
    assert fake.bodies(PR) == [MARKER + "\nforged LOW\n", BODY]
    assert all(r.path != f"/repos/{REPO}/issues/comments/{theirs}" for r in fake.requests)


def test_a_comment_that_only_contains_the_marker_is_not_ours(
    fake: FakeGitHub, waits: list[float]
) -> None:
    fake.add_comment(PR, "quoting: " + MARKER)
    assert _publish(_client(fake, waits)).action == "created"


def test_two_of_ours_edit_the_oldest_and_leave_the_other(
    fake: FakeGitHub, waits: list[float]
) -> None:
    oldest = fake.add_comment(PR, MARKER + "\nfirst\n")
    fake.add_comment(PR, MARKER + "\nsecond\n")
    outcome = _publish(_client(fake, waits))
    assert (outcome.action, outcome.comment_id, outcome.others) == ("edited", oldest, 1)
    assert fake.bodies(PR) == [BODY, MARKER + "\nsecond\n"]


def test_pagination_reaches_our_comment_on_page_three(fake: FakeGitHub, waits: list[float]) -> None:
    for i in range(250):
        fake.add_comment(PR, f"comment {i}", {"login": f"user{i}", "type": "User", "id": i})
    ours = fake.add_comment(PR, MARKER + "\nold\n")
    outcome = _publish(_client(fake, waits))
    assert (outcome.action, outcome.comment_id) == ("edited", ours)
    gets = [r.path for r in fake.requests if r.method == "GET"]
    assert len(gets) == 3 and gets[0].endswith("per_page=100") and gets[2].endswith("page=3")


def test_a_502_is_retried_with_backoff(fake: FakeGitHub, waits: list[float]) -> None:
    fake.script.append(Scripted("GET", 502, body=b'{"message": "Bad Gateway"}'))
    assert _publish(_client(fake, waits)).action == "created"
    assert waits == [1.0]


def test_a_post_is_not_repeated_after_a_502_but_a_landed_comment_is_found(
    fake: FakeGitHub, waits: list[float]
) -> None:
    fake.script.append(Scripted("POST", 502))
    with pytest.raises(GitHubError) as raised:
        _publish(_client(fake, waits))
    assert raised.value.status == 502
    assert [r.method for r in fake.requests] == ["GET", "POST", "GET"]  # one look, no retry


def test_persistent_5xx_gives_up_after_two_retries(fake: FakeGitHub, waits: list[float]) -> None:
    fake.script += [Scripted("GET", 503)] * 3
    with pytest.raises(GitHubError) as raised:
        _publish(_client(fake, waits))
    assert raised.value.status == 503 and waits == [1.0, 2.0]


def test_a_primary_rate_limit_waits_until_reset_within_the_cap(
    fake: FakeGitHub, waits: list[float]
) -> None:
    limited = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1030"}
    fake.script.append(Scripted("GET", 403, limited, b'{"message": "API rate limit exceeded"}'))
    assert _publish(_client(fake, waits, now=1_000.0)).action == "created"
    assert waits == [30.0]


def test_a_retry_after_hint_on_a_read_is_honoured_up_to_the_cap(
    fake: FakeGitHub, waits: list[float]
) -> None:
    fake.script.append(Scripted("GET", 429, {"retry-after": "3600"}))
    assert _publish(_client(fake, waits)).action == "created"
    assert waits == [60.0]  # max_wait_seconds, not an hour
    assert [r.method for r in fake.requests] == ["GET", "GET", "POST"]


def test_a_write_is_never_made_late(fake: FakeGitHub, waits: list[float]) -> None:
    """A rate limit on the write that asks for more than the write-wait cap (ADR-0060): the
    run gives up rather than write after a newer run may have written (C13.2)."""
    fake.script.append(Scripted("POST", 429, {"retry-after": "3600"}))
    with pytest.raises(GitHubError) as raised:
        _publish(_client(fake, waits))
    assert "nothing is written late" in raised.value.reason
    assert waits == [] and [r.method for r in fake.requests] == ["GET", "POST"]


def test_a_short_rate_limit_on_the_write_is_retried(fake: FakeGitHub, waits: list[float]) -> None:
    fake.script.append(Scripted("POST", 429, {"retry-after": "3"}))
    assert _publish(_client(fake, waits)).action == "created"
    assert waits == [3.0] and [r.method for r in fake.requests] == ["GET", "POST", "POST"]


def test_the_head_is_checked_again_before_a_retried_write(
    fake: FakeGitHub, waits: list[float]
) -> None:
    """The second opinion's case: the edit fails with a 502, the head moves during the wait,
    and no second PATCH is sent (C13.2, ADR-0060)."""
    ours = fake.add_comment(PR, MARKER + "\nold report\n")
    fake.script.append(Scripted("PATCH", 502))
    answers = iter([True, False])
    outcome = publish(
        _client(fake, waits),
        REPO,
        PR,
        BODY,
        marker=MARKER,
        max_bytes=60_000,
        current=lambda: next(answers),
    )
    assert (outcome.action, outcome.comment_id) == ("superseded", ours)
    assert waits == [1.0]
    assert [r.method for r in fake.requests] == ["GET", "PATCH"]  # one PATCH, never a second
    assert fake.bodies(PR) == [MARKER + "\nold report\n"]


def test_a_403_on_the_write_is_a_notice(fake: FakeGitHub, waits: list[float]) -> None:
    fake.script.append(
        Scripted("POST", 403, body=b'{"message": "Resource not accessible by integration"}')
    )
    outcome = _publish(_client(fake, waits))
    assert (outcome.action, outcome.status) == ("skipped", 403)
    assert waits == [] and fake.bodies(PR) == []


def test_dry_run_reads_but_never_writes(fake: FakeGitHub, waits: list[float]) -> None:
    ours = fake.add_comment(PR, MARKER + "\nold\n")
    outcome = _publish(_client(fake, waits), dry_run=True)
    assert (outcome.action, outcome.comment_id) == ("would-edit", ours)
    assert {r.method for r in fake.requests} == {"GET"}


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("no marker first\n" + MARKER, "marker"),
        (MARKER + "x" * 60_000, "over"),
    ],
)
def test_a_bad_body_is_refused_before_any_request(
    fake: FakeGitHub, waits: list[float], body: str, reason: str
) -> None:
    with pytest.raises(BodyRefused, match=reason):
        _publish(_client(fake, waits), body=body)
    assert fake.requests == []


# --- the token ------------------------------------------------------------------------------


def test_the_token_is_only_in_the_authorization_header(
    fake: FakeGitHub, waits: list[float]
) -> None:
    _publish(_client(fake, waits))
    for request in fake.requests:
        assert request.headers["authorization"] == f"Bearer {SENTINEL}"
        assert request.headers["x-github-api-version"] == API_VERSION
        assert SENTINEL not in request.path and SENTINEL.encode() not in request.body


def test_a_redirect_is_refused_and_the_other_host_sees_nothing(waits: list[float]) -> None:
    with FakeGitHub() as api, FakeGitHub() as elsewhere:
        api.script.append(Scripted("GET", 302, {"Location": elsewhere.base_url + "/steal"}))
        with pytest.raises(GitHubError) as raised:
            _publish(_client(api, waits))
        assert raised.value.status == 302 and elsewhere.requests == []


def test_a_next_link_to_another_host_is_refused(waits: list[float]) -> None:
    with FakeGitHub() as api, FakeGitHub() as elsewhere:
        link = f'<{elsewhere.base_url}/repos/{REPO}/issues/{PR}/comments?page=2>; rel="next"'
        api.script.append(Scripted("GET", 200, {"Link": link}, b"[]"))
        with pytest.raises(GitHubError, match="another host"):
            _publish(_client(api, waits))
        assert elsewhere.requests == []


def test_the_token_never_appears_in_logs_errors_or_reprs(
    fake: FakeGitHub,
    waits: list[float],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    client = _client(fake, waits)
    fake.script += [Scripted("GET", 500)] * 3
    with pytest.raises(GitHubError) as raised:
        _publish(client)
    texts = [
        str(raised.value),
        repr(raised.value),
        repr(client),
        str(client.token),
        f"{client.token}",
        repr(from_environment({"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": SENTINEL})),
        caplog.text,
        *capsys.readouterr(),
    ]
    assert not any(SENTINEL in text for text in texts)


def test_plain_http_needs_the_loopback_test_switch() -> None:
    with pytest.raises(ValueError, match="https"):
        Client("http://127.0.0.1:9", Token(SENTINEL))
    with pytest.raises(ValueError, match="https"):
        Client("http://example.com", Token(SENTINEL), allow_loopback_http=True)


@pytest.mark.parametrize(
    ("env", "named"),
    [
        ({"GITHUB_TOKEN": SENTINEL}, "GITHUB_REPOSITORY"),
        ({"GITHUB_REPOSITORY": "a/b/c", "GITHUB_TOKEN": SENTINEL}, "GITHUB_REPOSITORY"),
        ({"GITHUB_REPOSITORY": REPO}, "GITHUB_TOKEN"),
        ({"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": SENTINEL + "\n"}, "GITHUB_TOKEN"),
        (
            {"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": SENTINEL, "GITHUB_API_URL": "http://x"},
            "GITHUB_API_URL",
        ),
        (
            {
                "GITHUB_REPOSITORY": REPO,
                "GITHUB_TOKEN": SENTINEL,
                "GITHUB_API_URL": "https://user:pw@api.github.com",
            },
            "GITHUB_API_URL",
        ),
    ],
)
def test_the_context_refuses_bad_variables_without_echoing_them(
    env: dict[str, str], named: str
) -> None:
    with pytest.raises(ContextError) as raised:
        from_environment(env)
    assert named in str(raised.value) and SENTINEL not in str(raised.value)


def test_the_context_defaults_the_api_url() -> None:
    context = from_environment({"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": SENTINEL})
    assert context.api_url == "https://api.github.com" and context.repository == REPO


def test_writes_carry_only_the_body(fake: FakeGitHub, waits: list[float]) -> None:
    _publish(_client(fake, waits))
    post = next(r for r in fake.requests if r.method == "POST")
    assert json.loads(post.body) == {"body": BODY}
    assert BOT["login"] == "github-actions[bot]"


def test_the_test_suite_cannot_reach_the_network() -> None:
    """tests/conftest.py's guard: only loopback connections (TEST_STRATEGY §1)."""
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(ConnectionRefusedError, match="127.0.0.1"):
            probe.connect(("192.0.2.1", 443))  # TEST-NET-1: refused before any packet
    finally:
        probe.close()


def test_a_superseded_body_is_not_written(fake: FakeGitHub, waits: list[float]) -> None:
    """``current`` is asked after the comments are listed and before any write (C13.2)."""
    ours = fake.add_comment(PR, MARKER + "\nthe newer report\n")
    asked: list[int] = []

    def current() -> bool:
        asked.append(len(fake.requests))
        return False

    outcome = publish(
        _client(fake, waits), REPO, PR, BODY, marker=MARKER, max_bytes=60_000, current=current
    )
    assert (outcome.action, outcome.comment_id) == ("superseded", ours)
    assert asked == [1]  # after the one listing request
    assert fake.bodies(PR) == [MARKER + "\nthe newer report\n"]
    assert [r.method for r in fake.requests] == ["GET"]


def test_a_body_at_the_byte_budget_is_posted_and_one_byte_more_is_not(
    fake: FakeGitHub, waits: list[float]
) -> None:
    """C13.2 drill "a comment body at the size limit": the budget counts UTF-8 bytes, so a
    body of multi-byte characters is measured in bytes, not characters (ADR-0011)."""
    head = MARKER + "\n"
    filler = "·" * ((60_000 - len(head.encode())) // 2)  # two bytes each
    body = head + filler + "x" * (60_000 - len((head + filler).encode()))
    assert len(body.encode("utf-8")) == 60_000 and len(body) < 60_000
    assert _publish(_client(fake, waits), body=body).action == "created"
    assert fake.bodies(PR) == [body]
    with pytest.raises(BodyRefused, match="over"):
        _publish(_client(fake, waits), body=body + "x")
