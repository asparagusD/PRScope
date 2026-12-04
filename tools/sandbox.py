#!/usr/bin/env python3
"""Exercise PRScope's actions end to end in the private prscope-sandbox repository (C8.6).

Creates ``<owner>/prscope-sandbox`` if it is missing: a small Python project (SPEC §2 plus
a package whose ``__init__`` re-exports, and tests) with the fork-safe example workflows
pinned to one PRScope commit. Then it opens one pull request per case, waits for both
workflows, and writes the evidence (comment count, author, body and rendered HTML, run
conclusions, token permissions from the logs, timings) to ``<out>/evidence.json``.

Standard library only; every GitHub call goes through ``gh`` with argument lists (never a
shell). The token never passes through this script: ``gh`` holds it. The sandbox stays
private; only the evidence summarised in docs/ is published.

Usage: python tools/sandbox.py [--sha SHA] [--out DIR] [--cases abcdefgh]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PRSCOPE = "asparagusD/PRScope"
SANDBOX = "prscope-sandbox"
MARKER = "<!-- PRSCOPE_REPORT -->"
ANALYZE = ".github/workflows/prscope-analyze.yml"
PUBLISH = ".github/workflows/prscope-publish.yml"
PINNED = re.compile(r"(asparagusD/PRScope/actions/(?:analyze|publish))@[0-9a-f]{40}")
ODD_PATH = "src/odd name `tick` @asparagusD.py"  # space, backtick, @mention (case f)
TIMEOUT = 900  # seconds to wait for one pull request's comment

PROJECT = {
    "pyproject.toml": '[project]\nname = "sandbox"\nversion = "0.0.0"\n\n'
    '[tool.prscope]\nsource_roots = ["src"]\n',
    "README.md": "# prscope-sandbox\n\nA small project that exercises PRScope's actions.\n",
    "src/auth.py": "def verify_token(token):\n    return bool(token)\n\n\n"
    "def require_login(user):\n    return user is not None\n",
    "src/users.py": "from auth import verify_token\n\n\n"
    "def get_user(token):\n    return {'ok': verify_token(token)}\n",
    "src/payments.py": "from auth import require_login\n\n\n"
    "def charge(user, amount):\n    return require_login(user) and amount > 0\n",
    "src/admin.py": "import auth\nfrom notifications import send_alert\n\n\n"
    "def ban(user):\n    send_alert(user)\n    return auth.require_login(user)\n",
    "src/notifications.py": "import smtplib\n\n\ndef send_alert(user):\n"
    "    return smtplib.SMTP_PORT\n",
    "src/main.py": "from billing import make_invoice\nfrom users import get_user\n\n\n"
    "def run(token):\n    return make_invoice(get_user(token), 1)\n",
    "src/billing/__init__.py": "from billing.invoice import make_invoice\n\n"
    '__all__ = ["make_invoice"]\n',
    "src/billing/invoice.py": "from payments import charge\n\n\n"
    "def make_invoice(user, amount):\n    return charge(user, amount)\n",
    "tests/test_auth.py": "from auth import verify_token\n\n\n"
    "def test_verify():\n    assert verify_token('t')\n",
    "tests/test_users.py": "from users import get_user\n\n\n"
    "def test_get_user():\n    assert get_user('t')['ok']\n",
    "tests/test_payments.py": "from payments import charge\n\n\n"
    "def test_charge():\n    assert charge(1, 2)\n",
    "tests/test_billing.py": "from billing import make_invoice\n\n\n"
    "def test_invoice():\n    assert make_invoice(1, 2)\n",
}
ZERO_WEIGHTS = (
    "\n[tool.prscope.risk]\nweights = { direct_reach = 0, transitive_reach = 0, "
    "hub_position = 0, change_breadth = 0, test_gap = 0, structural_flags = 100 }\n"
)
CASES = {
    "a": "modify a hub (auth.py)",
    "b": "delete a module that is still imported",
    "c": "rename a module, references updated",
    "d": "docs only",
    "e": "introduce a syntax error",
    "f": "a path with a space, a backtick and an @mention",
    "g": "change [tool.prscope] to zero the weights",
    "h": "push a second commit to pull request a",
    "i": "re-run the analyze run of pull request d (attempt 2)",
}


def workflows(sha: str) -> dict[str, str]:
    """The fork-safe example pair with both actions pinned to ``sha``."""
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("the PRScope commit must be a full 40-character SHA")
    out = {}
    for name in ("prscope-analyze.yml", "prscope-publish.yml"):
        text = (ROOT / "examples" / "fork-safe" / name).read_text(encoding="utf-8")
        pinned, count = PINNED.subn(rf"\1@{sha}", text)
        if count != 1:
            raise ValueError(f"{name}: expected one pinned PRScope action, found {count}")
        out[f".github/workflows/{name}"] = pinned
    return out


def permissions(log: str) -> dict[str, str]:
    """The GITHUB_TOKEN permissions block of a run log (``gh run view --log``)."""
    found: dict[str, str] = {}
    inside = False
    for raw in log.splitlines():
        line = re.sub(r"^.*?\d{4}-\d\d-\d\dT[\d:.]+Z ?", "", raw).replace("##[group]", "")
        if "GITHUB_TOKEN Permissions" in line:
            inside, found = True, {}
            continue
        if inside:
            match = re.fullmatch(r"\s*([A-Za-z][A-Za-z ]*?): (read|write|none)\s*", line)
            if not match:
                if found:
                    break
                continue
            found[match.group(1)] = match.group(2)
    return found


def outcome(log: str) -> tuple[str, int | None]:
    """The publish decision line and the comment id it created or edited."""
    decision = next(
        (m.group(1) for m in re.finditer(r"Z ((?:report|nothing|\S+-notice): .*)$", log, re.M)),
        "",
    )
    comment = re.search(r"comment (?:created|edited) \(id (\d+)\)", log)
    return decision, int(comment.group(1)) if comment else None


def checks_out(log: str) -> bool:
    """Whether a run log shows any checkout (actions/checkout or a git fetch)."""
    return bool(re.search(r"actions/checkout|Syncing repository|git .*fetch ", log))


def mentions(html: str) -> int:
    """User-mention links GitHub created in a comment's rendered HTML."""
    return len(re.findall(r'class="user-mention|data-hovercard-type="user"', html))


def _seconds(start: str, end: str) -> float:
    def parse(stamp: str) -> datetime:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00"))

    return (parse(end) - parse(start)).total_seconds()


@dataclass
class Case:
    key: str
    title: str
    pr: int = 0
    head: str = ""
    analyze: dict[str, Any] = field(default_factory=dict)
    publish: dict[str, Any] = field(default_factory=dict)
    comments: list[dict[str, Any]] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)


class Sandbox:
    def __init__(self, owner: str, work: Path, out: Path) -> None:
        self.repo = f"{owner}/{SANDBOX}"
        self.work = work / SANDBOX
        self.out = out

    # -- processes (argument lists only) ------------------------------------------------
    def gh(self, *args: str, check: bool = True) -> str:
        done = subprocess.run(
            ["gh", *args], capture_output=True, text=True, encoding="utf-8", check=False
        )
        if check and done.returncode != 0:
            raise RuntimeError(f"gh {args[0]} failed: {done.stderr.strip()[:500]}")
        return done.stdout

    def api(self, path: str, *args: str) -> Any:
        return json.loads(self.gh("api", f"repos/{self.repo}/{path}", *args) or "null")

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(self.work), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        return done.stdout.strip()

    # -- setup ------------------------------------------------------------------------
    def ensure(self, sha: str) -> None:
        files = {**PROJECT, **workflows(sha)}
        exists = self.gh("repo", "view", self.repo, "--json", "name", check=False).strip()
        if not exists:
            self.gh(
                "repo",
                "create",
                self.repo,
                "--private",
                "--description",
                "PRScope end-to-end sandbox (private)",
            )
        # autocrlf off at clone time: set afterwards, a Windows checkout already holds CRLF
        # copies, and the next `git add -A` commits every file (found in C8.G).
        self.gh("repo", "clone", self.repo, str(self.work), "--", "-c", "core.autocrlf=false")
        if exists:
            self.git("switch", "main")
        else:
            self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.write(files)
        self.git("add", "--", *files)
        if self.git("status", "--porcelain"):
            self.git("commit", "-m", f"Pin PRScope {sha[:12]} and the sample project")
            self.git("push", "-u", "origin", "main")
        self.api(
            "actions/permissions/workflow",
            "-X",
            "PUT",
            "-f",
            "default_workflow_permissions=read",
            "-F",
            "can_approve_pull_request_reviews=false",
        )

    def write(self, files: dict[str, str]) -> None:
        for name, text in files.items():
            path = self.work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    # -- cases ------------------------------------------------------------------------
    def change(self, key: str) -> None:
        w = self.write
        if key == "a":
            w({"src/auth.py": PROJECT["src/auth.py"] + "\n\ndef logout(user):\n    return None\n"})
        elif key == "b":
            self.git("rm", "-q", "src/notifications.py")
        elif key == "c":
            self.git("mv", "src/users.py", "src/accounts.py")
            w({"src/main.py": PROJECT["src/main.py"].replace("from users", "from accounts")})
            w({"tests/test_users.py": PROJECT["tests/test_users.py"].replace("users", "accounts")})
        elif key == "d":
            w({"README.md": PROJECT["README.md"] + "\nSee the pull requests for the cases.\n"})
        elif key == "e":
            w({"src/auth.py": PROJECT["src/auth.py"] + "\n\ndef broken(:\n    pass\n"})
        elif key == "f":
            w({ODD_PATH: "from auth import verify_token\n\nOK = verify_token('x')\n"})
        elif key == "g":
            w({"pyproject.toml": PROJECT["pyproject.toml"] + ZERO_WEIGHTS})
            w({"src/auth.py": PROJECT["src/auth.py"] + "\n\ndef logout(user):\n    return None\n"})
        elif key == "h":
            w(
                {
                    "src/auth.py": self.work.joinpath("src/auth.py").read_text(encoding="utf-8")
                    + "\n\ndef refresh(token):\n    return token\n"
                }
            )
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"case {key}: {CASES[key]}")

    def open(self, case: Case) -> None:
        branch = f"case-{case.key}"
        if case.key == "h":
            branch = "case-a"
            self.git("switch", "-q", branch)
        else:
            self.git("switch", "-q", "-C", branch, "origin/main")
        self.change(case.key)
        self.git("push", "-q", *(["-f"] if case.key != "h" else []), "origin", branch)
        case.head = self.git("rev-parse", "HEAD")
        if case.key == "h":
            return
        url = self.gh(
            "pr",
            "create",
            "--repo",
            self.repo,
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            f"Case {case.key}: {case.title}",
            "--body",
            "PRScope C8.6 sandbox case.",
        ).strip()
        case.pr = int(url.rstrip("/").rsplit("/", 1)[1])

    # -- waiting and evidence ------------------------------------------------------------
    def run_for(self, workflow: str, head: str, attempt: int = 1) -> dict[str, Any]:
        query = f"actions/workflows/{Path(workflow).name}/runs?head_sha={head}&per_page=20"
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            runs = self.api(query)["workflow_runs"]
            done = [r for r in runs if r["status"] == "completed"]
            done = [r for r in done if r.get("run_attempt", 1) >= attempt]
            if done:
                return dict(done[0])
            time.sleep(10)
        raise TimeoutError(f"no completed run of {workflow} for {head[:12]}")

    def run_details(self, run: dict[str, Any]) -> dict[str, Any]:
        log = self.gh("run", "view", str(run["id"]), "--repo", self.repo, "--log", check=False)
        attempt = run.get("run_attempt", 1)
        jobs = self.api(f"actions/runs/{run['id']}/attempts/{attempt}/jobs")["jobs"]
        job = jobs[0] if jobs else {}
        decision, comment = outcome(log)
        return {
            "id": run["id"],
            "attempt": attempt,
            "conclusion": run["conclusion"],
            "path": run.get("path", ""),
            "created_at": run["created_at"],
            "job_seconds": _seconds(job["started_at"], job["completed_at"]) if job else None,
            "permissions": permissions(log),
            "checkout": checks_out(log),
            "decision": decision,
            "comment_id": comment,
        }

    def ours(self, pr: int) -> list[dict[str, Any]]:
        raw = self.api(
            f"issues/{pr}/comments?per_page=100", "-H", "Accept: application/vnd.github.full+json"
        )
        return [
            {
                "id": c["id"],
                "author": c["user"]["login"],
                "type": c["user"]["type"],
                "created_at": c["created_at"],
                "updated_at": c["updated_at"],
                "body": c["body"],
                "mentions": mentions(c.get("body_html", "")),
                "body_html": c.get("body_html", ""),
            }
            for c in raw
            if c["body"].startswith(MARKER)
        ]

    def wait_comment(self, pr: int, head: str, since: str) -> list[dict[str, Any]]:
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            found = self.ours(pr)
            if any(head[:7] in c["body"] and c["updated_at"] >= since for c in found):
                return found
            time.sleep(10)
        raise TimeoutError(f"no PRScope comment for #{pr} at {head[:12]}")

    def settle(self, case: Case, pr: int, attempt: int = 1) -> None:
        analyze = self.run_for(ANALYZE, case.head, attempt)
        case.analyze = self.run_details(analyze)
        case.comments = self.wait_comment(pr, case.head, analyze["updated_at"])
        publish = self.publish_for(case.comments[0]["id"], analyze["updated_at"])
        case.publish = self.run_details(publish) if publish else {}
        if case.publish.get("job_seconds") is not None:
            case.timings = {
                "analyze_job": case.analyze["job_seconds"],
                "publish_job": case.publish["job_seconds"],
                "event_to_comment": _seconds(analyze["created_at"], case.comments[0]["updated_at"]),
            }

    def publish_for(self, comment: int, since: str) -> dict[str, Any] | None:
        """The publish run (event workflow_run) whose log names ``comment``."""
        for _ in range(30):
            runs = self.api(f"actions/workflows/{Path(PUBLISH).name}/runs?per_page=30")
            for run in runs["workflow_runs"]:
                if run["status"] != "completed" or run["created_at"] < since[:19]:
                    continue
                log = self.gh(
                    "run", "view", str(run["id"]), "--repo", self.repo, "--log", check=False
                )
                if outcome(log)[1] == comment:
                    return dict(run)
            time.sleep(10)
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sha", help="PRScope commit the workflows pin (default HEAD)")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "sandbox")
    parser.add_argument("--cases", default="abcdefghi")
    args = parser.parse_args(argv)
    sha = (
        args.sha
        or subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    subprocess.run(["gh", "api", f"repos/{PRSCOPE}/commits/{sha}", "--silent"], check=True)
    owner = subprocess.run(
        ["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, check=True
    ).stdout.strip()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        box = Sandbox(owner, Path(tmp), args.out)
        box.ensure(sha)
        cases = {key: Case(key, CASES[key]) for key in args.cases}
        for key in (k for k in "abcdefg" if k in cases):
            box.open(cases[key])
        for key in (k for k in "abcdefg" if k in cases):
            case = cases[key]
            box.settle(case, case.pr)
            print(f"{key}: #{case.pr} {case.analyze['conclusion']} {case.publish.get('decision')}")
        if "h" in cases and "a" in cases:
            cases["h"].pr = cases["a"].pr
            box.open(cases["h"])
            box.settle(cases["h"], cases["h"].pr)
        if "i" in cases and "d" in cases:
            cases["i"].pr, cases["i"].head = cases["d"].pr, cases["d"].head
            box.gh("run", "rerun", str(cases["d"].analyze["id"]), "--repo", box.repo)
            box.settle(cases["i"], cases["i"].pr, attempt=2)
        evidence = {
            "sandbox": box.repo,
            "prscope_sha": sha,
            "visibility": "private",
            "cases": [vars(c) for c in cases.values()],
        }
        text = json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=False)
        (args.out / "evidence.json").write_text(text + "\n", encoding="utf-8")
    print(f"evidence: {args.out / 'evidence.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
