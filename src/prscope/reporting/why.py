"""Output of ``prscope why <file>``: the import chain from one file to the change, one
import per line with file, line and basis, or a plain statement of why the file is not
listed (A17, the C6 debug ladder).

Every repository path goes through ``text.terminal``. The words follow honest-impact 6:
"potentially affected", "depends on", "imports"; nothing here says code will fail.
"""

from __future__ import annotations

from prscope.model.changes import ChangedFile, ChangeKind
from prscope.model.graph import Edge
from prscope.model.impact import Affected, WhyAnswer
from prscope.model.paths import RepoPath
from prscope.reporting.text import terminal

NOT_REACHED = {
    "no-path": "no import path leads from it to a changed file",
    "not-followed": "its only import paths to a changed file use edges whose basis is not "
    "followed ({detail})",
    "not-analysed": "it could not be analysed ({detail}), so its imports are unknown",
}


def _imports(count: int) -> str:
    return f"{count} import{'s' if count != 1 else ''}"


def _step(edge: Edge) -> str:
    basis = edge.basis.label
    if edge.reasons:
        basis += ": " + ", ".join(reason.value for reason in edge.reasons)
    return (
        f"  {terminal(edge.src.value)}:{edge.lines[0]} imports {terminal(edge.dst.value)}"
        f" ({edge.kind.value}, {basis})"
    )


def _origin(path: RepoPath, changed: tuple[ChangedFile, ...]) -> str:
    for c in changed:
        if c.kind is ChangeKind.RENAMED and c.old_path == path:
            return f"{terminal(path.value)} is changed (renamed to {terminal(c.path.value)})."
        if c.path == path:
            return f"{terminal(path.value)} is changed ({c.kind.value})."
    return f"{terminal(path.value)} is changed."


def _chain(head: str, found: Affected, changed: tuple[ChangedFile, ...]) -> list[str]:
    lines = [f"{head}: {_imports(found.hops)} from a changed file, basis {found.why_basis.label}."]
    lines += [_step(edge) for edge in found.why_edges]
    lines.append(_origin(found.why[-1], changed))
    if found.strongest_why is not None:
        chain = " -> ".join(terminal(p.value) for p in found.strongest_why)
        lines.append(f"A longer path is {found.basis.label}: {chain}")
    if found.package_init_only:
        lines.append("Every path runs through a package __init__ (package-init edges).")
    if found.type_checking_only:
        lines.append("Every path uses an import made only for type checking.")
    return lines


def render_text(answer: WhyAnswer) -> str:
    name = terminal(answer.path.value)
    if answer.verdict == "changed":
        kind = next(
            (c.kind.value for c in answer.changed if answer.path in (c.path, c.old_path)), None
        )
        state = f"is changed ({kind})" if kind is not None else "is changed"
        lines = [f"{name} {state}; changed files are never listed as affected."]
        if answer.depends_on:
            others = ", ".join(terminal(p.value) for p in answer.depends_on)
            lines.append(f"It also depends on other changed files: {others}")
    elif answer.verdict == "not-reached":
        reason = NOT_REACHED[answer.reason or "no-path"].format(detail=answer.detail or "")
        lines = [f"{name} is not in the blast radius: {reason}."]
    else:
        if answer.affected is None:  # WhyAnswer's own check makes this unreachable
            raise ValueError("an affected or test verdict carries its Affected record")
        head = (
            f"{name} is potentially affected"
            if answer.verdict == "affected"
            else f"{name} is a test file that depends on the change "
            "(test impact, not an affected module)"
        )
        lines = _chain(head, answer.affected, answer.changed)
    return "\n".join(lines) + "\n"
