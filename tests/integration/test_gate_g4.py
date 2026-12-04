"""Gate G4 (C6.G): the blast radius matches a brute-force oracle (TEST_STRATEGY §5,
docs/TEST_REPORT.md).

- On random directed graphs of up to 60 nodes (cycles, both bases, both kinds, type-checking
  reasons) and random origin sets, the traversal equals an oracle written separately as
  repeated relaxation over every edge until nothing changes: the affected set, every hop
  count, the basis of every why-path, the best basis over any path, the origins and both
  only-flags. Every why-path is a real path of exactly that length over followed edges.
- SPEC §5 F3's example and DATA_MODEL §11's worked example are reproduced exactly.
- The cycle fixture and a 5,000-node single cycle terminate.
- Every fixture whose catalogue entry predicts findings produces exactly those.
- No changed file (head or old path) appears in any affected or test-dependent list, in any
  catalogue fixture.
Timings are in docs/BENCHMARKS.md (tools/bench_blast.py).
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from prscope.analysis.blast_radius import dependents, direct, transitive
from prscope.model.basis import Basis, Reason
from prscope.model.changes import Role
from prscope.model.graph import DepGraph, Edge, NodeInfo
from prscope.model.impact import Affected, FindingCode
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind
from prscope.pipeline import AnalyzeRequest, analyze, blast_at
from prscope.reporting import report_json
from support.catalogue import CATALOGUE
from support.repo_builder import BuiltRepo

FOLLOW_SETS = ((Basis.CONFIRMED, Basis.CONDITIONAL), (Basis.CONFIRMED,))
REASONS = (Reason.TYPE_CHECKING, Reason.GUARDED, Reason.LOCAL, Reason.AMBIGUOUS)
TOP = Basis.CONFIRMED


# --- the oracle: repeated relaxation over every edge ---------------------------------------


def _relax_distance(edges: list[Edge], origins: set[RepoPath]) -> dict[RepoPath, int]:
    dist = dict.fromkeys(origins, 0)
    changed = True
    while changed:
        changed = False
        for e in edges:  # e.src imports e.dst: the importer is one hop further out
            if e.dst in dist and dist.get(e.src, 1 << 30) > dist[e.dst] + 1:
                dist[e.src] = dist[e.dst] + 1
                changed = True
    return dist


def _relax_widest(edges: list[Edge], origins: set[RepoPath]) -> dict[RepoPath, Basis]:
    """The best, over every path to an origin, of the path's weakest edge."""
    best = dict.fromkeys(origins, TOP)
    changed = True
    while changed:
        changed = False
        for e in edges:
            if e.dst in best and e.src not in origins:
                candidate = min(e.basis, best[e.dst])
                if candidate > best.get(e.src, Basis.NOT_ANALYSED):
                    best[e.src] = candidate
                    changed = True
    return best


def _relax_shortest_strength(
    edges: list[Edge], origins: set[RepoPath], dist: dict[RepoPath, int]
) -> dict[RepoPath, Basis]:
    """The best weakest edge among the shortest paths only."""
    strength = dict.fromkeys(origins, TOP)
    changed = True
    while changed:
        changed = False
        for e in edges:
            if e.src in origins or e.dst not in strength or e.src not in dist:
                continue
            if dist[e.src] == dist[e.dst] + 1:
                candidate = min(e.basis, strength[e.dst])
                if candidate > strength.get(e.src, Basis.NOT_ANALYSED):
                    strength[e.src] = candidate
                    changed = True
    return strength


def _relax_reach(edges: list[Edge], targets: set[RepoPath]) -> set[RepoPath]:
    reached = set(targets)
    changed = True
    while changed:
        changed = False
        for e in edges:
            if e.dst in reached and e.src not in reached:
                reached.add(e.src)
                changed = True
    return reached


def _oracle(
    graph: DepGraph, origins: set[RepoPath], follow: tuple[Basis, ...]
) -> dict[RepoPath, tuple[object, ...]]:
    edges = [e for _, out in graph.forward for e in out if e.basis in follow]
    dist = _relax_distance(edges, origins)
    widest = _relax_widest(edges, origins)
    shortest = _relax_shortest_strength(edges, origins, dist)
    by_import = _relax_reach([e for e in edges if e.kind is not EdgeKind.PACKAGE_INIT], origins)
    by_runtime = _relax_reach([e for e in edges if e.reasons != (Reason.TYPE_CHECKING,)], origins)
    reach = {o: _relax_reach(edges, {o}) for o in origins}
    return {
        node: (
            dist[node],
            shortest[node],
            widest[node],
            tuple(sorted(o for o in origins if node in reach[o])),
            node not in by_import,
            node not in by_runtime,
        )
        for node in dist
        if node not in origins
    }


@st.composite
def cases(draw: st.DrawFn) -> tuple[DepGraph, set[RepoPath], tuple[Basis, ...]]:
    n = draw(st.integers(2, 60))
    names = [RepoPath(f"m{i:02}.py") for i in range(n)]
    count = draw(st.integers(1, 4 * n))
    edges: dict[tuple[RepoPath, RepoPath, EdgeKind], Edge] = {}
    for _ in range(count):
        src, dst = draw(st.sampled_from(names)), draw(st.sampled_from(names))
        kind = draw(st.sampled_from(list(EdgeKind)))
        if src == dst:
            continue
        if draw(st.booleans()):
            edge = Edge(src, dst, kind, Basis.CONFIRMED, (), (1,))
        else:
            reasons = draw(st.lists(st.sampled_from(REASONS), min_size=1, max_size=2, unique=True))
            edge = Edge(src, dst, kind, Basis.CONDITIONAL, tuple(sorted(reasons)), (1,))
        edges[(src, dst, kind)] = edge
    if draw(st.booleans()) and n >= 3:  # always some long cycle on top of random ones
        ring = names[: draw(st.integers(3, n))]
        for a, b in zip(ring, ring[1:] + ring[:1], strict=True):
            edges.setdefault((a, b, EdgeKind.IMPORT), Edge(a, b, EdgeKind.IMPORT, TOP, (), (1,)))
    nodes = [NodeInfo(p, (), Role.SOURCE, False, "parsed") for p in names]
    origins = set(draw(st.lists(st.sampled_from(names), min_size=1, max_size=5)))
    return DepGraph.of(nodes, edges.values()), origins, draw(st.sampled_from(FOLLOW_SETS))


def _is_real_path(graph: DepGraph, found: Affected, follow: tuple[Basis, ...]) -> bool:
    if len(found.why) != found.hops + 1 or len(set(found.why)) != len(found.why):
        return False
    for edge, (a, b) in zip(
        found.why_edges, zip(found.why, found.why[1:], strict=False), strict=True
    ):
        if edge not in graph.edges_from(a) or edge.dst != b or edge.basis not in follow:
            return False
    return min(e.basis for e in found.why_edges) is found.why_basis


@given(cases())
def test_traversal_equals_the_relaxation_oracle(
    case: tuple[DepGraph, set[RepoPath], tuple[Basis, ...]],
) -> None:
    graph, origins, follow = case
    found = dependents(graph, origins, follow=follow)
    ours = {
        a.path: (
            a.hops,
            a.why_basis,
            a.basis,
            a.origins,
            a.package_init_only,
            a.type_checking_only,
        )
        for a in found
    }
    assert ours == _oracle(graph, origins, follow)
    assert all(_is_real_path(graph, a, follow) for a in found)
    assert all(a.why[-1] in origins and a.path not in origins for a in found)
    strongest = [a for a in found if a.strongest_why is not None]
    assert all(len(a.strongest_why or ()) > len(a.why) for a in strongest)


# --- fixed examples -------------------------------------------------------------------------


def test_spec_f3_example(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("chain")
    view = blast_at(built.path, built.base, built.head)
    assert [a.path.value for a in direct(view.affected)] == [
        "src/admin.py",
        "src/payments.py",
        "src/users.py",
    ]
    assert [a.path.value for a in transitive(view.affected)] == ["src/main.py"]
    assert "src/auth.py" not in {a.path.value for a in view.affected}


def test_data_model_worked_example(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("worked-example")
    report = json.loads(
        report_json.write(analyze(AnalyzeRequest(built.path, built.base, built.head)))
    )
    rows = [(a["path"], a["hops"], a["why"], a["basis"], a["origins"]) for a in report["affected"]]
    assert rows == [
        ("src/admin.py", 1, ["src/admin.py", "src/auth.py"], "confirmed",
         ["src/auth.py", "src/notifications.py"]),
        ("src/payments.py", 1, ["src/payments.py", "src/auth.py"], "confirmed", ["src/auth.py"]),
        ("src/users.py", 1, ["src/users.py", "src/auth.py"], "confirmed", ["src/auth.py"]),
        ("src/main.py", 2, ["src/main.py", "src/users.py", "src/auth.py"], "confirmed",
         ["src/auth.py"]),
    ]  # fmt: skip
    assert [(f["code"], f["subject"], f["evidence"]) for f in report["findings"]] == [
        (
            "import-no-longer-resolves",
            "src/admin.py",
            [["line", "2"], ["module", "notifications"], ["target", "src/notifications.py"]],
        )
    ]


def test_the_cycle_fixture_terminates(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("cycle")
    view = blast_at(built.path, built.base, built.head)
    assert [(a.path.value, a.hops) for a in view.affected] == [("src/b.py", 1), ("src/c.py", 1)]


def test_a_5000_node_single_cycle_terminates() -> None:
    n = 5_000
    names = [RepoPath(f"m{i:04}.py") for i in range(n)]
    nodes = [NodeInfo(p, (), Role.SOURCE, False, "parsed") for p in names]
    edges = [Edge(names[i], names[(i + 1) % n], EdgeKind.IMPORT, TOP, (), (1,)) for i in range(n)]
    found = dependents(DepGraph.of(nodes, edges), [names[0]])
    assert len(found) == n - 1
    assert found[0].path == names[-1] and found[0].hops == 1  # m4999 imports m0
    assert found[-1].path == names[1] and found[-1].hops == n - 1


# --- every fixture --------------------------------------------------------------------------


def _row(evidence: dict[str, str], subject: str) -> tuple[object, ...]:
    row: tuple[object, ...] = (
        subject,
        int(evidence["line"]),
        evidence["module"],
        evidence["target"],
    )
    return (*row, "roots_changed") if evidence.get("roots_changed") == "true" else row


PREDICTED = sorted(name for name, f in CATALOGUE.items() if "no_longer_resolves" in f.expected)


@pytest.mark.parametrize("name", PREDICTED)
def test_findings_are_exactly_the_catalogue_prediction(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    expected = CATALOGUE[name].expected
    gone = [
        _row(dict(f.evidence), f.subject.value)
        for f in view.findings
        if f.code is FindingCode.IMPORT_NO_LONGER_RESOLVES
    ]
    assert gone == expected["no_longer_resolves"]
    dropped = [
        (f.subject.value, dict(f.evidence)["module"], dict(f.evidence)["target"])
        for f in view.findings
        if f.code is FindingCode.IMPORT_DROPPED_IN_CHANGE
    ]
    assert dropped == expected.get("dropped", [])


def test_the_prediction_covers_deleted_renamed_and_updated_references() -> None:
    assert {
        "deleted-module",
        "deleted-module-symlink",
        "deleted-module-unused",
        "renamed-module",
        "renamed-module-updated",
        "renamed-module-same-name",
        "roots-moved",
    } <= set(PREDICTED)
    assert CATALOGUE["renamed-module-updated"].expected["no_longer_resolves"] == []


@pytest.mark.parametrize("name", sorted(CATALOGUE))
def test_no_changed_file_is_ever_listed_as_affected(
    repo: Callable[[str], BuiltRepo], name: str
) -> None:
    built = repo(name)
    view = blast_at(built.path, built.base, built.head)
    changed = {c.path for c in view.changes.files}
    changed |= {c.old_path for c in view.changes.files if c.old_path is not None}
    listed = {a.path for a in (*view.affected, *view.test_dependents)}
    assert not changed & listed
