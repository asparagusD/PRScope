"""What the publisher needs from the environment, and nothing else (SPEC §7, HC5, T11).

Three variables: ``GITHUB_REPOSITORY`` (owner/name, checked against a pattern),
``GITHUB_API_URL`` (https only, no user, query or fragment; defaults to
https://api.github.com) and ``GITHUB_TOKEN``. The token is wrapped so that printing,
logging or formatting the context can never show it; only the HTTP client reads its value,
to build the Authorization header. Errors name the variable, never its value.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

DEFAULT_API_URL = "https://api.github.com"
REPOSITORY = re.compile(r"[A-Za-z0-9._-]{1,100}/[A-Za-z0-9._-]{1,100}")
MAX_TOKEN_LENGTH = 1_024


class ContextError(ValueError):
    """A missing or unusable variable; the message names it, never its value."""


class Token:
    """A secret that does not show itself: repr, str and format all give a placeholder."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        if not value or len(value) > MAX_TOKEN_LENGTH or not value.isascii():
            raise ContextError("GITHUB_TOKEN is empty, too long or not ASCII")
        if not value.isprintable() or any(char.isspace() for char in value):
            raise ContextError("GITHUB_TOKEN contains spaces or control characters")
        self._value = value

    def reveal(self) -> str:
        """For the Authorization header only (client.py)."""
        return self._value

    def __repr__(self) -> str:
        return "Token(<hidden>)"

    __str__ = __repr__

    def __format__(self, spec: str) -> str:
        return repr(self)


def api_url(value: str) -> str:
    """The API base URL, https only, without a trailing slash."""
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname:
        raise ContextError("GITHUB_API_URL must be an https URL")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ContextError("GITHUB_API_URL must not carry credentials, a query or a fragment")
    return value.rstrip("/")


@dataclass(frozen=True, slots=True)
class Context:
    repository: str
    api_url: str
    token: Token


def event_path(env: Mapping[str, str] | None = None) -> str:
    """GITHUB_EVENT_PATH: the triggering event's JSON file, written by the runner."""
    source = os.environ if env is None else env
    value = source.get("GITHUB_EVENT_PATH", "")
    if not value:
        raise ContextError("GITHUB_EVENT_PATH must be set")
    return value


def from_environment(env: Mapping[str, str] | None = None) -> Context:
    """Read the three variables (``os.environ`` unless a mapping is given, for tests)."""
    source = os.environ if env is None else env
    repository = source.get("GITHUB_REPOSITORY", "")
    if REPOSITORY.fullmatch(repository) is None:
        raise ContextError("GITHUB_REPOSITORY must be set to owner/name")
    token = source.get("GITHUB_TOKEN")
    if token is None:
        raise ContextError("GITHUB_TOKEN must be set")
    return Context(
        repository=repository,
        api_url=api_url(source.get("GITHUB_API_URL") or DEFAULT_API_URL),
        token=Token(token),
    )
