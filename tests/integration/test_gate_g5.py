"""Gate G5 (C7.G): the score is bounded, monotone, deterministic and explainable
(TEST_STRATEGY §5, docs/TEST_REPORT.md).

- On generated repositories, adding one importer of a changed module never lowers the
  reported score.
- Every catalogue fixture analysed twice under one hash seed, and once under another,
  gives byte-identical report.json.
- No string in src/ that can reach a report uses forbidden wording, and no rendered output
  of any fixture does; "potential change impact" appears wherever the score does.
- SPEC §5 F4: every test entry shows its relation and basis, and every test list says what
  "related" means.
The score properties are in tests/property/test_score.py; RISK_MODEL §9's examples in
tests/unit/analysis/test_score.py and test_risk.py; the config-changed fixture in
tests/integration/test_config_fixtures.py.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from prscope.pipeline import AnalyzeRequest, analyze, risk_at
from prscope.reporting import explain_risk, markdown, report_json
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo, Fixture, Modify, build

SRC = Path(__file__).resolve().parents[2] / "src" / "prscope"
FORBIDDEN = re.compile(r"will break|broken by|\bbugs?\b|probab|safe to merge|covered by", re.I)
TIMEOUT_SECONDS = 300


# --- end-to-end monotonicity ----------------------------------------------------------------


@st.composite
def repositories(draw: st.DrawFn) -> tuple[dict[bytes, bytes], int, list[int], int]:
    """(base tree, the changed-module target, changed modules, a new importer of target)."""
    n = draw(st.integers(3, 9))
    imports = [draw(st.sets(st.sampled_from([j for j in range(n) if j != i]), max_size=3))
               for i in range(n)]  # fmt: skip
    changed = sorted(draw(st.sets(st.integers(0, n - 1), min_size=1, max_size=3)))
    target = draw(st.sampled_from(changed))
    candidates = [i for i in range(n) if i not in changed and target not in imports[i]]
    importer = draw(st.sampled_from(candidates)) if candidates else -1
    tested = draw(st.sets(st.integers(0, n - 1), max_size=2))
    base: dict[bytes, bytes] = {b"app/__init__.py": b""}
    for i in range(n):
        body = "".join(f"from app import m{j}\n" for j in sorted(imports[i]))
        base[f"app/m{i}.py".encode()] = body.encode()
    for i in sorted(tested):
        base[f"tests/test_m{i}.py".encode()] = f"from app import m{i}\n".encode()
    return base, target, changed, importer


def _score(base: dict[bytes, bytes], changed: list[int], root: Path) -> int:
    head = [Modify(f"app/m{i}.py".encode(), base[f"app/m{i}.py".encode()] + b"x = 1\n")
            for i in changed]  # fmt: skip
    built = build(Fixture("generated", dict(sorted(base.items())), head), root)
    report = analyze(AnalyzeRequest(built.path, built.base, built.head))
    assert report.risk is not None
    return report.risk.score


# Each example builds two git repositories, so the count is fixed below the profile's.
@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(repositories())
def test_adding_an_importer_of_a_changed_module_never_lowers_the_score(
    tmp_path_factory: pytest.TempPathFactory,
    generated: tuple[dict[bytes, bytes], int, list[int], int],
) -> None:
    base, target, changed, importer = generated
    assume(importer >= 0)
    before = _score(base, changed, tmp_path_factory.mktemp("before") / "build")
    path = f"app/m{importer}.py".encode()
    grown = {**base, path: base[path] + f"from app import m{target}\n".encode()}
    after = _score(grown, changed, tmp_path_factory.mktemp("after") / "build")
    assert after >= before


# --- determinism across runs and hash seeds -------------------------------------------------

DRIVER = """
import os, sys
from pathlib import Path
from prscope.git import runner
from prscope.pipeline import AnalyzeRequest, analyze
from prscope.reporting import report_json
runner.set_host(runner.Host.from_environment(os.environ))
out = Path(sys.argv[1])
for index, (repo, base, head) in enumerate(zip(*[iter(sys.argv[2:])] * 3)):
    report = analyze(AnalyzeRequest(Path(repo), base, head))
    (out / f"{index:02d}.json").write_bytes(report_json.write(report))
"""


def _run_all(out: Path, seed: str, built: list[BuiltRepo]) -> dict[str, bytes]:
    out.mkdir()
    env = {**os.environ, "PYTHONHASHSEED": seed}
    args = [str(part) for b in built for part in (b.path, b.base, b.head)]
    # -P, not -I: -I implies -E, which would ignore PYTHONHASHSEED.
    done = subprocess.run(
        [sys.executable, "-P", "-c", DRIVER, str(out), *args],
        cwd=out,
        env=env,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return {p.name: p.read_bytes() for p in sorted(out.iterdir())}


def test_every_fixture_gives_byte_identical_reports_across_runs_and_hash_seeds(
    repo: Callable[[str], BuiltRepo], tmp_path: Path
) -> None:
    names = sorted(CATALOGUE)
    built = [repo(name) for name in names]
    first = _run_all(tmp_path / "a", "0", built)
    second = _run_all(tmp_path / "b", "0", built)
    other = _run_all(tmp_path / "c", "2718281828", built)
    assert len(first) == len(names)
    assert first == second
    assert first == other


# --- wording ----------------------------------------------------------------------------------


def _report_strings() -> list[tuple[str, int, str]]:
    """Every string constant in src/prscope, docstrings excepted (they never reach output)."""
    found = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
        }
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings):  # fmt: skip
                found.append((path.relative_to(SRC).as_posix(), node.lineno, node.value))
    return found


def test_the_scan_sees_the_templates() -> None:
    strings = {value for _, _, value in _report_strings()}
    assert markdown.RELATED_MEANS in strings or any("Related means" in s for s in strings)
    assert any("Potential change impact" in s for s in strings)


def test_no_string_in_src_uses_forbidden_wording() -> None:
    hits = [(path, line, value) for path, line, value in _report_strings()
            if FORBIDDEN.search(value)]  # fmt: skip
    assert hits == []


def _outputs(built: BuiltRepo) -> tuple[str, str, str]:
    request = AnalyzeRequest(built.path, built.base, built.head)
    report = analyze(request)
    view = risk_at(request)
    refs = (built.base, built.head, view.changes.merge_base.hex)
    ladder = explain_risk.render_text(
        view.risk, view.config.source, view.roots, refs, view.config.risk
    )
    return report_json.write(report).decode(), markdown.render_report(report), ladder


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_rendered_outputs_use_no_forbidden_wording_and_name_the_score(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    report_json, comment, ladder = _outputs(repo(name))
    for text in (report_json, comment, ladder):
        assert not FORBIDDEN.search(text), name
    for text in (comment, ladder):
        for line in text.splitlines():
            if re.search(r"\(\d{1,3}/100\)", line):
                assert "Potential change impact" in line, (name, line)
    assert "Potential change impact" in comment
    assert ladder.startswith("Potential change impact: ")


# --- SPEC §5 F4: relation and basis on every test entry -------------------------------------

BASES = ("confirmed", "conditional", "heuristic", "not-analysed")


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_every_test_entry_shows_its_relation_and_basis(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    built = repo(name)
    report = analyze(AnalyzeRequest(built.path, built.base, built.head))
    data = json.loads(report_json.write(report))
    for entry in data["tests"]:
        assert entry["relation"] and entry["basis"] in BASES, (name, entry)
    comment = markdown.render_report(report)
    if "### Related tests" not in comment:
        return
    section = re.split(r"\n#{2,3} ", comment.split("### Related tests", 1)[1], maxsplit=1)[0]
    assert markdown.RELATED_MEANS in section, name
    # The test entries; the untested list after them names modules, not relations.
    entries = section.split("#### Changed modules no test imports", 1)[0]
    basis = r"(confirmed|conditional|heuristic \((naming|directory)\)|not analysed)$"
    for line in entries.splitlines():
        if line.startswith("- "):
            assert re.search(basis, line), line


COVERS = re.compile(r"\bcover(s|ed|age)?\b|\bexercis(e|es|ed|ing)\b", re.I)


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_rendered_outputs_never_say_covers_or_exercises(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    """SPEC §11 case 15: a related test is never said to cover or exercise the change. The
    one allowed use is the negative definition every test list carries (RELATED_MEANS)."""
    for text in _outputs(repo(name)):
        assert not COVERS.search(text.replace(markdown.RELATED_MEANS, "")), name
