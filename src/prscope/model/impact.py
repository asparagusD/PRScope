"""Impact records: what the change potentially reaches (DATA_MODEL §6, SPEC §5 F3, ADR-0006).

A path is as strong as its weakest edge, and nothing raises a basis (honest-impact 3).
``why`` is one shortest path; ``basis`` is the best basis over every followed path, so when a
longer path is stronger than ``why``, ``strongest_why`` shows it ("confirmed at 3 hops,
conditional at 1"). The ``package_init_only`` and ``type_checking_only`` flags are not here
yet: they arrive with the changed-set semantics (C6.4).
"""

from __future__ import annotations

from dataclasses import dataclass

from prscope.model.basis import Basis
from prscope.model.graph import Edge
from prscope.model.paths import RepoPath
from prscope.model.resolution import EdgeKind


def _simple_path_to_origin(
    path: tuple[RepoPath, ...], start: RepoPath, origins: tuple[RepoPath, ...]
) -> bool:
    return (
        len(path) >= 2 and path[0] == start and path[-1] in origins and len(set(path)) == len(path)
    )


@dataclass(frozen=True, slots=True)
class Affected:
    """A module that depends on a changed file, directly (hops 1) or through others."""

    path: RepoPath
    hops: int  # >= 1; the fewest followed imports from here to any changed file
    why: tuple[RepoPath, ...]  # why[0] == path ... why[-1] == a changed file; hops + 1 long
    why_edges: tuple[Edge, ...]  # why_edges[i] is why[i] -> why[i + 1]; hops long
    basis: Basis  # best path basis: max over followed paths of each path's weakest edge
    strongest_why: tuple[RepoPath, ...] | None  # set exactly when basis > why_basis
    origins: tuple[RepoPath, ...]  # every changed file reachable from here, sorted, unique

    def __post_init__(self) -> None:
        if self.hops < 1:
            raise ValueError("hops start at 1: a changed file is never affected")
        if not self.origins or list(self.origins) != sorted(set(self.origins)):
            raise ValueError("origins are non-empty, sorted and unique")
        if self.path in self.origins:
            raise ValueError("origins never include the module itself")
        if len(self.why) != self.hops + 1 or not _simple_path_to_origin(
            self.why, self.path, self.origins
        ):
            raise ValueError("why runs from the module to one of the origins in hops steps")
        if len(self.why_edges) != self.hops or any(
            (e.src, e.dst) != (self.why[i], self.why[i + 1]) for i, e in enumerate(self.why_edges)
        ):
            raise ValueError("why_edges join consecutive nodes of why")
        if self.basis < self.why_basis:
            raise ValueError("basis is the best path's, never weaker than why's")
        stronger = self.basis > self.why_basis
        if stronger != (self.strongest_why is not None) or (
            self.strongest_why is not None
            and (
                len(self.strongest_why) <= len(self.why)
                or not _simple_path_to_origin(self.strongest_why, self.path, self.origins)
            )
        ):
            raise ValueError("strongest_why is a longer path, given exactly when it is stronger")

    @property
    def why_basis(self) -> Basis:
        """The weakest edge on ``why`` (honest-impact 3)."""
        return min(edge.basis for edge in self.why_edges)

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
