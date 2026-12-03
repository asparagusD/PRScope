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

**Part two: the score (C7.4).** Each factor's value in [0, 1] is an exact fraction
``num/den``, and its points are ``weight * num // den``: rounded once, down, so the six
points sum exactly to the pre-floor score and every point traces to one factor (P5). There
is no float and no ``math.log``: log steps are ``int.bit_length``. The applied floors raise
the score to their minimum, the result is clamped to 0..100, and the policy's fixed
thresholds give the level. A change set with no Python source module scores 0, low, with
every factor kept at 0 and no floor applied (P7).

- ``direct_reach``: ``bitlen(min(direct, sat)) / bitlen(sat)``.
- ``transitive_reach``: ``min(100 * A, pct * D) / (pct * D)``, D = max(N, min_den).
- ``hub_position``: ``below / max(1, N - 1)``.
- ``change_breadth``: ``bitlen(min(|C|, sat)) / bitlen(sat)``.
- ``test_gap``: ``min(u, sat) / sat``.
- ``structural_flags``: ``min(flag_saturation, points) / flag_saturation``.

Floors (RISK_MODEL §4): ``import-no-longer-resolves`` when such a finding exists that the
PR's own roots change did not cause; ``analysis-truncated`` when a limit dropped or skipped
nodes from the analysis (``too-many-files``, or the parse budget's ``limit-hit``) or a
changed file lies under a strongly matched ``possibly-internal`` directory (ADR-0015,
ADR-0026). Report-list caps do not count: the score reads the uncapped counts.

Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Collection

from prscope.analysis.blast_radius import not_type_checking_only
from prscope.model.basis import Basis, Reason
from prscope.model.changes import ChangedFile, ChangeKind, Role
from prscope.model.diagnostics import Code
from prscope.model.graph import DepGraph, Edge
from prscope.model.impact import Affected, FindingCode
from prscope.model.paths import SEPARATOR, RepoPath
from prscope.model.policy import DEFAULT_BLAST, DEFAULT_RISK, BlastPolicy, RiskPolicy
from prscope.model.resolution import EdgeKind
from prscope.model.risk import (
    FactorId,
    Flag,
    Floor,
    FloorId,
    Level,
    RawFactor,
    RawFactors,
    Risk,
    RiskFactor,
    RiskInputs,
)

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
        inputs_ = {"also_changed": 0, "below": 0, "fan_in": 0, "others": others, "population": n}
        return _factor(FactorId.HUB_POSITION, 0, inputs_)
    fan = {path: _fan_in(graph, path, roles, blast) for path in changed}
    hub = min(changed, key=lambda path: (-fan[path], path))
    top = fan[hub]
    # ADR-0027: the hub stands for the change, so the other changed modules count below it
    # (P3: an importer of one of them never lowers the score); a hub nobody imports ranks 0.
    rest = set(changed) - {hub} if top > 0 else set()
    fewer = also_changed = 0
    for path in inputs.population:
        if path == hub:
            continue
        if _fan_in(graph, path, roles, blast) < top:
            fewer += 1
        elif path in rest:
            also_changed += 1
    below = min(fewer + also_changed, others)
    inputs_ = {
        "also_changed": also_changed,
        "below": below,
        "fan_in": top,
        "others": others,
        "population": n,
    }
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
    return RawFactors(
        factors, source_changed=bool(changed), floor_conditions=_floors(inputs, changed)
    )


# Limits that drop or skip nodes from the analysis (RISK_MODEL §4). `limit-hit` details
# other than the parse budget cap report lists or test listings, not the analysis.
_TRUNCATING_LIMIT_DETAILS = frozenset({"max_total_parse_bytes"})


def _floors(inputs: RiskInputs, changed: list[ChangedFile]) -> tuple[FloorId, ...]:
    found: set[FloorId] = set()
    for finding in inputs.findings:
        caused_by_roots = ("roots_changed", "true") in finding.evidence
        if finding.code is FindingCode.IMPORT_NO_LONGER_RESOLVES and not caused_by_roots:
            found.add(FloorId.IMPORT_NO_LONGER_RESOLVES)
    for note in inputs.diagnostics:
        if note.code is Code.TOO_MANY_FILES or (
            note.code is Code.LIMIT_HIT and note.detail in _TRUNCATING_LIMIT_DETAILS
        ):
            found.add(FloorId.ANALYSIS_TRUNCATED)
    paths = [p.value for c in changed for p in (c.path, c.old_path) if p is not None]
    if any(
        path.startswith(f"{directory}{SEPARATOR}")
        for directory in inputs.strong_directories
        for path in paths
    ):
        found.add(FloorId.ANALYSIS_TRUNCATED)
    return tuple(sorted(found))


def _ceil_div(num: int, den: int) -> int:
    return -(-num // den)


def _fraction(raw: RawFactor, policy: RiskPolicy) -> tuple[int, int, int]:
    """(num, den, saturation) of one factor: its value in [0, 1] as an exact fraction,
    and the raw value at which it reaches 1 (RISK_MODEL §3)."""
    inputs = dict(raw.inputs)
    if raw.id is FactorId.DIRECT_REACH:
        sat = policy.direct_saturation
        return min(raw.raw, sat).bit_length(), sat.bit_length(), sat
    if raw.id is FactorId.TRANSITIVE_REACH:
        cap = policy.reach_saturation_percent * inputs["denominator"]
        return min(100 * raw.raw, cap), cap, _ceil_div(cap, 100)
    if raw.id is FactorId.HUB_POSITION:
        others = inputs["others"]
        return min(raw.raw, others), others, others
    if raw.id is FactorId.CHANGE_BREADTH:
        sat = policy.breadth_saturation
        return min(raw.raw, sat).bit_length(), sat.bit_length(), sat
    if raw.id is FactorId.TEST_GAP:
        sat = policy.test_gap_saturation
        return min(raw.raw, sat), sat, sat
    sat = policy.flag_saturation
    return min(raw.raw, sat), sat, sat


def band(value: int, policy: RiskPolicy = DEFAULT_RISK) -> Level:
    """SPEC §5 F5's fixed levels: low below medium_at, high from high_at."""
    if value >= policy.high_at:
        return "high"
    return "medium" if value >= policy.medium_at else "low"


def score(raw: RawFactors, policy: RiskPolicy = DEFAULT_RISK) -> Risk:
    """Potential change impact from the raw values (RISK_MODEL §2, §4)."""
    factors = []
    for factor in raw.factors:
        num, den, saturation = _fraction(factor, policy)
        weight = policy.weight(factor.id.value)
        scored = raw.source_changed
        num = num if scored else 0  # RISK_MODEL §2: nothing is scored
        factors.append(
            RiskFactor(
                id=factor.id,
                raw=factor.raw,
                normalised=num * 1000 // den,
                weight=weight,
                points=weight * num // den,
                saturation=saturation,
                reason=factor.id.value.replace("_", "-"),
                detail=tuple((name, str(value)) for name, value in factor.inputs),
                subjects=factor.subjects,
                num=num,
                den=den,
            )
        )
    floors = tuple(
        Floor(
            id=floor,
            applied=raw.source_changed and floor in raw.floor_conditions,
            minimum=policy.floor_minimum,
            minimum_level=band(policy.floor_minimum, policy),
        )
        for floor in FloorId
    )
    pre_floor = sum(f.points for f in factors)
    lifted = max([pre_floor, *(f.minimum for f in floors if f.applied)])
    total = min(100, max(0, lifted))
    truncated = any(f.applied and f.id is FloorId.ANALYSIS_TRUNCATED for f in floors)
    return Risk(
        score=total,
        level=band(total, policy),
        pre_floor=pre_floor,
        factors=tuple(factors),
        floors=floors,
        lower_bound=truncated,
        note=None if raw.source_changed else "no-python-source-change",
    )
