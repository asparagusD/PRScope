"""Impact records: what the change potentially reaches (DATA_MODEL §6, SPEC §5 F3).

C6.1 holds the traversal facts only: hops, one why-path and the origins. ``basis``,
``strongest_why`` and the two "only" flags join in C6.2, so no record ever carries a
basis it was not given (honest-impact 2).
"""

from __future__ import annotations

from dataclasses import dataclass

from prscope.model.paths import RepoPath


@dataclass(frozen=True, slots=True)
class Affected:
    """A module that depends on a changed file, directly (hops 1) or through others."""

    path: RepoPath
    hops: int  # >= 1; the fewest imports from here to any changed file
    why: tuple[RepoPath, ...]  # why[0] == path ... why[-1] == a changed file; hops + 1 long
    origins: tuple[RepoPath, ...]  # every changed file reachable from here, sorted, unique

    def __post_init__(self) -> None:
        if self.hops < 1:
            raise ValueError("hops start at 1: a changed file is never affected")
        if len(self.why) != self.hops + 1 or self.why[0] != self.path:
            raise ValueError("why runs from the module to a changed file in hops steps")
        if len(set(self.why)) != len(self.why):
            raise ValueError("why never repeats a node")
        if not self.origins or list(self.origins) != sorted(set(self.origins)):
            raise ValueError("origins are non-empty, sorted and unique")
        if self.why[-1] not in self.origins or self.path in self.origins:
            raise ValueError("why ends at one of the origins, which never include the module")

    @property
    def sort_key(self) -> tuple[int, RepoPath]:
        """SPEC §5 F3: by distance, then path."""
        return (self.hops, self.path)
