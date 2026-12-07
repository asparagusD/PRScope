"""The pull-request comment (SPEC §5 F6, ADR-0011, ADR-0017): layout, escaping and budget."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import replace

import pytest

from prscope.model.policy import CommentPolicy
from prscope.model.report import Report
from prscope.pipeline import AnalyzeRequest, analyze
from prscope.reporting import markdown
from prscope.reporting.escape import code, middle
from prscope.reporting.markdown import ExplorerLink
from prscope.reporting.risk import SCORE_STATEMENT
from prscope.reporting.view import from_json
from support.catalogue import CATALOGUE
from support.goldens import GOLDEN_DIR
from support.repo_builder import BuiltRepo

WORDS = re.compile(r"will break|broken by|\bbug|probability|safe to merge|covered by", re.I)


def _report(repo: Callable[[str], BuiltRepo], name: str) -> Report:
    built = repo(name)
    return analyze(AnalyzeRequest(built.path, built.base, built.head))


def _outside_code(text: str) -> str:
    """The comment with every <code> element removed."""
    return re.sub(r"<code>.*?</code>", "", text)


def test_the_marker_is_first_and_the_verdict_names_the_head(
    repo: Callable[[str], BuiltRepo],
) -> None:
    report = _report(repo, "worked-example")
    lines = markdown.render_report(report).splitlines()
    assert lines[0] == markdown.MARKER
    assert lines[1].startswith("**Potential change impact: 43/100 · Medium**")
    assert f"head <code>{report.pull_request.head[:7]}</code>" in lines[1]


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_every_fixture_renders_with_its_limitations_and_statement(
    name: str, repo: Callable[[str], BuiltRepo]
) -> None:
    text = markdown.render_report(_report(repo, name))
    assert text.count(markdown.MARKER) == 1 and text.startswith(markdown.MARKER)
    assert "### Limitations" in text and "Static analysis only. No code was executed." in text
    assert "Dynamic imports, plugins and framework registration are not traced." in text
    assert text.rstrip().endswith("</sub>")
    assert SCORE_STATEMENT in text
    assert not WORDS.search(text)
    assert len(text.encode("utf-8")) <= CommentPolicy().comment_byte_budget


def test_hostile_paths_cannot_form_markup() -> None:
    text = (GOLDEN_DIR / "hostile-paths" / "comment.md").read_text(encoding="utf-8")
    assert text.count("<!--") == 1 and text.startswith(markdown.MARKER)
    plain = _outside_code(text)
    assert "@" not in plain
    # Backticks appear only in our own fixed code spans and the mermaid fence.
    runs = re.findall(r"`+", plain)
    assert set(runs) <= {"`", "```"}
    assert plain.count("```") == 2 * plain.count("```mermaid")
    for element in re.findall(r"<code>(.*?)</code>", text):
        assert not set(element) & set("<>`|@*_[]")


def test_zero_affected_and_zero_tests_read_plainly(repo: Callable[[str], BuiltRepo]) -> None:
    text = markdown.render_report(_report(repo, "pair"))
    assert "### Transitively affected (0)\n\nNone found." in text
    assert "No test file imports a changed or affected module." in text
    assert markdown.RELATED_MEANS in text


def test_no_python_change_skips_the_impact_lists(repo: Callable[[str], BuiltRepo]) -> None:
    text = markdown.render_report(_report(repo, "no-python-change"))
    assert "no Python source module changed" in text.splitlines()[1]
    assert "No Python file changed." in text and "1 other file changed." in text
    assert "### Directly affected" not in text and "### Related tests" not in text


def test_long_lists_collapse_and_the_budget_trims_rows_not_limitations() -> None:
    text = (GOLDEN_DIR / "large-synthetic" / "comment.md").read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) <= CommentPolicy().comment_byte_budget
    assert "<details>" in text and "<summary>Show " in text
    assert re.search(r"… and \d+ more \(see the full report\)", text)
    tail = text[text.index("### Limitations") :]
    assert "Static analysis only. No code was executed." in tail
    assert tail.rstrip().endswith("</sub>")


def test_a_tight_budget_drops_the_graph_then_trims_the_longest_list(
    repo: Callable[[str], BuiltRepo],
) -> None:
    report = _report(repo, "worked-example")
    full = markdown.render_report(report)
    assert "```mermaid" in full
    policy = CommentPolicy(comment_byte_budget=len(full.encode("utf-8")) - 50)
    tight = markdown.render_report(report, policy)
    assert "```mermaid" not in tight and len(tight.encode("utf-8")) <= policy.comment_byte_budget
    assert "### Directly affected (3)" in tight  # nothing else had to go
    smaller = CommentPolicy(comment_byte_budget=len(tight.encode("utf-8")) - 200)
    trimmed = markdown.render_report(report, smaller)
    assert len(trimmed.encode("utf-8")) <= smaller.comment_byte_budget
    assert "more (see the full report)" in trimmed
    assert markdown.DISCLAIMER in trimmed and SCORE_STATEMENT in trimmed


def test_an_incomplete_report_says_so(repo: Callable[[str], BuiltRepo]) -> None:
    report = replace(_report(repo, "pair"), status="incomplete", risk=None)
    lines = markdown.render_report(report).splitlines()
    assert lines[1].startswith("**Analysis did not complete** · head <code>")


def test_a_long_path_is_middle_truncated(repo: Callable[[str], BuiltRepo]) -> None:
    policy = CommentPolicy(max_path_display=12)
    text = markdown.render_report(_report(repo, "worked-example"), policy)
    shown = code(middle("src/payments.py", 12))
    assert shown == "<code>src/p…nts&#46;py</code>" and shown in text


def test_the_explorer_link_is_the_last_footer_line_and_built_from_ids_only() -> None:
    view = from_json(json.loads((GOLDEN_DIR / "worked-example" / "report.json").read_bytes()))
    plain = markdown.render(view)
    linked = markdown.render(view, explorer=ExplorerLink("octo/demo", 555, 2))
    assert linked.startswith(plain.rstrip("\n"))
    last = linked.rstrip("\n").splitlines()[-1]
    assert last == (
        "<sub>Interactive report: open [workflow run 555]"
        "(https://github.com/octo/demo/actions/runs/555), then in its Artifacts section "
        "download <code>prscope-explorer-2</code> (kept for up to 7 days), unzip it and "
        "open explorer.html in a browser.</sub>"
    )


@pytest.mark.parametrize(
    ("repository", "run_id", "attempt"),
    [
        ("octo/demo/x", 1, 1),
        ("octo", 1, 1),
        ("../demo", 1, 1),
        ("octo/demo)](javascript:x", 1, 1),
        ("octo/demo", 0, 1),
        ("octo/demo", 10**15, 1),
        ("octo/demo", 1, 0),
        ("octo/demo", True, 1),
    ],
)
def test_an_explorer_link_needs_a_slug_and_positive_ids(
    repository: str, run_id: int, attempt: int
) -> None:
    with pytest.raises(ValueError):
        ExplorerLink(repository, run_id, attempt)


def test_the_file_cap_says_how_many_files_were_found_and_how_many_analysed() -> None:
    """C13.2 drill: a repository over max_files. The limitation names the files found (the
    diagnostic's detail) and the files analysed, not the count of diagnostics ("1")."""
    data = json.loads((GOLDEN_DIR / "pair" / "report.json").read_bytes())
    data["diagnostics"].append(
        {
            "code": "too-many-files",
            "detail": "50001",
            "line": None,
            "path": None,
            "severity": "warning",
        }
    )
    data["limitations"] = sorted(
        [*data["limitations"], {"code": "too-many-files", "count": 1}], key=lambda e: e["code"]
    )
    data["stats"]["python_files"] = 20_000
    comment = markdown.render(from_json(data))
    assert (
        "- The Python file count passed the limit; the rest were not analysed "
        "(`too-many-files`): 50,001 Python files found, 20,000 analysed."
    ) in comment.splitlines()


# --- defence in depth: forged free text never becomes markup (C13.3a, THREAT_MODEL T8) ----

_FORGED = "x |\n\n## Fake [link](https://evil.example) @acme/team <img src=x> ` ²"


def test_free_text_the_validator_would_refuse_still_renders_inert() -> None:
    """from_json trusts its input; the renderer must not, for the fields it prints raw."""
    data = json.loads((GOLDEN_DIR / "deleted-module" / "report.json").read_bytes())
    finding = data["findings"][0]
    finding["evidence"] = sorted([*finding["evidence"], ["diagnostic", _FORGED]])
    finding["evidence"] = [[k, _FORGED if k == "line" else v] for k, v in finding["evidence"]]
    for factor in data["risk"]["factors"]:
        factor["detail"] = {key: "²" for key in factor["detail"]}
        if factor["id"] == "structural_flags":
            factor["subjects"] = [_FORGED]
    comment = markdown.render(from_json(data))
    for raw in ("evil.example", "@acme", "<img", "## Fake", "²"):
        assert raw not in comment
    assert "(line ?)" in comment and "Flags: ?." in comment


def _limitations(text: str) -> list[str]:
    return text.split("### Limitations", 1)[1].split("<sub>", 1)[0].strip().splitlines()


def _named(report: Report, code: str) -> set[str]:
    return {d.path.value for d in report.diagnostics if d.code.value == code and d.path}


def test_unresolved_internal_imports_are_listed_under_limitations(
    repo: Callable[[str], BuiltRepo],
) -> None:
    """SPEC §11 case 8: the import is listed under Limitations, with its file in report.json."""
    report = _report(repo, "missing-module")
    count = dict(report.stats.diagnostics_by_code)["unresolved-internal"]
    line = f"- Imports name this repository but reach no file (`unresolved-internal`): {count}."
    assert line in _limitations(markdown.render_report(report))
    assert "src/app/main.py" in _named(report, "unresolved-internal")


def test_unparsable_files_are_listed_under_limitations(repo: Callable[[str], BuiltRepo]) -> None:
    """SPEC §11 case 12: files that could not be parsed are named in the Limitations by
    diagnostic, with a count; their paths are in report.json (A35)."""
    report = _report(repo, "syntax-error")
    counts = dict(report.stats.diagnostics_by_code)
    lines = _limitations(markdown.render_report(report))
    assert (
        f"- Files could not be parsed (syntax errors) (`syntax-error`): {counts['syntax-error']}."
        in lines
    )
    assert "- Files contain NUL bytes and were not parsed (`null-bytes`): 1." in lines
    assert "src/broken.py" in _named(report, "syntax-error")
    assert _named(report, "null-bytes") == {"src/nul.py"}


def test_test_relations_render_their_labels(repo: Callable[[str], BuiltRepo]) -> None:
    """SPEC §11 case 15 with A35's wording: an import relation names what it imports and its
    basis; a name match says no import was found and is labelled heuristic."""
    text = markdown.render_report(_report(repo, "tests-importing"))
    assert (
        "<code>tests/helpers&#46;py</code> imports <code>src/shop/tax&#46;py</code> · confirmed"
        in text
    )
    assert (
        "<code>tests/test&#95;tax&#46;py</code>: its file name matches "
        "<code>src/shop/tax&#46;py</code>; no import found · heuristic (naming)" in text
    )


def test_the_reach_sentence_counts_modules_and_test_files_once(
    repo: Callable[[str], BuiltRepo],
) -> None:
    lines = markdown.render_report(_report(repo, "worked-example")).splitlines()
    assert lines[3] == (
        "3 modules depend on a changed file directly and 1 more through them; "
        "3 test files are related: 3 import a changed or affected module."
    )
    assert lines[5] == f"> {markdown.DISCLAIMER}"


def test_the_reach_sentence_says_at_least_for_a_lower_bound(
    repo: Callable[[str], BuiltRepo],
) -> None:
    view = from_json(json.loads((GOLDEN_DIR / "worked-example" / "report.json").read_bytes()))
    assert view.risk is not None
    bound = replace(view, risk=replace(view.risk, lower_bound=True))
    line = markdown.render(bound).splitlines()[3]
    assert line.startswith("At least 3 modules depend on a changed file directly and at least 1")


def test_no_change_and_no_merge_base_print_no_reach_sentence(
    repo: Callable[[str], BuiltRepo],
) -> None:
    lines = markdown.render_report(_report(repo, "no-python-change")).splitlines()
    assert lines[3] == f"> {markdown.DISCLAIMER}"


def test_the_reasons_are_collapsed_and_the_statement_stays_visible(
    repo: Callable[[str], BuiltRepo],
) -> None:
    text = markdown.render_report(_report(repo, "worked-example"))
    assert "| Factor | Value | Weight | Points |\n|---|---:|---:|---:|\n" in text
    why = text.index("<summary>Why each factor scored</summary>")
    assert "- Hub position: <code>src/auth&#46;py</code> is imported by 3 modules" in text[why:]
    statement = text.index(f"> {SCORE_STATEMENT}")
    assert statement > text.index("</details>", why)  # outside any collapsed block


def test_the_graph_shows_only_edges_into_changed_files_with_their_basis(
    repo: Callable[[str], BuiltRepo],
) -> None:
    text = markdown.render_report(_report(repo, "worked-example"))
    graph = text[text.index("```mermaid") : text.index("```", text.index("```mermaid") + 3)]
    arrows = [line for line in graph.splitlines() if "->" in line]
    assert len(arrows) == 4 and all("|confirmed|" in line for line in arrows)
    assert "src/main.py" not in graph  # two hops away: in the lists and the explorer only
    assert '"src/notifications.py (deleted)"' in graph
    assert "<details open>\n<summary>Graph of the nearest dependents</summary>" in text


def test_a_graph_over_the_cap_or_cut_says_so(repo: Callable[[str], BuiltRepo]) -> None:
    report = _report(repo, "worked-example")
    small = markdown.render_report(report, CommentPolicy(mermaid_node_cap=2))
    assert "```mermaid" not in small
    assert "it has 5 files, over the limit of 2." in small
    view = from_json(json.loads((GOLDEN_DIR / "worked-example" / "report.json").read_bytes()))
    cut = markdown.render(replace(view, truncation=(("graph.edges", 9),)))
    assert "```mermaid" not in cut and "graph was cut to its size limit" in cut


def test_the_footer_links_commits_only_for_the_given_repository() -> None:
    view = from_json(json.loads((GOLDEN_DIR / "worked-example" / "report.json").read_bytes()))
    plain = markdown.render(view).rstrip().splitlines()[-1]
    assert f"base <code>{view.base[:7]}</code> · head <code>{view.head[:7]}</code>" in plain
    linked = markdown.render(view, repository="octo/demo").rstrip().splitlines()[-1]
    head = f"[<code>{view.head[:7]}</code>](https://github.com/octo/demo/commit/{view.head})"
    assert f"head {head}" in linked
    # The report's own repository field is never used for a link.
    assert "/commit/" not in markdown.render(replace(view, repository="octo/demo"))


@pytest.mark.parametrize("slug", ["octo/../x", "a/b)[x](y", "octo", "./x"])
def test_a_bad_repository_slug_is_refused(slug: str) -> None:
    view = from_json(json.loads((GOLDEN_DIR / "worked-example" / "report.json").read_bytes()))
    with pytest.raises(ValueError, match="slug"):
        markdown.render(view, repository=slug)
