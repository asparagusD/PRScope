"""Which test files are related to the change, and how we know (SPEC §5 F4, ADR-0008,
DATA_MODEL §6).

**Import-confirmed impact (heuristic 1).** It comes straight from the blast-radius
traversal: the test and test-support files it reached (``BlastRadius.test_dependents``,
classified by the policy's test patterns when the graph is built). A test one import from a
changed module is ``imports-changed``; one that depends on it through other modules,
source or test helpers, is ``imports-affected``, with ``via`` the next node on its
shortest path. Each carries its dependent record's ``why``, hops and best path basis, so a
test reached only through a type-checking import is ``conditional``. Changed test files are
origins, so they are listed as changed, never as impacted.

"Related" means connected by imports. It never means that the test exercises, verifies or
reaches the changed lines (SPEC §5 F4).

Pure: values in, values out.
"""

from __future__ import annotations

from collections.abc import Iterable

from prscope.model.impact import Affected, Relation, TestImpact


def _from_dependent(dependent: Affected) -> TestImpact:
    one_hop = dependent.hops == 1
    return TestImpact(
        path=dependent.path,
        relation=Relation.IMPORTS_CHANGED if one_hop else Relation.IMPORTS_AFFECTED,
        basis=dependent.basis,
        subject=dependent.why[-1],
        via=None if one_hop else dependent.why[1],
        hops=dependent.hops,
        why=dependent.why,
    )


def import_impact(test_dependents: Iterable[Affected]) -> tuple[TestImpact, ...]:
    """One import relation per test file the traversal reached, sorted (DATA_MODEL §6)."""
    found = (_from_dependent(dependent) for dependent in test_dependents)
    return tuple(sorted(found, key=lambda impact: impact.sort_key))
