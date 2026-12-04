"""Output of ``prscope graph``: one commit's import graph, and ``--explain`` for one file
(A17, the C5 debug ladder: fixture tree, module index, record, lookups, edge and basis).

Text: tab-separated lines, every repository path, root and name through ``text.terminal``,
so one fact is always one line. JSON: the same facts. Mermaid: a flowchart whose labels go
through ``escape.mermaid_label``; confirmed edges are solid, conditional edges dotted with
their reasons, package-init edges labelled. Nothing here reads a file's text: records hold
names only. An empty field is ``-``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from prscope.model.basis import Basis
from prscope.model.diagnostics import Diagnostic
from prscope.model.graph import DepGraph, Edge, UnresolvedImport
from prscope.model.ids import Sha
from prscope.model.imports import ImportRecord
from prscope.model.report import diagnostic_dict
from prscope.model.resolution import EdgeKind, Resolution, Status
from prscope.reporting.escape import mermaid_label
from prscope.reporting.text import terminal

NONE = "-"

# Why a record got its status, in fixed words (IMPORT_RESOLUTION §7).
WHY = {
    Status.INTERNAL: "found in this repository's roots",
    Status.STDLIB: "not in any root; a standard-library name",
    Status.EXTERNAL: "not in any root, and not a standard-library name",
}
WHY_UNRESOLVED = "the top-level name is in this repository, the full name is not"
WHY_RELATIVE = "the relative import has nowhere to go"


def _edge_fields(edge: Edge) -> list[str]:
    return [
        terminal(edge.src.value),
        terminal(edge.dst.value),
        edge.kind.value,
        edge.basis.label,
        ",".join(r.value for r in edge.reasons) or NONE,
        ",".join(str(line) for line in edge.lines),
    ]


def _edges(graph: DepGraph) -> list[Edge]:
    return [edge for _, edges in graph.forward for edge in edges]


def render_text(
    commit: Sha,
    roots: Sequence[str],
    graph: DepGraph,
    unresolved: Sequence[UnresolvedImport],
    diagnostics: Sequence[Diagnostic],
) -> str:
    edges = _edges(graph)
    lines = [
        f"commit\t{commit.hex}",
        "\t".join(["roots", *(terminal(root) for root in roots)]),
        f"nodes\t{len(graph.nodes)}\tedges\t{len(edges)}",
    ]
    for node in graph.nodes:
        modules = terminal(",".join(node.modules)) or NONE
        fields = [terminal(node.path.value), node.status, node.role.value, modules]
        lines.append("\t".join(["node", *fields]))
    lines += ["\t".join(["edge", *_edge_fields(edge)]) for edge in edges]
    for item in unresolved:
        fields = [terminal(item.path.value), str(item.line), terminal(item.module), item.code.value]
        lines.append("\t".join(["unresolved", *fields]))
    for component in graph.components():
        lines.append("\t".join(["cycle", *(terminal(p.value) for p in component)]))
    for diagnostic in diagnostics:
        path = terminal(diagnostic.path.value) if diagnostic.path is not None else NONE
        line = str(diagnostic.line) if diagnostic.line is not None else NONE
        fields = [diagnostic.code.value, path, line, terminal(diagnostic.detail) or NONE]
        lines.append("\t".join(["diagnostic", *fields]))
    return "\n".join(lines) + "\n"


def render_json(
    commit: Sha,
    roots: Sequence[str],
    graph: DepGraph,
    unresolved: Sequence[UnresolvedImport],
    diagnostics: Sequence[Diagnostic],
) -> str:
    payload = {
        "commit": commit.hex,
        "roots": list(roots),
        "nodes": [
            {
                "path": node.path.value,
                "modules": list(node.modules),
                "role": node.role.value,
                "is_init": node.is_init,
                "status": node.status,
            }
            for node in graph.nodes
        ],
        "edges": [
            {
                "src": edge.src.value,
                "dst": edge.dst.value,
                "kind": edge.kind.value,
                "basis": edge.basis.label,
                "reasons": [r.value for r in edge.reasons],
                "lines": list(edge.lines),
            }
            for edge in _edges(graph)
        ],
        "unresolved": [
            {
                "path": item.path.value,
                "line": item.line,
                "module": item.module,
                "missing": list(item.missing),
                "code": item.code.value,
            }
            for item in unresolved
        ],
        "cycles": [[p.value for p in component] for component in graph.components()],
        "diagnostics": [diagnostic_dict(d) for d in diagnostics],
    }
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def render_mermaid(commit: Sha, graph: DepGraph) -> str:
    ids = {node.path: f"n{number}" for number, node in enumerate(graph.nodes)}
    lines = [f"%% prscope graph {commit.hex}", "flowchart LR"]
    for node in graph.nodes:
        label = node.path.value + ("" if node.status == "parsed" else f" ({node.status})")
        lines.append(f'  {ids[node.path]}["{mermaid_label(label)}"]')
    for edge in _edges(graph):
        tags = [edge.kind.value] if edge.kind is EdgeKind.PACKAGE_INIT else []
        tags += [r.value for r in edge.reasons]
        arrow = "-->" if edge.basis is Basis.CONFIRMED else "-.->"
        label = f'|"{mermaid_label(", ".join(tags))}"|' if tags else ""
        lines.append(f"  {ids[edge.src]} {arrow}{label} {ids[edge.dst]}")
    return "\n".join(lines) + "\n"


def _statement(record: ImportRecord) -> str:
    module = "." * record.level + (record.module or "")
    fields = [str(record.line), record.form.value, terminal(module) or NONE]
    if record.names:
        fields.append(terminal(",".join(record.names)))
    if record.package is not None:
        fields.append(f"package={terminal(record.package)}")
    return "\t".join(["import", *fields])


def _why(resolution: Resolution) -> str:
    if resolution.status is Status.UNRESOLVED:
        relative = any(d.code.value == "unresolved-relative" for d in resolution.diagnostics)
        return WHY_RELATIVE if relative else WHY_UNRESOLVED
    return WHY[resolution.status]


def render_explain(
    path: str,
    commit: Sha,
    root: str,
    module: str | None,
    project: str | None,
    search_order: Sequence[str],
    analysed: bool,
    rows: Sequence[tuple[ImportRecord, Resolution]],
) -> str:
    lines = [
        f"file\t{terminal(path)}",
        f"commit\t{commit.hex}",
        f"analysed\t{'yes' if analysed else 'no'}",
        f"root\t{terminal(root)}",
        f"module\t{terminal(module) if module is not None else NONE}",
        f"project\t{terminal(project) if project is not None else NONE}",
        "\t".join(["search", *(terminal(r) for r in search_order)]),
    ]
    for record, found in rows:
        lines.append(_statement(record))
        lines += [
            f"  lookup\t{terminal(s.root)}\t{terminal(s.name)}\t{s.found}" for s in found.trace
        ]
        lines.append(f"  result\t{found.status.value}\t{terminal(found.module)}\t{_why(found)}")
        if found.prefix is not None:
            lines.append(f"  prefix\t{terminal(found.prefix)}")
        for target in found.targets:
            fields = [
                terminal(target.path.value),
                target.via.value,
                target.kind.value,
                target.basis.label,
                ",".join(r.value for r in target.reasons) or NONE,
            ]
            lines.append("\t".join(["  target", *fields]))
        if found.candidates:
            lines.append(
                "\t".join(["  candidates", *(terminal(c.value) for c in found.candidates)])
            )
        for diagnostic in found.diagnostics:
            lines.append(
                f"  diagnostic\t{diagnostic.code.value}\t{terminal(diagnostic.detail) or NONE}"
            )
    return "\n".join(lines) + "\n"
