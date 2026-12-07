"""tools/workflow_rules.py: the rules actionlint and zizmor do not check (actions-security,
THREAT_MODEL §5, ADR-0032). The repository's own workflows and actions pass; each rule
fires on a small bad sample."""

from __future__ import annotations

from pathlib import Path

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


def test_the_publish_action_never_writes_the_job_environment() -> None:
    action = """runs:
  using: composite
  steps:
    - shell: bash
      run: echo x >> "$GITHUB_ENV"
"""
    assert any("GITHUB_ENV" in m for m in _rules("actions/publish/action.yml", action))


# --- ADR-0032: the single reviewed zizmor ignore ------------------------------------------

PUBLISH = f"""name: PRScope publish
on:
  workflow_run: # zizmor: ignore[dangerous-triggers] {rules.ADR_URL}
    workflows: [PRScope analyze]
    types: [completed]
permissions: {{}}
concurrency:
  group: prscope-publish-${{{{ github.event.workflow_run.head_sha }}}}
jobs:
  publish:
    if: github.event.workflow_run.event == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      actions: read
      pull-requests: write
    steps:
      - uses: asparagusD/PRScope/actions/publish@{SHA} # pre-release
        with:
          analyze-workflow-path: .github/workflows/prscope-analyze.yml
"""
IF_LINE = "    if: github.event.workflow_run.event == 'pull_request'\n"
SECOND_JOB = f"  other:\n    uses: org/r/.github/workflows/w.yml@{SHA}\n"
FED_PATH = "analyze-workflow-path: ${{ github.event.workflow_run.path }}"


def test_adr_0032_allows_the_ignore_on_a_publish_only_job() -> None:
    assert _rules("examples/fork-safe/prscope-publish.yml", PUBLISH) == []


@pytest.mark.parametrize(
    "text",
    [
        PUBLISH.replace("dangerous-triggers", "template-injection"),  # another rule
        GOOD.replace("on:\n  pull_request:", "on:\n  pull_request: # zizmor: ignore[x]"),
        PUBLISH.replace(
            "      pull-requests: write\n", "      pull-requests: write\n      contents: write\n"
        ),
        PUBLISH + "      - run: echo hi\n",  # a second step
        PUBLISH.replace("actions/publish@", "actions/analyze@"),  # not the publish action
        PUBLISH.replace("asparagusD/PRScope", "evil/x"),  # someone else's action
        PUBLISH.replace(rules.ADR_URL, "ADR-0032"),  # the reason must carry the full URL
        PUBLISH.replace(IF_LINE, ""),  # the pull_request-only condition
        PUBLISH.replace("types: [completed]", "types: [completed, requested]"),
        PUBLISH + SECOND_JOB,  # a second job calling a reusable workflow
        PUBLISH.replace("analyze-workflow-path: .github/workflows/prscope-analyze.yml", FED_PATH),
        PUBLISH.replace("# zizmor: ignore", "# ZIZMOR : ignore"),  # another spelling
        PUBLISH + '      - uses: ./x\n        env:\n          A: "$GITHUB_ENV"\n',
    ],
)
def test_the_ignore_cannot_spread(text: str) -> None:
    found = _rules("examples/x.yml", text)
    assert any("zizmor" in message or "ADR-0032" in message for message in found), found


def test_no_zizmor_configuration_and_no_severity_flags() -> None:
    root = rules.ROOT
    assert not (root / "zizmor.yml").exists() and not (root / ".github" / "zizmor.yml").exists()
    dev = (root / "tools" / "dev.py").read_text(encoding="utf-8")
    for flag in ("--min-severity", "--min-confidence", "--persona", "--config", "--no-config"):
        assert flag not in dev


def _dogfood_pair(root: Path, analyze: str, publish: str) -> None:
    folder = root / ".github" / "workflows"
    folder.mkdir(parents=True)
    for name, action, sha in (
        ("dogfood.yml", "analyze", analyze),
        ("dogfood-publish.yml", "publish", publish),
    ):
        line = f"      - uses: asparagusD/PRScope/actions/{action}@{sha}"
        (folder / name).write_text("permissions: {}\n" + line + "\n", encoding="utf-8")


def test_the_dogfood_pair_pins_one_sha(tmp_path: Path) -> None:
    _dogfood_pair(tmp_path, "a" * 40, "a" * 40)
    assert rules.check(tmp_path) == []
    assert rules.dogfood_pins(tmp_path) == {"a" * 40}


def test_the_dogfood_pair_refuses_two_shas(tmp_path: Path) -> None:
    _dogfood_pair(tmp_path, "a" * 40, "b" * 40)
    assert [f.rule for f in rules.check(tmp_path)] == [
        "the dogfood pair pins both actions to one SHA"
    ]


def test_half_a_dogfood_pair_is_refused(tmp_path: Path) -> None:
    _dogfood_pair(tmp_path, "a" * 40, "a" * 40)
    (tmp_path / ".github" / "workflows" / "dogfood-publish.yml").unlink()
    assert len(rules.check(tmp_path)) == 1


def test_example_pins_are_read_from_every_example(tmp_path: Path) -> None:
    """C13.3: dev.py workflows checks each pin against EXAMPLE_PIN_FLOOR and HEAD."""
    sha = "1" * 40
    folder = tmp_path / "examples" / "x"
    folder.mkdir(parents=True)
    (folder / "a.yml").write_text(f"- uses: asparagusD/PRScope/actions/analyze@{sha} # v")
    (folder / "b.yml").write_text("- uses: actions/checkout@" + "2" * 40)
    assert rules.example_pins(tmp_path) == {sha}
    assert len(rules.example_pins()) == 1  # the real examples pin one PRScope commit
