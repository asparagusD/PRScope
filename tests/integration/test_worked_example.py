"""DATA_MODEL §11's worked example equals the real output up to the blast radius (C6.5).

The stages checked are those built so far: changes, snapshots, parse (head and the
merge-base's changed files), graph with the ghost, blast radius, affected records, findings
and the report's stats. Test impact and the score arrive in C7.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from prscope.pipeline import AnalyzeRequest, analyze, blast_at
from prscope.reporting import report_json
from support.repo_builder import BuiltRepo

AFFECTED = [  # DATA_MODEL §11, report.json fragment
    {
        "path": "src/admin.py",
        "hops": 1,
        "why": ["src/admin.py", "src/auth.py"],
        "basis": "confirmed",
        "why_basis": "confirmed",
        "limiting_edge": None,
        "strongest_why": None,
        "strongest_hops": None,
        "origins": ["src/auth.py", "src/notifications.py"],
        "origin_count": 2,
        "package_init_only": False,
        "type_checking_only": False,
        "why_notes": [],
    },
    *(
        {
            "path": f"src/{name}.py",
            "hops": 1,
            "why": [f"src/{name}.py", "src/auth.py"],
            "basis": "confirmed",
            "why_basis": "confirmed",
            "limiting_edge": None,
            "strongest_why": None,
            "strongest_hops": None,
            "origins": ["src/auth.py"],
            "origin_count": 1,
            "package_init_only": False,
            "type_checking_only": False,
            "why_notes": [],
        }
        for name in ("payments", "users")
    ),
    {
        "path": "src/main.py",
        "hops": 2,
        "why": ["src/main.py", "src/users.py", "src/auth.py"],
        "basis": "confirmed",
        "why_basis": "confirmed",
        "limiting_edge": None,
        "strongest_why": None,
        "strongest_hops": None,
        "origins": ["src/auth.py"],
        "origin_count": 1,
        "package_init_only": False,
        "type_checking_only": False,
        "why_notes": [],
    },
]


def test_the_worked_example_matches_the_report(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("worked-example")
    report = json.loads(
        report_json.write(analyze(AnalyzeRequest(built.path, built.base, built.head)))
    )
    assert [(c["path"], c["kind"]) for c in report["changed"]] == [
        ("src/auth.py", "modified"),
        ("src/notifications.py", "deleted"),
    ]
    stats = report["stats"]
    assert (stats["python_files"], stats["parsed"], stats["not_analysed"]) == (8, 8, 0)
    assert stats["edges"] == 8 and stats["edges_by_basis"] == {"conditional": 0, "confirmed": 8}
    assert (stats["direct"], stats["transitive"], stats["package_init_only"]) == (3, 1, 0)
    assert report["affected"] == AFFECTED
    assert report["findings"] == [
        {
            "code": "import-no-longer-resolves",
            "severity": "notice",
            "subject": "src/admin.py",
            "evidence": [
                ["line", "2"],
                ["module", "notifications"],
                ["target", "src/notifications.py"],
            ],
        }
    ]
    nodes = [n["path"] for n in report["graph"]["nodes"]]
    assert nodes == [
        "src/admin.py",
        "src/auth.py",
        "src/main.py",
        "src/notifications.py",
        "src/payments.py",
        "src/users.py",
    ]
    assert report["graph"]["truncated"] is False


def test_the_worked_example_stages_before_the_report(repo: Callable[[str], BuiltRepo]) -> None:
    built = repo("worked-example")
    view = blast_at(built.path, built.base, built.head)
    graph = view.head.graph
    edges = sorted((e.src.value, e.dst.value) for _, out in graph.forward for e in out)
    assert edges == [
        ("src/admin.py", "src/auth.py"),
        ("src/admin.py", "src/notifications.py"),
        ("src/main.py", "src/users.py"),
        ("src/payments.py", "src/auth.py"),
        ("src/users.py", "src/auth.py"),
        ("tests/test_auth.py", "src/auth.py"),
        ("tests/test_payments.py", "src/payments.py"),
        ("tests/test_users.py", "src/users.py"),
    ]
    statuses = {n.path.value: n.status for n in graph.nodes}
    assert statuses["src/notifications.py"] == "ghost"
    assert [p.value for p in view.origins] == ["src/auth.py", "src/notifications.py"]
    assert [(a.path.value, a.hops) for a in view.test_dependents] == [
        ("tests/test_auth.py", 1),
        ("tests/test_payments.py", 2),
        ("tests/test_users.py", 2),
    ]
    assert view.merge_base_parsed == 2  # only the two changed blobs (ADR-0007)
