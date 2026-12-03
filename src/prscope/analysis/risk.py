"""Potential change impact, part one: the six raw factor values and their inputs
(RISK_MODEL §2-§3, ADR-0009, ADR-0016). Every output calls it potential change impact (A15);
it is never a chance of a defect.

**Counting rules.** Counts are over source modules (`Role.SOURCE`): test and test-support
files are never source modules, dependents or importers for fan-in (A3). Followed edges are
`confirmed` and `conditional` (RISK_MODEL §5): a conditional dependent counts fully, and the
factor says how many of the counted ones are conditional. Dependents reached only through
type-checking edges are listed and never counted (ADR-0006).

- **direct_reach** `direct`: affected modules at one hop, not package-init-only, not
  type-checking-only. Inputs: the `conditional` among them, and the `package_init_only` and
  `type_checking_only` ones at one hop that are listed, not counted.
- **transitive_reach** `A`: affected modules at any hop, not type-checking-only. A
  package-init-only one counts when its package-init edges lead to code that runs: an
  actively changed `__init__.py`, or an affected `__init__` that imports changed code
  (ADR-0016); `through_package_init` says how many count only this way. Inputs: `N`
  (`population`) and `denominator` = max(N, reach_min_denominator).
- **hub_position** `below`: among the population's other modules, those whose fan-in is
  below the hub's. The hub is the changed source module with the highest fan-in (the
  number of distinct source modules with a followed `import` edge to it at head, edges
  whose only reason is type-checking excluded); a tie goes to the smallest path. Inputs:
  `fan_in`, `others` = max(1, N - 1), and `below` is never more than `others`. With no
  changed source module, or an empty population, every input is 0 or 1 and `below` is 0.
- **change_breadth** `|C|`: changed source modules, deleted, renamed and type-changed ones
  included, each once.
- **test_gap** `u`: live changed source modules no test file imports (ADR-0008, the test
  mapping's `no_importing_test`); a count, not a share, so that adding a tested module to
  the change never lowers it (RISK_MODEL §3.5, P3).
- **structural_flags**: the sum of the policy points of the flags present, raised only by
  changed source files and packaging files (P4).

Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Collection

from prscope.analysis.blast_radius import not_type_checking_only
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangeKind, Role
from prscope.model.graph import DepGraph, Edge
from prscope.model.impact import Affected, FindingCode
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_BLAST, DEFAULT_RISK, BlastPolicy, RiskPolicy
from prscope.model.resolution import EdgeKind
from prscope.model.risk import FactorId, Flag, RawFactor, RawFactors, RiskInputs

_INIT = "__init__.py"
_GONE = (ChangeKind.DELETED, ChangeKind.TYPE_CHANGED)


def _factor(
    factor: FactorId, raw: int, inputs: dict[str, int], subjects: tuple[str, ...] = ()
) -> RawFactor:
    return RawFactor(factor, raw, tuple(sorted(inputs.items())), subjects)


def _counted(edge: Edge, policy: BlastPolicy) -> bool:
    return edge.basis in policy.follow_bases and not_type_checking_only(edge)


def _run_changed_code(
    graph: DepGraph,
    inputs: RiskInputs,
    policy: BlastPolicy,
) -> frozenset[RepoPath]:
    """Files whose import runs changed code: reverse reach from the origins over counted
    edges, where a package-init edge is crossed only into an actively changed `__init__`
    or an affected module that is not package-init-only (ADR-0016)."""
    executes = {
        *inputs.active_inits,
        *(
            a.path
            for a in inputs.radius.affected
            if not a.package_init_only and not a.type_checking_only
        ),
    }
    seen = {*inputs.radius.origins, *executes}
    work = list(seen)
    while work:
        node = work.pop()
        for edge in graph.edges_to(node):
            if not _counted(edge, policy) or edge.src in seen:
                continue
            if edge.kind is EdgeKind.PACKAGE_INIT and node not in executes:
                continue
            seen.add(edge.src)
            work.append(edge.src)
    return frozenset(seen)


def _reach(
    graph: DepGraph, inputs: RiskInputs, policy: RiskPolicy, blast: BlastPolicy
) -> tuple[RawFactor, RawFactor]:
    affected: tuple[Affected, ...] = inputs.radius.affected
    near = [a for a in affected if a.hops == 1 and not a.type_checking_only]
    direct = [a for a in near if not a.package_init_only]
    runs = _run_changed_code(graph, inputs, blast)
    counted = [
        a
        for a in affected
        if not a.type_checking_only and (not a.package_init_only or a.path in runs)
    ]
    counted_paths = {a.path for a in counted}
    n = len(inputs.population)
    direct_factor = _factor(
        FactorId.DIRECT_REACH,
        len(direct),
        {
            "direct": len(direct),
            "conditional": sum(1 for a in direct if a.basis is Basis.CONDITIONAL),
            "package_init_only": sum(1 for a in near if a.package_init_only),
            "type_checking_only": sum(1 for a in affected if a.hops == 1 and a.type_checking_only),
        },
    )
    reach_factor = _factor(
        FactorId.TRANSITIVE_REACH,
        len(counted),
        {
            "affected": len(counted),
            "population": n,
            "denominator": max(n, policy.reach_min_denominator),
            "through_package_init": sum(1 for a in counted if a.package_init_only),
            "package_init_only": sum(
                1 for a in affected if a.package_init_only and a.path not in counted_paths
            ),
            "type_checking_only": sum(1 for a in affected if a.type_checking_only),
        },
    )
    return direct_factor, reach_factor


def _fan_in(
    graph: DepGraph, path: RepoPath, roles: dict[RepoPath, Role], blast: BlastPolicy
) -> int:
    return len(
        {
            e.src
            for e in graph.edges_to(path)
            if e.kind is EdgeKind.IMPORT and _counted(e, blast) and roles.get(e.src) is Role.SOURCE
        }
    )


def _hub(
    graph: DepGraph,
    inputs: RiskInputs,
    changed: list[RepoPath],
    roles: dict[RepoPath, Role],
    blast: BlastPolicy,
) -> RawFactor:
    n = len(inputs.population)
    others = max(1, n - 1)
    if not changed:
        inputs_ = {"below": 0, "fan_in": 0, "others": others, "population": n}
        return _factor(FactorId.HUB_POSITION, 0, inputs_)
    fan = {path: _fan_in(graph, path, roles, blast) for path in changed}
    hub = min(changed, key=lambda path: (-fan[path], path))
    top = fan[hub]
    below = sum(
        1 for path in inputs.population if path != hub and _fan_in(graph, path, roles, blast) < top
    )
    below = min(below, others)
    inputs_ = {"below": below, "fan_in": top, "others": others, "population": n}
    return _factor(FactorId.HUB_POSITION, below, inputs_, (hub.value,))


def _flags(
    graph: DepGraph,
    inputs: RiskInputs,
    sources: Collection[RepoPath],
    live: Collection[RepoPath],
    roles: dict[RepoPath, Role],
    policy: RiskPolicy,
) -> RawFactor:
    present: set[Flag] = set()
    codes = {(f.code, f.subject) for f in inputs.findings}
    if any(code is FindingCode.IMPORT_NO_LONGER_RESOLVES for code, _ in codes):
        present.add(Flag.IMPORT_NO_LONGER_RESOLVES)
    if any(code is FindingCode.PACKAGING_CHANGED for code, _ in codes):
        present.add(Flag.PACKAGING_CHANGED)
    if any(c is FindingCode.PARSE_FAILED_IN_CHANGE and s in sources for c, s in codes):
        present.add(Flag.PARSE_FAILED_IN_CHANGE)
    literal = any(
        Reason.DYNAMIC_LITERAL in e.reasons for path in live for e in graph.edges_from(path)
    )
    if literal or any(c is FindingCode.DYNAMIC_IMPORT_IN_CHANGE and s in sources for c, s in codes):
        present.add(Flag.DYNAMIC_IMPORT_IN_CHANGE)
    inits = [p for p in sources if p.value.rsplit(SEPARATOR, 1)[-1] == _INIT]
    imported = [p for p in inits if any(roles.get(s) is Role.SOURCE for s in graph.importers_of(p))]
    if any(p in inputs.active_inits for p in imported):
        present.add(Flag.INIT_CHANGED_ACTIVE)
    elif imported:
        present.add(Flag.INIT_CHANGED_WITH_DEPENDENTS)
    ordered = [flag for flag in Flag if flag in present]
    points = {flag.value: policy.points_for(flag.value) for flag in ordered}
    return _factor(
        FactorId.STRUCTURAL_FLAGS,
        sum(points.values()),
        points,
        tuple(flag.value for flag in ordered),
    )


def measure(
    inputs: RiskInputs,
    graph: DepGraph,
    policy: RiskPolicy = DEFAULT_RISK,
    blast: BlastPolicy = DEFAULT_BLAST,
) -> RawFactors:
    """The six raw values, each with the counts it was computed from (RISK_MODEL §3)."""
    roles = {node.path: node.role for node in graph.nodes}
    changed = [c for c in inputs.files if c.is_python and c.role is Role.SOURCE]
    live = sorted(c.path for c in changed if c.kind not in _GONE and c.path.value.endswith(".py"))
    sources = sorted({c.path for c in changed})
    direct, reach = _reach(graph, inputs, policy, blast)
    untested = [u.path.value for u in inputs.tests.no_importing_test]
    factors = (
        direct,
        reach,
        _hub(graph, inputs, sources, roles, blast),
        _factor(
            FactorId.CHANGE_BREADTH,
            len(changed),
            {
                "changed": len(changed),
                "deleted": sum(1 for c in changed if c.kind in _GONE),
                "renamed": sum(1 for c in changed if c.kind is ChangeKind.RENAMED),
            },
        ),
        _factor(
            FactorId.TEST_GAP,
            len(untested),
            {"live": len(live), "untested": len(untested)},
            tuple(untested),
        ),
        _flags(graph, inputs, sources, live, roles, policy),
    )
    return RawFactors(factors, source_changed=bool(changed))
