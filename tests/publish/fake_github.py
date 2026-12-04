"""A local fake of the GitHub REST API for the publisher tests (TEST_STRATEGY §1).

A standard-library ThreadingHTTPServer on 127.0.0.1 (a free port), plain HTTP. It keeps
issue comments in memory, pages them like GitHub (``per_page`` up to 100, a ``Link``
header with ``rel="next"``), records every request (method, path, headers, body) and can
be scripted to answer the next matching requests with a given status, headers and body.
Nothing here leaves the machine.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

BOT = {"login": "github-actions[bot]", "type": "Bot", "id": 41898282}


@dataclass
class Recorded:
    method: str
    path: str
    headers: dict[str, str]  # lower-case names
    body: bytes


@dataclass
class Scripted:
    method: str | None  # None matches any method
    status: int
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b"{}"


class FakeGitHub:
    def __init__(self) -> None:
        self.comments: dict[int, list[dict[str, Any]]] = {}
        self.next_id = 1000
        self.script: list[Scripted] = []
        self.requests: list[Recorded] = []
        self.writer = dict(BOT)  # who POST and PATCH appear as
        self.artifacts: dict[int, list[dict[str, Any]]] = {}  # run id -> artifacts
        self.blobs: dict[int, bytes] = {}  # artifact id -> zip bytes (this server as storage)
        self.storage_url: str | None = None  # where downloads redirect; another FakeGitHub
        self.pulls: dict[int, dict[str, Any]] = {}
        self.files: dict[int, list[str]] = {}
        self._lock = threading.Lock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return  # quiet: tests assert on recorded requests instead

            def _answer(self, status: int, payload: object, headers: dict[str, str]) -> None:
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                with fake._lock:
                    fake.requests.append(
                        Recorded(
                            self.command,
                            self.path,
                            {k.lower(): v for k, v in self.headers.items()},
                            body,
                        )
                    )
                    scripted = next(
                        (s for s in fake.script if s.method in (None, self.command)), None
                    )
                    if scripted is not None:
                        fake.script.remove(scripted)
                if scripted is not None:
                    self._answer(scripted.status, scripted.body, scripted.headers)
                    return
                status, payload, headers = fake.route(self.command, self.path, body)
                self._answer(status, payload, headers)

            do_GET = do_POST = do_PATCH = _handle

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> FakeGitHub:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    def add_comment(self, issue: int, body: str, user: dict[str, Any] | None = None) -> int:
        self.next_id += 1
        comment = {"id": self.next_id, "body": body, "user": dict(user or BOT)}
        self.comments.setdefault(issue, []).append(comment)
        return self.next_id

    def route(self, method: str, raw_path: str, body: bytes) -> tuple[int, object, dict[str, str]]:
        parts = urlsplit(raw_path)
        segments = parts.path.strip("/").split("/")
        # /repos/{owner}/{name}/issues/{n}/comments
        if len(segments) == 6 and segments[3] == "issues" and segments[5] == "comments":
            issue = int(segments[4])
            if method == "GET":
                query = parse_qs(parts.query)
                per_page = min(100, int(query.get("per_page", ["30"])[0]))
                page = int(query.get("page", ["1"])[0])
                every = sorted(self.comments.get(issue, []), key=lambda c: c["id"])
                chunk = every[(page - 1) * per_page : page * per_page]
                headers = {}
                if page * per_page < len(every):
                    nxt = f"{self.base_url}{parts.path}?per_page={per_page}&page={page + 1}"
                    headers["Link"] = f'<{nxt}>; rel="next"'
                return 200, chunk, headers
            if method == "POST":
                text = json.loads(body)["body"]
                created = self.add_comment(issue, text, self.writer)
                return 201, {"id": created, "body": text, "user": self.writer}, {}
        # /repos/{owner}/{name}/issues/comments/{id}
        if len(segments) == 6 and segments[3:5] == ["issues", "comments"] and method == "PATCH":
            wanted = int(segments[5])
            for comments in self.comments.values():
                for comment in comments:
                    if comment["id"] == wanted:
                        comment["body"] = json.loads(body)["body"]
                        return 200, comment, {}
        routed = self.route_actions_and_pulls(method, parts.path, parse_qs(parts.query))
        return routed if routed is not None else (404, {"message": "Not Found"}, {})

    def route_actions_and_pulls(
        self, method: str, path: str, query: dict[str, list[str]]
    ) -> tuple[int, object, dict[str, str]] | None:
        s = path.strip("/").split("/")
        if method != "GET":
            return None
        if len(s) == 2 and s[0] == "blob":  # the storage host: raw zip bytes, no auth needed
            blob = self.blobs.get(int(s[1]))
            return (200, blob, {}) if blob is not None else (404, b"", {})
        if len(s) == 7 and s[3:5] == ["actions", "runs"] and s[6] == "artifacts":
            every = self.artifacts.get(int(s[5]), [])
            name = query.get("name", [None])[0]
            chosen = [a for a in every if name is None or a["name"] == name]
            return 200, {"total_count": len(chosen), "artifacts": chosen}, {}
        if len(s) == 7 and s[3:5] == ["actions", "artifacts"] and s[6] == "zip":
            storage = self.storage_url or self.base_url
            return 302, b"", {"Location": f"{storage}/blob/{s[5]}"}
        if len(s) == 5 and s[3] == "pulls" and s[4].isdigit():
            pull = self.pulls.get(int(s[4]))
            return (200, pull, {}) if pull is not None else (404, {"message": "Not Found"}, {})
        if len(s) == 6 and s[3] == "pulls" and s[5] == "files":
            names = self.files.get(int(s[4]), [])
            page = int(query.get("page", ["1"])[0])
            chunk = [{"filename": n} for n in names[(page - 1) * 100 : page * 100]]
            headers = {}
            if page * 100 < len(names):
                nxt = f"{self.base_url}/{'/'.join(s)}?per_page=100&page={page + 1}"
                headers["Link"] = f'<{nxt}>; rel="next"'
            return 200, chunk, headers
        if len(s) == 4 and s[3] == "pulls":
            label = query.get("head", [""])[0]
            state = query.get("state", ["open"])[0]
            found = [
                p
                for p in self.pulls.values()
                if p["head"].get("label") == label and p["state"] == state
            ]
            return 200, found, {}
        return None

    def bodies(self, issue: int) -> list[str]:
        return [c["body"] for c in sorted(self.comments.get(issue, []), key=lambda c: c["id"])]
