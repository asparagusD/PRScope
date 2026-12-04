"""Every fixture's report.json, as the writer produces it, passes the strict validator
(ADR-0011): the writer never emits what the publisher would refuse."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from prscope.pipeline import AnalyzeRequest, analyze
from prscope.reporting import report_json
from prscope.reporting.validate import check
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_the_fixture_report_validates(name: str, repo: Callable[[str], BuiltRepo]) -> None:
    built = repo(name)
    request = AnalyzeRequest(built.path, built.base, built.head)
    report = analyze(request, repository="o/r", number=1)
    result = check(report_json.write(report))
    assert result.problems == (), (name, result.problems[:5])
