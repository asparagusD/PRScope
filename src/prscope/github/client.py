"""A minimal GitHub REST client on urllib (SPEC §7, ADR-0012, THREAT_MODEL T11).

- **HTTPS only.** The base URL comes from ``context.api_url`` (https). Plain http is
  possible only through ``allow_loopback_http`` for a server on this machine, which the
  tests' fake API uses; the CLI never sets it.
- **The token only in the Authorization header,** added with ``add_unredirected_header``.
  Never in a URL, a body, a log line or an error message.
- **No redirect is followed.** A 3xx is an error. Pagination follows ``Link: rel="next"``
  only to the same scheme, host and port as the base URL.
- **Bounded.** A timeout per request; responses over ``max_response_bytes`` are refused;
  at most ``max_retries`` retries, on 5xx and connection errors for GET and PATCH (backoff
  1 s, 2 s, ...; a POST may have taken effect, so it is not repeated), and
  on rate-limit responses, waiting what the server asks (``retry-after``, or until
  ``x-ratelimit-reset`` when ``x-ratelimit-remaining`` is 0, else a minute), never more
  than ``max_wait_seconds``. Checked (docs.github.com, rate limits): "If you exceed your
  primary rate limit, you will receive a 403 or 429 response, and the
  x-ratelimit-remaining header will be 0."
- **Errors carry the status and a short reason,** never request headers.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from prscope import __version__
from prscope.github.context import Token

API_VERSION = "2022-11-28"  # supported until March 10, 2028 (docs.github.com, API versions)
_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
_NEXT = re.compile(r'<([^<>]+)>\s*;\s*rel="next"')
_REASON_CHARS = 120
_IDEMPOTENT = frozenset({"GET", "PATCH"})


class GitHubError(Exception):
    """A failed request: the HTTP status (None when there was no response) and a reason."""

    def __init__(self, status: int | None, reason: str, wait: float | None = None) -> None:
        super().__init__(f"GitHub API {status if status is not None else 'error'}: {reason}")
        self.status = status
        self.reason = reason
        # Seconds GitHub asked to wait (a rate limit), when the caller retries for itself.
        self.wait = wait


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises HTTPError with the 3xx status


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    headers: dict[str, str]  # lower-case names; only the ones the client reads
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8")) if self.body else None


def _reason(status: int, body: bytes, fallback: str) -> str:
    """GitHub's short "message", as printable ASCII and capped; else the HTTP phrase."""
    try:
        message = json.loads(body.decode("utf-8")).get("message", "")
    except (ValueError, AttributeError):
        message = ""
    text = message if isinstance(message, str) and message else fallback
    clean = "".join(char if char.isascii() and char.isprintable() else "?" for char in text)
    return clean[:_REASON_CHARS] or f"HTTP {status}"


_KEPT_HEADERS = (
    "link",
    "location",
    "retry-after",
    "x-ratelimit-remaining",
    "x-ratelimit-reset",
)


@dataclass
class Client:
    base_url: str
    token: Token
    timeout_seconds: float = 30.0
    max_retries: int = 2
    max_wait_seconds: float = 60.0
    max_response_bytes: int = 10_000_000
    max_pages: int = 100  # 10,000 comments at 100 per page
    allow_loopback_http: bool = False
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], float] = time.time
    _opener: urllib.request.OpenerDirector = field(init=False, repr=False)

    def __post_init__(self) -> None:
        parts = urlsplit(self.base_url)
        loopback = parts.scheme == "http" and parts.hostname in _LOOPBACK
        if parts.scheme != "https" and not (self.allow_loopback_http and loopback):
            raise ValueError("the API base URL must be https")
        self.base_url = self.base_url.rstrip("/")
        self._origin = (parts.scheme, parts.hostname, parts.port)
        self._opener = urllib.request.build_opener(_NoRedirect)

    def __repr__(self) -> str:
        return f"Client(base_url={self.base_url!r}, token=<hidden>)"

    # --- one request -------------------------------------------------------------------

    def _url(self, path_or_url: str) -> str:
        if path_or_url.startswith("/"):
            return self.base_url + path_or_url
        parts = urlsplit(path_or_url)
        if (parts.scheme, parts.hostname, parts.port) != self._origin:
            raise GitHubError(None, "a next-page link points to another host")
        return path_or_url

    def _send(self, method: str, url: str, payload: bytes | None) -> Response:
        request = urllib.request.Request(url, data=payload, method=method)
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", API_VERSION)
        request.add_header("User-Agent", f"prscope/{__version__}")
        if payload is not None:
            request.add_header("Content-Type", "application/json")
        request.add_unredirected_header("Authorization", f"Bearer {self.token.reveal()}")
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as reply:
                body = reply.read(self.max_response_bytes + 1)
                status, headers = reply.status, reply.headers
        except urllib.error.HTTPError as error:
            # The error holds the open response; close it (CPython 3.14+ warns otherwise).
            with error:
                body = error.read(self.max_response_bytes + 1)
                status, headers = error.code, error.headers
        if len(body) > self.max_response_bytes:
            raise GitHubError(status, "the response is larger than the client accepts")
        kept = {name: headers.get(name, "") for name in _KEPT_HEADERS if headers.get(name)}
        return Response(status, kept, body)

    def _rate_limit_wait(self, response: Response) -> float | None:
        """Seconds to wait before retrying a rate-limited response, or None if it is not."""
        if response.status not in (403, 429):
            return None
        headers = response.headers
        if headers.get("retry-after", "").isdigit():
            wait = float(headers["retry-after"])
        elif headers.get("x-ratelimit-remaining") == "0":
            reset = headers.get("x-ratelimit-reset", "")
            wait = max(0.0, float(reset) - self.now()) if reset.isdigit() else 60.0
        elif b"rate limit" in response.body.lower():
            wait = 60.0  # secondary limit without a hint: "wait for at least one minute"
        else:
            return None
        return min(wait, self.max_wait_seconds)

    def request(
        self, method: str, path_or_url: str, body: object | None = None, *, retry: bool = True
    ) -> Response:
        """One API call with bounded retries; a 2xx response, or GitHubError. With
        ``retry=False`` it is one attempt, and a rate limit's wait is on the error instead:
        the publisher retries its write itself, checking the head before each try (C13.2)."""
        url = self._url(path_or_url)
        payload = None if body is None else json.dumps(body).encode("utf-8")
        retries = self.max_retries if retry else 0
        attempt = 0
        while True:
            try:
                response = self._send(method, url, payload)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                if attempt >= retries or method not in _IDEMPOTENT:
                    raise GitHubError(None, f"no response ({type(error).__name__})") from None
                attempt += 1
                self.sleep(float(2 ** (attempt - 1)))
                continue
            if 200 <= response.status < 300:
                return response
            wait = self._rate_limit_wait(response)
            # A POST is retried only when GitHub says it was not processed (rate limit): a
            # 5xx after a POST may still have created the comment.
            retryable = wait is not None or (response.status >= 500 and method in _IDEMPOTENT)
            if not retryable or attempt >= retries:
                if 300 <= response.status < 400:
                    raise GitHubError(response.status, "redirects are not followed")
                fallback = "rate limited" if wait is not None else "request failed"
                raise GitHubError(
                    response.status, _reason(response.status, response.body, fallback), wait
                )
            attempt += 1
            self.sleep(wait if wait is not None else float(2 ** (attempt - 1)))

    def redirect_target(self, path: str) -> str:
        """The Location of an API call that answers 302, such as an artifact download
        (checked: "This URL expires after 1 minute. Look for Location: in the response
        header."). The target must be https (or loopback http under the test switch)."""
        response = self._send("GET", self._url(path), None)
        location = response.headers.get("location", "")
        if response.status not in (301, 302, 303, 307, 308) or not location:
            raise GitHubError(response.status, "expected a redirect to the download")
        parts = urlsplit(location)
        loopback = parts.scheme == "http" and parts.hostname in _LOOPBACK
        if parts.scheme != "https" and not (self.allow_loopback_http and loopback):
            raise GitHubError(response.status, "the download is not https")
        return location

    def fetch_without_token(self, url: str, max_bytes: int) -> bytes:
        """GET ``url`` with no Authorization header and no redirect, reading at most
        ``max_bytes`` (THREAT_MODEL T11: the token never goes to the storage host)."""
        request = urllib.request.Request(url, method="GET")
        request.add_header("User-Agent", f"prscope/{__version__}")
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as reply:
                body: bytes = reply.read(max_bytes + 1)
        except urllib.error.HTTPError as error:
            error.close()
            raise GitHubError(error.code, "the download failed") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise GitHubError(None, f"no response ({type(error).__name__})") from None
        if len(body) > max_bytes:
            raise GitHubError(None, f"the download is over {max_bytes} bytes")
        return body

    def paginate(self, path: str) -> list[Any]:
        """Every item of a list endpoint, following ``rel="next"`` on the same origin."""
        items: list[Any] = []
        url: str | None = path
        pages = 0
        while url is not None:
            pages += 1
            if pages > self.max_pages:
                raise GitHubError(None, f"more than {self.max_pages} pages")
            response = self.request("GET", url)
            page = response.json()
            if not isinstance(page, list):
                raise GitHubError(response.status, "a list endpoint did not return a list")
            items.extend(page)
            found = _NEXT.search(response.headers.get("link", ""))
            url = found.group(1) if found else None
        return items
