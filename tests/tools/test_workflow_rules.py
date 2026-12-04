"""tools/workflow_rules.py: the rules actionlint and zizmor do not check (actions-security,
THREAT_MODEL §5). The repository's own workflows and actions pass; each rule fires on a
small bad sample."""

from __future__ import annotations

import pytest

import workflow_rules as rules

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def _rules(name: str, text: str) -> list[str]:
    return [finding.rule for finding in rules.check_text(name, text)]


def test_every_workflow_and_action_here_passes() -> None:
    assert rules.check() == []
    names = {path.relative_to(rules.ROOT).as_posix() for path in rules.files(rules.ROOT)}
    assert {"actions/analyze/action.yml", "actions/publish/action.yml"} <= names


GOOD = f"""name: x
on:
  pull_request:
permissions:
  contents: read
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{SHA} # v7.0.1
        with:
          persist-credentials: false
      - name: say
        env:
          HEAD: ${{{{ github.event.pull_request.head.sha }}}}
        run: |
          echo "$HEAD"
      - uses: ./local-action
"""


def test_a_clean_workflow_has_no_finding() -> None:
    assert _rules(".github/workflows/x.yml", GOOD) == []


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        (GOOD.replace("pull_request:", "pull_request_target:"), "pull_request_target"),
        (GOOD.replace('echo "$HEAD"', 'echo "${{ github.event.pull_request.title }}"'), "${{"),
        (
            GOOD.replace(
                "run: |\n          echo", 'run: echo "${{ github.head_ref }}"\n          #'
            ),
            "${{",
        ),
        (GOOD.replace(f"@{SHA}", "@v7"), "pinned"),
        (GOOD.replace(f"@{SHA}", f"@{SHA[:12]}"), "pinned"),
        (GOOD.replace("./local-action", "docker://alpine:3"), "docker"),
        (
            GOOD.replace("          persist-credentials: false\n", "          fetch-depth: 0\n"),
            "persist",
        ),
        (GOOD.replace("permissions:\n  contents: read\n", ""), "permissions"),
    ],
)
def test_each_rule_fires(text: str, rule: str) -> None:
    found = _rules(".github/workflows/x.yml", text)
    assert any(rule in message for message in found), found


def test_a_workflow_run_workflow_checks_out_nothing() -> None:
    text = GOOD.replace("on:\n  pull_request:", "on:\n  workflow_run:\n    workflows: [a]")
    assert any("checks out" in m for m in _rules(".github/workflows/p.yml", text))


def test_the_publish_action_checks_out_nothing_and_no_pip_in_actions() -> None:
    action = f"""runs:
  using: composite
  steps:
    - uses: actions/checkout@{SHA} # v7.0.1
      with:
        persist-credentials: false
    - shell: bash
      run: python -m pip install prscope
"""
    found = _rules("actions/publish/action.yml", action)
    assert any("checks out" in m for m in found) and any("pip install" in m for m in found)
