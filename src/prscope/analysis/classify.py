"""Role of a file from its path alone (DATA_MODEL §2, SPEC §5 F4).

Never reads contents. A non-``.py`` file is ``other``; a support file such as
``conftest.py`` is ``test``; a ``.py`` file is ``test`` when its name matches a file-name
pattern or one of its parent directories is named by a ``<dir>/**`` pattern, and
``source`` otherwise.
"""

from __future__ import annotations

from fnmatch import fnmatchcase

from prscope.model.changes import PYTHON_SUFFIX, Role
from prscope.model.paths import RepoPath
from prscope.model.policy import DEFAULT_ROLES, RolePolicy


def role(path: RepoPath, policy: RolePolicy = DEFAULT_ROLES) -> Role:
    *parents, name = path.value.split("/")
    if not name.endswith(PYTHON_SUFFIX):
        return Role.OTHER
    if name in policy.support_names:
        return Role.TEST
    for pattern in policy.test_patterns:
        if pattern.endswith("/**"):
            if pattern.removesuffix("/**") in parents:
                return Role.TEST
        elif fnmatchcase(name, pattern):
            return Role.TEST
    return Role.SOURCE
