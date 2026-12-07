"""The pull-request comment (SPEC §5 F6, A15, ADR-0011, ADR-0017).

Renders from a ``ReportView`` (validated report.json) and nothing else, and adds no
fact the report does not hold. Every path, module name and version goes through
``escape``; every other word is fixed text here or in ``reporting/risk.py``.

The order (ADR-0064, after the design's M01): the marker, a verdict line naming the head
commit (ADR-0017) and a sentence of reach, the disclaimer, a summary table, Findings,
Changed files, Directly and Transitively affected, Related tests, Potential change impact
(factor table, each factor's reason collapsed, the verbatim statement), the graph of the
nearest dependents, Limitations and a footer whose commit ids link to github.com when the
publishing job names its own repository. Each item names its basis in words.

Lists longer than ``max_items_inline`` collapse into ``<details>``. Over the byte budget
the mini-graph goes first, then rows leave the list with the most rendered bytes (ties by
section order), each cut list ending with "… and N more (see the full report)". The marker,
verdict, disclaimer, summary, score table and statement, Limitations and footer are never
trimmed (ADR-0011).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from prscope.model.basis import Basis
from prscope.model.changes import ChangeKind
from prscope.model.diagnostics import Code
from prscope.model.impact import FindingCode, Relation
from prscope.model.policy import DEFAULT_COMMENT, CommentPolicy
from prscope.model.report import Report
from prscope.reporting.escape import code, mermaid_label, middle
from prscope.reporting.limitations import LIMITATION_TEXT
from prscope.reporting.risk import (
    FACTOR_TITLES,
    NO_SOURCE_CHANGE,
    SCORE_STATEMENT,
    floor_sentences,
    reason_sentence,
)
from prscope.reporting.view import (
    AffectedView,
    ChangedView,
    FindingView,
    ReportView,
    TestView,
    of_report,
)

MARKER = "<!-- PRSCOPE_REPORT -->"
DISCLAIMER = (
    "PRScope reports potential impact found by static import analysis. A dependency on a "
    "changed file does not mean the dependent is broken."
)
# SPEC §5 F4, verbatim: what "related" means, under every test list.
RELATED_MEANS = (
    "Related means connected by imports or naming. It does not mean these tests exercise "
    "the changed code."
)
NO_MERGE_BASE = (
    "Base and head share no history in this clone, so nothing was compared. Fetch the full "
    "history (fetch-depth: 0)."
)
MORE = "… and {n} more (see the full report)"
GRAPH_NOTE = (
    "Each arrow points from an importing module to the changed file it imports and is "
    "labelled with its basis; thick borders are changed files; imports are read at the head, "
    "and a deleted or renamed file's at the merge-base."
)
GRAPH_OMITTED = (
    "The graph of the nearest dependents is not drawn: {why}. The lists above and the "
    "explorer show every dependent."
)
# ADR-0047: the one link the comment builds, to the analyze run that holds the explorer
# artifact. Worded after docs.github.com, "Downloading workflow artifacts": the run summary's
# "Artifacts" section, where the artifact is clicked to download it (a zip, upload-artifact).
EXPLORER_LINE = (
    "<sub>Interactive report: open [workflow run {run}]({url}), then in its Artifacts section "
    "download {name} (kept for up to 7 days), unzip it and open explorer.html in a browser.</sub>"
)
_SLUG = re.compile(r"[A-Za-z0-9._-]{1,100}/[A-Za-z0-9._-]{1,100}")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_MAX_ID = 10**15  # below 2**53, like every number PRScope reads (cli.MAX_NUMBER_DIGITS)


def _slug(value: str) -> str:
    """A github.com owner/name slug, checked: no dot segments, no URL syntax."""
    if _SLUG.fullmatch(value) is None or set(value.split("/")) & {".", ".."}:
        raise ValueError("not an owner/name repository slug")
    return value


@dataclass(frozen=True, slots=True)
class ExplorerLink:
    """Where the explorer artifact is: github.com, a checked slug and numeric ids only."""

    repository: str
    run_id: int
    attempt: int

    def __post_init__(self) -> None:
        _slug(self.repository)
        for value in (self.run_id, self.attempt):
            if type(value) is not int or not 0 < value < _MAX_ID:
                raise ValueError("run id and attempt are positive integers")

    def line(self) -> str:
        url = f"https://github.com/{self.repository}/actions/runs/{self.run_id}"
        name = code(f"prscope-explorer-{self.attempt}")
        return EXPLORER_LINE.format(run=self.run_id, url=url, name=name)


DIAGNOSTIC_TEXT = {
    Code.SHALLOW_HISTORY: (
        "No merge-base was found: the clone is shallow, or the two commits share no history"
    ),
    Code.IGNORED_STATUS: "Changes with a status PRScope does not handle were ignored",
    Code.PATH_REJECTED: "Files whose names cannot be shown safely were skipped",
    Code.SYMLINK_SKIPPED: "Symbolic links were not followed or read",
    Code.SUBMODULE_SKIPPED: "Submodules were not read",
    Code.TOO_LARGE: "Files over the size limit were not read",
    Code.TOO_MANY_FILES: "The Python file count passed the limit; the rest were not analysed",
    Code.MULTIPLE_MERGE_BASES: "Several merge-bases exist; the first by id was used",
    Code.NUMSTAT_UNKNOWN: "Line counts are unknown for some files",
    Code.RENAME_LIMIT_HIT: "Rename detection stopped at its limit",
    Code.PARTIAL_CLONE: "Some file contents are missing from this clone",
    Code.CONFIG_INVALID: "Configuration values were invalid; their defaults were used",
    Code.CONFIG_UNREADABLE: "The configuration could not be read; defaults were used",
    Code.BAD_ROOT: "Configured source roots were not found",
    Code.ROOTS_SUSPECT: "The source roots look misconfigured",
    Code.SYNTAX_ERROR: "Files could not be parsed (syntax errors)",
    Code.NULL_BYTES: "Files contain NUL bytes and were not parsed",
    Code.DECODE_ERROR: "Files could not be decoded and were not parsed",
    Code.TOO_DEEP: "Files nest too deeply and were not parsed",
    Code.OUT_OF_MEMORY: "Files ran out of memory while parsing",
    Code.TOO_MANY_IMPORTS: "Files have too many imports and were not analysed",
    Code.UNRESOLVED_INTERNAL: "Imports name this repository but reach no file",
    Code.UNRESOLVED_RELATIVE: "Relative imports reach no file",
    Code.AMBIGUOUS_MODULE: "Module names resolve to more than one file; the first was used",
    Code.OTHER_PROJECT: "Imports reach another project and were not followed",
    Code.SHADOWS_STDLIB: "Repository modules share a standard-library name",
    Code.SHADOWS_DEPENDENCY: "Repository modules share a dependency's name",
    Code.SHADOWED_MODULE: "Some modules are shadowed by another file of the same name",
    Code.NAMESPACE_OPEN: "Namespace packages may have portions outside the repository",
    Code.POSSIBLY_INTERNAL: "Imports that look external may be repository code",
    Code.NOT_IMPORTABLE: "Files are not importable by their path",
    Code.EXCLUDED_TARGET: "Imports reach excluded files",
    Code.DYNAMIC_IMPORT: "Dynamic import calls were detected and not traced",
    Code.NAME_MATCH_AMBIGUOUS: "Test file names match more than one module",
    Code.LIMIT_HIT: "A limit cut the analysis or the report",
    Code.INTERNAL_ERROR: "Internal errors stopped part of the analysis",
}
BASIS_WORDS = {
    Basis.CONFIRMED: "confirmed",
    Basis.CONDITIONAL: "conditional",
    Basis.HEURISTIC: "heuristic (naming)",
    Basis.NOT_ANALYSED: "not analysed",
}
SOURCE_WORDS = {
    "merge-base:pyproject.toml": "pyproject.toml at the merge-base",
    "defaults": "defaults",
    "cli": "a local file (--config)",
}


@dataclass
class _List:
    """One trimmable list: a heading, its rows, and its true total."""

    heading: str  # "### Title" or "#### Title"; the total is appended
    rows: list[str]
    total: int
    noun: str  # "modules", "files", ...
    empty: str | None = None  # printed when total is 0; None hides the whole list
    after: list[str] = field(default_factory=list)
    keep: int = 0  # rows shown after budgeting


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


_CODES = frozenset(c.value for c in Code)


def _number(value: str) -> str:
    """An evidence number as printed: ASCII digits, or '?' for anything else (C13.3a)."""
    return value if value.isascii() and value.isdigit() else "?"


def _count(value: str) -> int:
    """An evidence number as a count, 0 for anything that is not one (C13.3a)."""
    return int(value) if value.isascii() and value.isdigit() else 0


def _word(value: str) -> str:
    """A diagnostic code as printed: one of ours, or '?' for anything else (C13.3a)."""
    return value if value in _CODES else "?"


class _Writer:
    def __init__(self, report: ReportView, policy: CommentPolicy, slug: str | None) -> None:
        self.r = report
        self.p = policy
        self.slug = slug
        self.s = report.stats
        self.changed_paths = {c.path for c in report.changed}
        # The graph's targets: also a renamed file's old path, whose importers it lost.
        self.gone = {c.path: "deleted" for c in report.changed if c.kind is ChangeKind.DELETED}
        self.gone |= {c.old_path: "renamed" for c in report.changed if c.old_path is not None}
        nodes = report.nodes
        self.first_line: dict[tuple[str, str], int] = {}
        for edge in report.edges:
            if edge.lines:
                key = (nodes[edge.src], nodes[edge.dst])
                self.first_line[key] = min(self.first_line.get(key, edge.lines[0]), edge.lines[0])

    def path(self, value: str) -> str:
        return code(value, self.p.max_path_display)

    # --- fixed parts -------------------------------------------------------------------

    def verdict(self) -> str:
        head = self.path(self.r.head[:7])
        risk = self.r.risk
        if risk is None:
            return f"**Analysis did not complete** · head {head}"
        line = f"**Potential change impact: {risk.score}/100 · {risk.level.capitalize()}**"
        if risk.note == "no-python-source-change":
            line += " · no Python source module changed"
        elif risk.lower_bound:
            line += " · a lower bound"
        return f"{line} · head {head}"

    def reach(self) -> list[str]:
        """The design's sentence of reach, from the report's counts (empty with no change)."""
        s = self.s
        if self.r.merge_base is None or not s["changed_python"]:
            return []
        direct, transitive = s["direct"], s["transitive"]
        risk = self.r.risk
        partial = s["not_analysed"] > 0 or (risk is not None and risk.lower_bound)
        least = "at least " if partial else ""
        if direct + transitive == 0:
            words = "No module was found to depend on a changed file"
        elif direct == 0:
            words = f"{least.capitalize()}{_plural(transitive, 'module', 'modules')} depend"
            words += f"{'s' if transitive == 1 else ''} on a changed file through other modules"
        else:
            verb = "depends" if direct == 1 else "depend"
            words = f"{least.capitalize()}{_plural(direct, 'module', 'modules')} {verb} on a "
            words += "changed file directly"
            if transitive:
                words += f" and {least}{transitive} more through them"
        related = s["related_tests"]
        if related == 0:
            return [f"{words}; no related test file was found.", ""]
        tests = f"{least}{_plural(related, 'test file is', 'test files are')} related"
        if "tests" not in dict(self.r.truncation):
            imports = (Relation.IMPORTS_CHANGED, Relation.IMPORTS_AFFECTED)
            by_import = {t.path for t in self.r.tests if t.relation in imports}
            by_name = {t.path for t in self.r.tests} - by_import
            parts = []
            if by_import:
                verb = "imports" if len(by_import) == 1 else "import"
                parts.append(f"{len(by_import)} {verb} a changed or affected module")
            if by_name:
                verb = "matches" if len(by_name) == 1 else "match"
                parts.append(f"{len(by_name)} only {verb} by file name")
            tests += ": " + " and ".join(parts)
        return [f"{words}; {tests}.", ""]

    def summary(self) -> list[str]:
        s = self.s
        changed = f"{s['changed_python']} Python"
        if s["changed_other"]:
            changed += f", {s['changed_other']} other"
        return [
            "| Changed | Directly affected | Transitively affected | Related tests | Findings |",
            "|---|---:|---:|---:|---:|",
            f"| {changed} | {s['direct']} | {s['transitive']} | {s['related_tests']} | "
            f"{len(self.r.findings)} |",
        ]

    def risk(self) -> list[str]:
        risk = self.r.risk
        if risk is None:
            return []
        lines = ["### Potential change impact", ""]
        if risk.note == "no-python-source-change":
            lines += [NO_SOURCE_CHANGE, ""]
        else:
            lines += [
                "| Factor | Value | Weight | Points |",
                "|---|---:|---:|---:|",
            ]
            for f in risk.factors:
                lines.append(
                    f"| {FACTOR_TITLES[f.id]} | {f.raw} (full at {f.saturation}) | {f.weight} "
                    f"| {f.points} |"
                )
            lines.append(f"| **Total** | | 100 | **{risk.pre_floor}** |")
            lines.append("")
            raised = floor_sentences(risk)
            if raised:
                lines += [" ".join(raised), ""]
            lines += [
                "<details>",
                "<summary>Why each factor scored</summary>",
                "",
                *(
                    f"- {FACTOR_TITLES[f.id]}: {reason_sentence(f, self.path)}"
                    for f in risk.factors
                ),
                "",
                "</details>",
                "",
            ]
        return [*lines, f"> {SCORE_STATEMENT}", ""]

    def mermaid(self) -> list[str]:
        """The nearest dependents: only edges into a changed file, each with its basis."""
        nodes = self.r.nodes
        edges = sorted(
            {
                (e.src, e.dst, e.basis)
                for e in self.r.edges
                if nodes[e.dst] in self.changed_paths or nodes[e.dst] in self.gone
            }
        )
        used = sorted({i for src, dst, _ in edges for i in (src, dst)})
        if not edges:
            return []
        cut = {name for name, _ in self.r.truncation if name.startswith("graph.")}
        if cut:
            return [GRAPH_OMITTED.format(why="report.json's graph was cut to its size limit"), ""]
        if len(used) > self.p.mermaid_node_cap:
            why = f"it has {len(used)} files, over the limit of {self.p.mermaid_node_cap}"
            return [GRAPH_OMITTED.format(why=why), ""]
        lines = [
            "<details open>",
            "<summary>Graph of the nearest dependents</summary>",
            "",
            "```mermaid",
            "graph RL",
        ]
        for i in used:
            label = mermaid_label(middle(nodes[i], self.p.max_path_display))
            gone = f" ({self.gone[nodes[i]]})" if nodes[i] in self.gone else ""
            lines.append(f'  n{i}["{label}{gone}"]')
        for src, dst, basis in edges:
            arrow = "-->" if basis is Basis.CONFIRMED else "-.->"
            lines.append(f"  n{src} {arrow}|{BASIS_WORDS[basis]}| n{dst}")
        changed = [f"n{i}" for i in used if nodes[i] in self.changed_paths or nodes[i] in self.gone]
        lines += ["  classDef changed stroke-width:3px", f"  class {','.join(changed)} changed"]
        return [*lines, "```", "", GRAPH_NOTE, "", "</details>", ""]

    def limitations(self) -> list[str]:
        lines = ["### Limitations", ""]
        for name, count in self.r.limitations:
            if name in LIMITATION_TEXT:
                text = LIMITATION_TEXT[name]
                if name == "merge-base-only":
                    behind = f" ({_plural(count, 'commit', 'commits')} behind)" if count else ""
                    text += f"{behind}."
                lines.append(f"- {text}")
            else:
                text = DIAGNOSTIC_TEXT.get(Code(name), "Other analysis problems")
                found = self.r.files_found
                if name == Code.TOO_MANY_FILES.value and found is not None:
                    # The files the cap left out, not the count of diagnostics (C13.2).
                    analysed = self.s["python_files"]
                    lines.append(
                        f"- {text} (`{name}`): {found:,} Python {'file' if found == 1 else 'files'}"
                        f" found, {analysed:,} analysed."
                    )
                    continue
                lines.append(f"- {text} (`{name}`): {count}.")
        missing = self.s["not_analysed"]
        if missing:
            lines.append(
                f"- {_plural(missing, 'Python file', 'Python files')} could not be analysed; "
                "they may also depend on the change."
            )
        if self.r.truncation:
            cut = ", ".join(f"{name} ({total})" for name, total in self.r.truncation)
            lines.append(f"- report.json lists were cut to fit its size limits: {cut}.")
        return [*lines, ""]

    def footer(self) -> list[str]:
        r = self.r
        roots = ", ".join(self.path(root) for root in r.config_roots)
        return [
            f"<sub>PRScope {code(r.tool_version)} · base {self.commit(r.base)} · head "
            f"{self.commit(r.head)} · configuration: "
            f"{SOURCE_WORDS.get(r.config_source, 'defaults')}, roots {roots}</sub>",
        ]

    def commit(self, value: str) -> str:
        """A short id, linked to its commit page when the job named its repository."""
        short = code(value[:7])
        if self.slug is None or _COMMIT.fullmatch(value) is None:
            return short
        return f"[{short}](https://github.com/{self.slug}/commit/{value})"

    # --- lists -------------------------------------------------------------------------

    def findings(self) -> _List:
        rows = [f"- {self._finding(f)}" for f in self.r.findings]
        return _List("### Findings", rows, len(rows), "findings", empty=None)

    def _finding(self, f: FindingView) -> str:
        e = dict(f.evidence)
        subject = self.path(f.subject)
        # Numbers and fixed words are re-read as such, so even an unvalidated report cannot
        # put markup here (C13.3a); names and paths go through self.path.
        line = f" (line {_number(e['line'])})" if "line" in e else ""
        moved = (
            "; the default source roots moved in this pull request"
            if e.get("roots_changed") == "true"
            else ""
        )
        if f.code is FindingCode.IMPORT_NO_LONGER_RESOLVES:
            return (
                f"{subject} imports {self.path(e.get('module', ''))}{line}, which reached "
                f"{self.path(e.get('target', ''))} at the merge-base and no longer resolves"
                f"{moved}."
            )
        if f.code is FindingCode.IMPORT_DROPPED_IN_CHANGE:
            return (
                f"{subject} no longer imports {self.path(e.get('module', ''))}, which reached "
                f"{self.path(e.get('target', ''))}{moved}."
            )
        if f.code is FindingCode.CONFIG_CHANGED_IN_PR:
            keys = _count(e.get("keys", "0"))
            return (
                f"This pull request changes {_plural(keys, 'key', 'keys')} of "
                "`[tool.prscope]`; the merge-base's configuration applies until it is merged."
            )
        if f.code is FindingCode.INIT_CHANGED:
            only = _count(e.get("package_init_only", "0"))
            extra = f", {only} of them only through package initialisation" if only else ""
            dependents = _count(e.get("dependents", "0"))
            return (
                f"{subject} changed; {_plural(dependents, 'module', 'modules')}"
                f" depend on it{extra}."
            )
        if f.code is FindingCode.PACKAGING_CHANGED:
            return f"{subject} changed; it is a packaging file ({self.path(e.get('file', ''))})."
        if f.code is FindingCode.PARSE_FAILED_IN_CHANGE:
            diagnostic = _word(e.get("diagnostic", ""))
            return (
                f"{subject} changed and could not be parsed (`{diagnostic}`); its "
                "own imports are not known."
            )
        calls = _plural(_count(e.get("sites", "0")), "dynamic import call", "dynamic import calls")
        return f"{subject} changed and has {calls}{line}; they are not traced."

    def changed(self) -> _List:
        python = [c for c in self.r.changed if c.is_python]
        rows = [f"- {self._changed(c)}" for c in python]
        other = self.s["changed_other"]
        after = [f"{_plural(other, 'other file', 'other files')} changed.", ""] if other else []
        return _List(
            "### Changed files",
            rows,
            self.s["changed_python"],
            "files",
            empty="No Python file changed.",
            after=after,
        )

    def _changed(self, c: ChangedView) -> str:
        name = self.path(c.path)
        if c.kind is ChangeKind.RENAMED and c.old_path is not None:
            name = f"{self.path(c.old_path)} → {name}"
        counts = ""
        if c.lines_added is not None and c.lines_removed is not None:
            counts = f" · +{c.lines_added} −{c.lines_removed}"
        return f"{name} · {c.kind.value}{counts}"

    def _basis(self, a: AffectedView) -> str:
        words = BASIS_WORDS[a.why_basis]
        notes = [n for n in a.why_notes if n != "package-init"]
        if a.why_basis is Basis.CONDITIONAL and notes:
            words += f" ({', '.join(notes)})"
        if a.basis > a.why_basis:
            words += f"; a longer {BASIS_WORDS[a.basis]} path exists"
        if a.package_init_only:
            words += "; only through package initialisation"
        if a.type_checking_only:
            words += "; only for type checking"
        return words

    def _line(self, a: AffectedView) -> str:
        line = self.first_line.get((a.path, a.next))
        return "" if line is None else f" (line {line})"

    def direct(self) -> _List:
        rows = [
            f"- {self.path(a.path)} imports {self.path(a.next)}{self._line(a)} · {self._basis(a)}"
            for a in self.r.affected
            if a.hops == 1
        ]
        direct = self.s["direct"]
        return _List("### Directly affected", rows, direct, "modules", "None found.")

    def transitive(self) -> _List:
        rows = [
            f"- {self.path(a.path)} · {a.hops} hops via {self.path(a.next)} to "
            f"{self.path(a.origin)} · {self._basis(a)}"
            for a in self.r.affected
            if a.hops > 1
        ]
        return _List(
            "### Transitively affected", rows, self.s["transitive"], "modules", "None found."
        )

    def _relation(self, t: TestView) -> str:
        test, subject = self.path(t.path), self.path(t.subject)
        basis = BASIS_WORDS[t.basis]
        if t.relation is Relation.IMPORTS_CHANGED:
            return f"- {test} imports {subject} · {basis}"
        if t.relation is Relation.IMPORTS_AFFECTED and t.via is not None:
            hops = f"{t.hops} hops" if t.hops is not None else "several hops"
            return f"- {test} depends on {subject} via {self.path(t.via)} ({hops}) · {basis}"
        return f"- {test}: its file name matches {subject}; no import found · {basis}"

    def tests_by_import(self) -> _List:
        imports = (Relation.IMPORTS_CHANGED, Relation.IMPORTS_AFFECTED)
        rows = [self._relation(t) for t in self.r.tests if t.relation in imports]
        return _List(
            "### Related tests\n\n#### By import",
            rows,
            len(rows),
            "tests",
            empty="No test file imports a changed or affected module.",
        )

    def tests_by_heuristic(self) -> _List:
        imports = (Relation.IMPORTS_CHANGED, Relation.IMPORTS_AFFECTED)
        rows = [self._relation(t) for t in self.r.tests if t.relation not in imports]
        for entry in self.r.ambiguous:
            names = ", ".join(self.path(p) for p in entry.paths)
            rows.append(
                f"- File names match {self.path(entry.path)} but cannot be told apart, "
                f"so none is counted: {names} · heuristic (naming)"
            )
        for scope in self.r.conftest:
            rows.append(
                f"- {self.path(scope.conftest)} changed; it may affect "
                f"{_plural(scope.count, 'test file', 'test files')} under "
                f"{self.path(scope.directory or '.')} · heuristic (directory)"
            )
        return _List("#### By heuristic", rows, len(rows), "relations", empty=None)

    def untested(self) -> _List:
        rows = []
        for unmapped in self.r.untested:
            row = f"- {self.path(unmapped.path)}"
            if unmapped.paths:
                names = ", ".join(self.path(p) for p in unmapped.paths)
                row += f" (file name matches {names})"
            rows.append(row)
        return _List(
            "#### Changed modules no test imports",
            rows,
            self.s["no_importing_test"],
            "modules",
            empty=None,
            after=[RELATED_MEANS, ""],
        )


def _render_list(item: _List, policy: CommentPolicy) -> list[str]:
    if item.total == 0 and item.empty is None:
        return list(item.after)
    lines = [f"{item.heading} ({item.total})", ""]
    if item.total == 0:
        return [*lines, item.empty or "", "", *item.after]
    shown = item.rows[: item.keep]
    inline = shown[: policy.max_items_inline]
    lines += inline
    hidden = shown[policy.max_items_inline :]
    if hidden:
        lines += [
            "",
            "<details>",
            f"<summary>Show {len(hidden)} more {item.noun}</summary>",
            "",
            *hidden,
            "",
            "</details>",
        ]
    if len(shown) < item.total:
        lines += ["", MORE.format(n=item.total - len(shown))]
    return [*lines, "", *item.after]


def render_report(report: Report, policy: CommentPolicy = DEFAULT_COMMENT) -> str:
    """The comment for an in-memory report, through its written and read-back JSON."""
    return render(of_report(report), policy)


def render(
    report: ReportView,
    policy: CommentPolicy = DEFAULT_COMMENT,
    explorer: ExplorerLink | None = None,
    repository: str | None = None,
) -> str:
    """The comment; ``explorer`` adds the footer line naming the run with the explorer, and
    ``repository`` (the publishing job's own, on github.com; never a report field) links the
    footer's commit ids (ADR-0064)."""
    w = _Writer(report, policy, None if repository is None else _slug(repository))
    head = [MARKER, w.verdict(), "", *w.reach(), f"> {DISCLAIMER}", "", *w.summary(), ""]
    lists: list[_List] = []
    body_after: list[str] = []
    if report.merge_base is None:
        head += [NO_MERGE_BASE, ""]
    else:
        lists = [w.findings(), w.changed()]
        if report.stats["changed_python"]:
            lists += [
                w.direct(),
                w.transitive(),
                w.tests_by_import(),
                w.tests_by_heuristic(),
                w.untested(),
            ]
        body_after = w.risk()
    cap = policy.max_items_inline + policy.max_items_listed
    for item in lists:
        item.keep = min(len(item.rows), cap)
    graph = w.mermaid() if lists else []
    tail = [*w.limitations(), *w.footer()]
    if explorer is not None:
        tail.append(explorer.line())

    def assemble() -> str:
        body = [line for item in lists for line in _render_list(item, policy)]
        return "\n".join([*head, *body, *body_after, *graph, *tail]) + "\n"

    text = assemble()
    budget = policy.comment_byte_budget
    while len(text.encode("utf-8")) > budget:
        if graph:
            graph = []
            text = assemble()
            continue
        sized = [
            (sum(len(r.encode("utf-8")) + 1 for r in item.rows[: item.keep]), -i, item)
            for i, item in enumerate(lists)
            if item.keep
        ]
        if not sized:
            break  # only never-trimmed parts remain
        _, _, largest = max(sized, key=lambda entry: (entry[0], entry[1]))
        deficit = len(text.encode("utf-8")) - budget
        removed = 0
        while largest.keep and removed < deficit:
            largest.keep -= 1
            removed += len(largest.rows[largest.keep].encode("utf-8")) + 1
        text = assemble()
    return text
