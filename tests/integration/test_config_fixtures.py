"""Configuration read from the merge-base through the git layer (ADR-0010, A7), end to end."""

from __future__ import annotations

from collections.abc import Callable

from prscope.model.diagnostics import Code
from prscope.model.impact import FindingCode
from prscope.pipeline import AnalyzeRequest, analyze, blast_at, graph_at
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


def test_a_pr_that_zeroes_the_weights_is_analysed_with_the_base_weights(
    repo: Callable[[str], BuiltRepo],
) -> None:
    built = repo("config-changed")
    expected = CATALOGUE["config-changed"].expected
    view = blast_at(built.path, built.base, built.head)
    assert view.config.source == "merge-base:pyproject.toml"
    assert view.config.risk.weight("direct_reach") == 40
    assert [f.points for f in view.risk.factors] == expected["points"]
    assert view.risk.score == expected["score"]
    assert [a.path.value for a in view.affected if a.hops == 1] == expected["direct"]
    (finding,) = [f for f in view.findings if f.code is FindingCode.CONFIG_CHANGED_IN_PR]
    assert (finding.subject.value, finding.evidence) == ("pyproject.toml", (("keys", "2"),))
    assert list(view.config_changed) == expected["changed_keys"]


def test_the_report_says_which_configuration_applied(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("config-changed")
    report = analyze(AnalyzeRequest(built.path, built.base, built.head)).to_dict()
    assert report["config"] == {
        "source": "merge-base:pyproject.toml",
        "changed_in_pr": True,
        "changed_keys": ["exclude", "risk.weights"],
        "roots": ["src", "."],
        "projects": [],
    }


def test_local_config_bytes_replace_the_merge_base(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("config-changed")
    local = b'[tool.prscope]\nsource_roots = ["src"]\nexclude = ["src/b.py"]\n'
    report = analyze(AnalyzeRequest(built.path, built.base, built.head, config=local))
    assert report.config.source == "cli"
    assert [a.path.value for a in report.affected] == ["src/a.py"]  # b.py excluded locally


def test_without_a_pyproject_the_defaults_apply(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("pair")
    report = analyze(AnalyzeRequest(built.path, built.base, built.head)).to_dict()
    assert report["config"] == {
        "source": "defaults",
        "changed_in_pr": False,
        "changed_keys": [],
        "roots": ["."],
        "projects": [],
    }


def test_configured_roots_end_a_namespace_false_alarm(repo: Callable[[str], BuiltRepo]) -> None:
    # ADR-0026: with its own roots ["src", "lib"] read, lib/ns is a portion too.
    built = repo("namespace-packages")
    view = graph_at(built.path, built.head)
    assert not [d for d in view.diagnostics if d.code is Code.ROOTS_SUSPECT]
    assert "lib" in [index.root for index in view.layout.indexes]
