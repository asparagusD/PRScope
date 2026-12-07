#!/usr/bin/env python3
"""Workflow and action rules the linters do not check (actions-security, THREAT_MODEL §5).

Standard library only, line-based (no YAML library): the files it reads are ours and kept
in the plain block style these rules expect. Checked in .github/workflows/, actions/*/
and examples/:

1. ``pull_request_target`` appears nowhere, not even in a comment (actions-security 1).
2. No ``${{`` inside a ``run:`` script, inline or block (actions-security 5, T4).
3. Every ``uses:`` is local (``./``) or pinned by a full 40-character commit SHA, and no
   ``docker://`` image is used (actions-security 6, T14).
4. A workflow triggered by ``workflow_run``, and the publish action, check out nothing
   (actions-security 3, THREAT_MODEL §5.2).
5. Every ``actions/checkout`` sets ``persist-credentials: false``.
6. Every workflow sets ``permissions`` at the top level.
7. ``pip install`` appears nowhere under actions/ (ADR-0012).
8. The dogfood pair (dogfood.yml, dogfood-publish.yml) pins PRScope's analyze and publish
   actions to one and the same SHA (ADR-0033); ``dev.py workflows`` also checks that
   this SHA is an ancestor of HEAD.

Usage: python tools/workflow_rules.py [--root DIR]; exit 1 when any rule fails.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_RUN = re.compile(r"^(\s*)(?:-\s+)?run:\s*(.*)$")
_USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^\s'\"#]+)")
_PINNED = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
_CHECKOUT = re.compile(r"^\s*(?:-\s+)?uses:\s*actions/checkout@")


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule}"


def files(root: Path) -> list[Path]:
    found = [
        *sorted((root / ".github" / "workflows").glob("*.yml")),
        *sorted((root / "actions").glob("*/action.yml")),
        *sorted((root / "examples").rglob("*.yml")),
    ]
    return [path for path in found if path.is_file()]


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _run_blocks(lines: list[str]) -> list[tuple[int, str]]:
    """(line number, script text) for every run: key, inline or as a block scalar."""
    blocks = []
    for number, line in enumerate(lines, start=1):
        match = _RUN.match(line)
        if match is None:
            continue
        value = match.group(2)
        if value and value[0] not in "|>":
            blocks.append((number, value))
            continue
        key_indent = _indent(line) + (len(line.lstrip(" ")) - len(line.lstrip(" -")))
        body = []
        for following in lines[number:]:
            if following.strip() and _indent(following) <= key_indent:
                break
            body.append(following)
        blocks.append((number, "\n".join(body)))
    return blocks


def _with_block(lines: list[str], start: int) -> str:
    """The lines of the step that begins near ``start`` (0-based), up to the next step."""
    step_indent = _indent(lines[start])
    body = [lines[start]]
    for following in lines[start + 1 :]:
        if following.strip().startswith("- ") and _indent(following) <= step_indent:
            break
        if following.strip() and _indent(following) < step_indent:
            break
        body.append(following)
    return "\n".join(body)


def check_text(name: str, text: str) -> list[Finding]:
    lines = text.splitlines()
    found: list[Finding] = []
    is_workflow = "/workflows/" in name.replace("\\", "/") or name.startswith("examples")
    is_action = name.replace("\\", "/").endswith("action.yml")
    for number, line in enumerate(lines, start=1):
        if "pull_request_target" in line:
            found.append(Finding(name, number, "pull_request_target is never used"))
        uses = _USES.match(line)
        if uses is not None:
            target = uses.group(1)
            if target.startswith("docker://"):
                found.append(Finding(name, number, "no docker:// images"))
            elif not target.startswith("./") and _PINNED.match(target) is None:
                found.append(Finding(name, number, "uses: must be pinned by a 40-hex SHA"))
        if _CHECKOUT.match(line):
            step = _with_block(lines, number - 1)
            if "persist-credentials: false" not in step:
                found.append(Finding(name, number, "checkout needs persist-credentials: false"))
        if "pip install" in line and name.replace("\\", "/").startswith("actions/"):
            found.append(Finding(name, number, "no pip install in actions/"))
    for number, script in _run_blocks(lines):
        if "${{" in script:
            found.append(Finding(name, number, "no ${{ }} inside a run: script; use env:"))
    triggered_by_run = any(re.match(r"^\s+workflow_run:", line) for line in lines)
    is_publish_action = name.replace("\\", "/").startswith("actions/publish/")
    if (triggered_by_run or is_publish_action) and any(_CHECKOUT.match(line) for line in lines):
        found.append(Finding(name, 1, "a workflow_run workflow or the publish action checks out"))
    if is_publish_action and ("GITHUB_ENV" in text or "GITHUB_PATH" in text):
        found.append(Finding(name, 1, "the publish action writes nothing to GITHUB_ENV or PATH"))
    if is_workflow and not is_action and not any(line.startswith("permissions:") for line in lines):
        found.append(Finding(name, 1, "a workflow sets top-level permissions"))
    found += _ignores(name, lines, triggered_by_run)
    return found


_IGNORE = "# zizmor: ignore[dangerous-triggers]"
_DIRECTIVE = re.compile(r"zizmor\s*:", re.IGNORECASE)  # any zizmor directive, in any spelling
ADR_URL = (
    "https://github.com/asparagusD/PRScope/blob/main/docs/adr/"
    "ADR-0032-workflow-run-is-the-reviewed-trigger.md"
)
_PUBLISH_USES = re.compile(r"^\s*-\s+uses:\s*asparagusD/PRScope/actions/publish@[0-9a-f]{40}\s")
_JOB_PERMISSIONS = {"actions: read", "pull-requests: write"}
_IF_PULL_REQUEST = "    if: github.event.workflow_run.event == 'pull_request'"


def _ignores(name: str, lines: list[str], triggered_by_run: bool) -> list[Finding]:
    """ADR-0032: the only zizmor ignore allowed is dangerous-triggers on the workflow_run
    trigger of a publish workflow with one job that does nothing but run PRScope's own
    publish action, pinned by SHA, with the two permissions it needs."""
    found: list[Finding] = []
    marked = [n for n, line in enumerate(lines, start=1) if _DIRECTIVE.search(line)]
    for number in marked:
        line = lines[number - 1]
        if _IGNORE not in line or not re.match(r"^\s+workflow_run:", line) or ADR_URL not in line:
            found.append(
                Finding(name, number, "the only zizmor ignore is ADR-0032's, with its URL")
            )
    if not marked:
        return found
    steps = [line for line in lines if re.match(r"^\s*-\s+(uses|run|name|id|if|shell):", line)]
    jobs_at = next((i for i, line in enumerate(lines) if line == "jobs:"), None)
    jobs = (
        []
        if jobs_at is None
        else [line for line in lines[jobs_at + 1 :] if re.match(r"^  [\w-]+:\s*$", line)]
    )
    expressions = [line for line in lines if "${{" in line]
    allowed_expressions = all(
        line.strip().startswith("group: prscope-publish-") for line in expressions
    )
    publish_only = (
        triggered_by_run
        and len(jobs) == 1
        and len(steps) == 1
        and _PUBLISH_USES.match(steps[0] + " ") is not None
        and not any(_RUN.match(line) for line in lines)
        and not any(re.match(r"^\s+uses:", line) for line in lines if line not in steps)
        and "GITHUB_ENV" not in "\n".join(lines)
        and "GITHUB_PATH" not in "\n".join(lines)
        and "permissions: {}" in lines
        and _IF_PULL_REQUEST in lines
        and "    types: [completed]" in lines
        and allowed_expressions
    )
    granted = {
        line.strip() for line in lines if re.match(r"^\s{6}[a-z-]+: (read|write|none)$", line)
    }
    if not publish_only or granted != _JOB_PERMISSIONS:
        found.append(
            Finding(name, marked[0], "ADR-0032's ignore needs a publish-only workflow_run job")
        )
    return found


DOGFOOD = (".github/workflows/dogfood.yml", ".github/workflows/dogfood-publish.yml")
_OWN_PIN = re.compile(r"uses:\s*asparagusD/PRScope/actions/(?:analyze|publish)@([0-9a-f]{40})")


def dogfood_pins(root: Path = ROOT) -> set[str]:
    """Every SHA the dogfood pair pins PRScope's own actions to (ADR-0033)."""
    pins: set[str] = set()
    for name in DOGFOOD:
        path = root / name
        if path.is_file():
            pins.update(_OWN_PIN.findall(path.read_text(encoding="utf-8")))
    return pins


# The examples users copy must pin a PRScope commit that has every publish security fix
# (C13.3): `dev.py workflows` checks that this commit is an ancestor of each example pin and
# each pin an ancestor of HEAD. Move it forward with every later security fix.
EXAMPLE_PIN_FLOOR = "17f49f94d272097acfae6c6e00500d91ab68256c"


def example_pins(root: Path = ROOT) -> set[str]:
    """Every SHA the examples pin PRScope's own actions to."""
    pins: set[str] = set()
    for path in sorted((root / "examples").glob("*/*.yml")):
        pins.update(_OWN_PIN.findall(path.read_text(encoding="utf-8")))
    return pins


def _dogfood(root: Path) -> list[Finding]:
    present = [name for name in DOGFOOD if (root / name).is_file()]
    if not present:
        return []
    counts = [len(_OWN_PIN.findall((root / n).read_text(encoding="utf-8"))) for n in present]
    if len(present) != 2 or counts != [1, 1] or len(dogfood_pins(root)) != 1:
        return [Finding(present[0], 1, "the dogfood pair pins both actions to one SHA")]
    return []


def check(root: Path = ROOT) -> list[Finding]:
    findings: list[Finding] = []
    for path in files(root):
        name = path.relative_to(root).as_posix()
        findings += check_text(name, path.read_text(encoding="utf-8"))
    return findings + _dogfood(root)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    findings = check(args.root)
    for finding in findings:
        print(finding)
    count = len(files(args.root))
    print(f"workflow rules {'FAIL' if findings else 'OK'}: {count} files, {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
