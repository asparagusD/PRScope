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
    if is_workflow and not is_action and not any(line.startswith("permissions:") for line in lines):
        found.append(Finding(name, 1, "a workflow sets top-level permissions"))
    return found


def check(root: Path = ROOT) -> list[Finding]:
    findings: list[Finding] = []
    for path in files(root):
        name = path.relative_to(root).as_posix()
        findings += check_text(name, path.read_text(encoding="utf-8"))
    return findings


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
