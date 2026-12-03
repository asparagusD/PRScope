"""Impact records: what the change potentially reaches (DATA_MODEL §6, SPEC §5 F3, ADR-0006).

A path is as strong as its weakest edge, and nothing raises a basis (honest-impact 3).
``why`` is one shortest path; ``basis`` is the best basis over every followed path, so when a
longer path is stronger than ``why``, ``strongest_why`` shows it ("confirmed at 3 hops,
conditional at 1"). ``package_init_only`` and ``type_checking_only`` say that every followed
path uses a package-init edge, or an edge whose only reason is type-checking (ADR-0005,
ADR-0006); such dependents are listed and not scored (ADR-0009).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from prscope.model.basis import Basis
from prscope.model.changes import ChangedFile
from prscope.model.diagnostics import Diagnostic
from prscope.model.graph import Edge
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind


def _ends(path: tuple[RepoPath, ...], start: RepoPath, origins: tuple[RepoPath, ...]) -> bool:
    return len(path) >= 2 and path[0] == start and path[-1] in origins


@dataclass(frozen=True, slots=True)
class Affected:
    """A module that depends on a changed file, directly (hops 1) or through others.

    The checks here are constant-time in the path length: a chain of n modules has n paths
    of up to n steps, and checking every step of every record would make a deep graph
    quadratic. That each path is a real, simple path of followed edges whose weakest edge
    is ``why_basis`` is proved by the traversal oracles (tests/property/test_traversal.py,
    tests/integration/test_gate_g4.py), which check every step.
    """

    path: RepoPath
    hops: int  # >= 1; the fewest followed imports from here to any changed file
    why: tuple[RepoPath, ...]  # why[0] == path ... why[-1] == a changed file; hops + 1 long
    why_edges: tuple[Edge, ...]  # why_edges[i] is why[i] -> why[i + 1]; hops long
    why_basis: Basis  # the weakest edge on why (honest-impact 3)
    basis: Basis  # best path basis: max over followed paths of each path's weakest edge
    strongest_why: tuple[RepoPath, ...] | None  # set exactly when basis > why_basis
    origins: tuple[RepoPath, ...]  # every changed file reachable from here, sorted, unique
    package_init_only: bool  # every followed path uses a package-init edge
    type_checking_only: bool  # every followed path uses an edge whose only reason is that

    def __post_init__(self) -> None:
        if self.hops < 1:
            raise ValueError("hops start at 1: a changed file is never affected")
        if not self.origins or list(self.origins) != sorted(set(self.origins)):
            raise ValueError("origins are non-empty, sorted and unique")
        if self.path in self.origins:
            raise ValueError("origins never include the module itself")
        if len(self.why) != self.hops + 1 or not _ends(self.why, self.path, self.origins):
            raise ValueError("why runs from the module to one of the origins in hops steps")
        if (
            len(self.why_edges) != self.hops
            or self.why_edges[0].src != self.path
            or self.why_edges[-1].dst != self.why[-1]
        ):
            raise ValueError("why_edges run along why, one per step")
        if self.basis < self.why_basis:
            raise ValueError("basis is the best path's, never weaker than why's")
        stronger = self.basis > self.why_basis
        if stronger != (self.strongest_why is not None) or (
            self.strongest_why is not None
            and (
                len(self.strongest_why) <= len(self.why)
                or not _ends(self.strongest_why, self.path, self.origins)
            )
        ):
            raise ValueError("strongest_why is a longer path, given exactly when it is stronger")

    @property
    def limiting_edge(self) -> Edge | None:
        """The first edge on ``why`` that makes it weaker than confirmed, for example a
        type-checking import at users.py:4; None when ``why`` is confirmed."""
        weakest = self.why_basis
        if weakest is Basis.CONFIRMED:
            return None
        return next(edge for edge in self.why_edges if edge.basis is weakest)

    @property
    def why_notes(self) -> tuple[str, ...]:
        """Sorted, unique notes on ``why``: each conditional reason and ``package-init`` when
        it runs through a package ``__init__`` edge. Renderers own the wording."""
        notes = {reason.value for edge in self.why_edges for reason in edge.reasons}
        notes |= {e.kind.value for e in self.why_edges if e.kind is EdgeKind.PACKAGE_INIT}
        return tuple(sorted(notes))

    @property
    def sort_key(self) -> tuple[int, RepoPath]:
        """SPEC §5 F3: by distance, then path."""
        return (self.hops, self.path)


class Relation(StrEnum):
    """How a test file is related to the change (SPEC §5 F4, A12, ADR-0008). "Related" never
    means that the test exercises the changed code."""

    IMPORTS_CHANGED = "imports-changed"  # depends on a changed module in one import
    IMPORTS_AFFECTED = "imports-affected"  # depends on it through other modules
    NAME_MATCH = "name-match"  # heuristic: file name only (C7.2)
    # A changed conftest.py is one collapsed `ConftestScope` entry, not a relation per test.


# Strongest first: the two import relations come from the graph, the rest are heuristics.
RELATION_RANK = {relation: rank for rank, relation in enumerate(Relation)}
_IMPORT_RELATIONS = (Relation.IMPORTS_CHANGED, Relation.IMPORTS_AFFECTED)


@dataclass(frozen=True, slots=True)
class TestImpact:
    """One relation between a test file and the change (DATA_MODEL §6).

    For the import relations, ``hops``, ``why`` and ``basis`` are the test file's own
    blast-radius record: ``why`` is a shortest path from the test to ``subject``, a changed
    file, and ``via`` is the next node on it when there are two hops or more (SPEC §5 F4
    "depends on X via Y"). The heuristic relations carry basis ``heuristic``, no path and
    no hops, and are never traversed (honest-impact 4).
    """

    __test__ = False  # not a pytest test class

    path: RepoPath  # the test file
    relation: Relation
    basis: Basis
    subject: RepoPath  # the changed module, or for heuristics the matched module or conftest
    via: RepoPath | None
    hops: int | None
    why: tuple[RepoPath, ...]

    def __post_init__(self) -> None:
        if self.relation in _IMPORT_RELATIONS:
            if self.basis not in (Basis.CONFIRMED, Basis.CONDITIONAL):
                raise ValueError("an import relation's basis is a followed graph basis")
            if self.hops is None or len(self.why) != self.hops + 1:
                raise ValueError("an import relation has hops and a why of hops + 1 nodes")
            if self.why[0] != self.path or self.why[-1] != self.subject:
                raise ValueError("why runs from the test file to the subject")
            closest = Relation.IMPORTS_CHANGED if self.hops == 1 else Relation.IMPORTS_AFFECTED
            if self.relation is not closest:
                raise ValueError("imports-changed is exactly one hop, imports-affected more")
            if self.via != (self.why[1] if self.hops >= 2 else None):
                raise ValueError("via is the next node on why, given from two hops")
        elif (self.basis, self.via, self.hops, self.why) != (Basis.HEURISTIC, None, None, ()):
            raise ValueError("a heuristic relation has basis heuristic and no path")

    @property
    def sort_key(self) -> tuple[RepoPath, int, RepoPath]:
        """DATA_MODEL §6: by test path, then relation (strongest first), then subject."""
        return (self.path, RELATION_RANK[self.relation], self.subject)


def _sorted_unique(paths: tuple[RepoPath, ...]) -> bool:
    return list(paths) == sorted(set(paths))


@dataclass(frozen=True, slots=True)
class AmbiguousNameMatch:
    """Test files whose names match a changed module, none of which can be told apart:
    several candidates, or one for a stem other modules of the project share (ADR-0008).
    Listed as one entry; no relation is claimed for any of them."""

    subject: RepoPath
    candidates: tuple[RepoPath, ...]  # sorted

    def __post_init__(self) -> None:
        if not self.candidates or not _sorted_unique(self.candidates):
            raise ValueError("candidates are non-empty, sorted and unique")


@dataclass(frozen=True, slots=True)
class ConftestScope:
    """A changed conftest.py and the test files in its directory subtree, the scope pytest
    gives its fixtures and hooks (A12). Heuristic: fixture use is not read."""

    conftest: RepoPath
    directory: str  # the conftest's directory, "" at the repository root
    tests: tuple[RepoPath, ...]  # sorted, the first max_conftest_tests
    count: int  # every test file in the subtree, before the cap

    def __post_init__(self) -> None:
        if not _sorted_unique(self.tests) or self.count < len(self.tests):
            raise ValueError("tests are sorted and unique, and count is never smaller")


@dataclass(frozen=True, slots=True)
class Unmapped:
    """A live changed source module no test file imports (ADR-0008 `no_importing_test`), with
    the test files whose names match it shown beside it. A name match never maps it."""

    path: RepoPath
    name_matches: tuple[RepoPath, ...]  # sorted; unambiguous or ambiguous candidates


@dataclass(frozen=True, slots=True)
class TestMapping:
    """Which tests are related to the change, and which changed modules have none (C7.2)."""

    __test__ = False  # not a pytest test class

    relations: tuple[TestImpact, ...]  # import relations and unambiguous name matches
    ambiguous: tuple[AmbiguousNameMatch, ...]  # by subject
    conftest: tuple[ConftestScope, ...]  # by conftest path
    no_importing_test: tuple[Unmapped, ...]  # by path: the test-gap input
    no_related_test: tuple[RepoPath, ...]  # changed and affected, no relation of any kind
    diagnostics: tuple[Diagnostic, ...]  # name-match-ambiguous, limit-hit; sorted


EMPTY_TEST_MAPPING = TestMapping((), (), (), (), (), ())


class FindingCode(StrEnum):
    """A fact about the change, never about the analysis (DATA_MODEL §6)."""

    IMPORT_NO_LONGER_RESOLVES = "import-no-longer-resolves"
    IMPORT_DROPPED_IN_CHANGE = "import-dropped-in-change"
    CONFIG_CHANGED_IN_PR = "config-changed-in-pr"
    INIT_CHANGED = "init-changed"
    PACKAGING_CHANGED = "packaging-changed"
    PARSE_FAILED_IN_CHANGE = "parse-failed-in-change"
    DYNAMIC_IMPORT_IN_CHANGE = "dynamic-import-in-change"


# The fixed evidence vocabulary (DATA_MODEL §6). `module`, `package` and `target` hold names
# and paths, capped by max_path_length; every other value is a fixed word or an integer, at
# most 64 code points.
EVIDENCE_KEYS = frozenset(
    {
        "dependents",
        "diagnostic",
        "file",
        "keys",
        "line",
        "module",
        "package",
        "package_init_only",
        "roots_changed",
        "sites",
        "target",
    }
)
_PATH_VALUED = frozenset({"module", "package", "target"})
_SHORT_VALUE = 64


@dataclass(frozen=True, slots=True)
class Finding:
    """One reportable fact about the change, with its evidence. Renderers own the words."""

    code: FindingCode
    severity: Literal["info", "notice"]
    subject: RepoPath
    evidence: tuple[tuple[str, str], ...]  # sorted by key, unique keys

    def __post_init__(self) -> None:
        keys = [key for key, _ in self.evidence]
        if keys != sorted(set(keys)):
            raise ValueError("evidence keys are sorted and unique")
        if not set(keys) <= EVIDENCE_KEYS:
            raise ValueError("evidence keys come from the fixed vocabulary")
        if any(k not in _PATH_VALUED and len(v) > _SHORT_VALUE for k, v in self.evidence):
            raise ValueError("evidence values other than names and paths are at most 64")

    @property
    def sort_key(self) -> tuple[str, RepoPath, tuple[tuple[str, str], ...]]:
        """DATA_MODEL §6: by (code, subject), then evidence, which makes the order total."""
        return (self.code.value, self.subject, self.evidence)


@dataclass(frozen=True, slots=True)
class ChangedDependency:
    """A changed file that depends on other changed files. It is never affected (SPEC §5
    F3), so the dependence is noted on the changed file, once."""

    path: RepoPath
    depends_on: tuple[RepoPath, ...]  # the other changed files it reaches; sorted, unique

    def __post_init__(self) -> None:
        if not self.depends_on or list(self.depends_on) != sorted(set(self.depends_on)):
            raise ValueError("depends_on is non-empty, sorted and unique")
        if self.path in self.depends_on:
            raise ValueError("a changed file does not depend on itself here")


@dataclass(frozen=True, slots=True)
class BlastRadius:
    """What the change set potentially reaches (SPEC §5 F3, A3)."""

    origins: tuple[RepoPath, ...]  # sorted: changed Python files and ghosts of removed ones
    affected: tuple[Affected, ...]  # source modules only, never a changed file; (hops, path)
    test_dependents: tuple[Affected, ...]  # test and test-support files, for C7; same order
    changed: tuple[ChangedDependency, ...]  # by path


@dataclass(frozen=True, slots=True)
class WhyAnswer:
    """Why one file is, or is not, in the blast radius (``prscope why``, C6.5)."""

    path: RepoPath
    verdict: Literal["affected", "test", "changed", "not-reached"]
    affected: Affected | None  # for "affected" and "test"
    changed: tuple[ChangedFile, ...]  # the change set, to name each origin's kind
    depends_on: tuple[RepoPath, ...]  # "changed": the other changed files it reaches
    # "not-reached": no import path, a path only over edges not followed, or no imports known
    reason: Literal["no-path", "not-followed", "not-analysed"] | None
    detail: str | None  # the bases not followed, or the diagnostic code; fixed vocabulary

    def __post_init__(self) -> None:
        if (self.affected is not None) != (self.verdict in ("affected", "test")):
            raise ValueError("affected is given exactly for an affected or test verdict")
        if (self.reason is not None) != (self.verdict == "not-reached"):
            raise ValueError("reason is given exactly for a not-reached verdict")
