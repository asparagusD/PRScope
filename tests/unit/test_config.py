"""Configuration (ADR-0010, A7, RISK_MODEL §8, DATA_MODEL §10): `[tool.prscope]` from the
merge-base's pyproject.toml, strict but never fatal; every invalid value is a diagnostic
naming the key, and the default is used."""

from __future__ import annotations

import pytest

from prscope.config import (
    CONFIG_KEYS,
    DEFAULT_CONFIG,
    RISK_KEYS,
    Config,
    Source,
    changed_keys,
    load,
)
from prscope.model.diagnostics import Code
from prscope.model.policy import DEFAULT_RISK, IngestPolicy

SOURCE: Source = "merge-base:pyproject.toml"


def _cfg(text: str) -> Config:
    return load(text.encode(), SOURCE)


def _invalid(text: str) -> list[str]:
    return [d.detail for d in _cfg(text).diagnostics if d.code is Code.CONFIG_INVALID]


def test_no_file_or_no_table_means_defaults() -> None:
    assert load(None, SOURCE) == DEFAULT_CONFIG
    no_table = load(b'[project]\nname = "x"\n', SOURCE)
    assert (no_table.source, no_table.diagnostics) == ("defaults", ())
    assert no_table.risk == DEFAULT_RISK


def test_a_valid_file_overrides_every_configurable_value() -> None:
    config = _cfg(
        """
[tool.prscope]
source_roots = ["src", "lib"]
test_patterns = ["test_*.py", "spec/**"]
exclude = ["generated/**"]
max_file_bytes = 500000
max_conftest_tests = 50

[[tool.prscope.projects]]
name = "api"
roots = ["services/api/src"]

[tool.prscope.risk]
direct_saturation = 16
reach_min_denominator = 50
reach_saturation_percent = 30
breadth_saturation = 8
test_gap_saturation = 4
flag_points = { packaging_changed = 2 }

[tool.prscope.risk.weights]
direct_reach = 30
transitive_reach = 20
hub_position = 10
change_breadth = 10
test_gap = 15
structural_flags = 15
"""
    )
    assert (config.source, config.diagnostics) == (SOURCE, ())
    assert config.roots.source_roots == ("src", "lib")
    assert [(p.name, p.roots) for p in config.roots.projects] == [("api", ("services/api/src",))]
    assert config.roles.test_patterns == ("test_*.py", "spec/**")
    assert config.index.exclude == ("generated/**",)
    assert config.ingest.max_file_bytes == 500_000
    assert config.related.max_conftest_tests == 50
    risk = config.risk
    assert risk.weight("direct_reach") == 30 and risk.weight("hub_position") == 10
    assert (risk.direct_saturation, risk.reach_min_denominator) == (16, 50)
    assert (risk.reach_saturation_percent, risk.breadth_saturation) == (30, 8)
    assert risk.test_gap_saturation == 4
    assert risk.points_for("packaging_changed") == 2
    assert risk.points_for("import_no_longer_resolves") == 8  # unspecified: default


@pytest.mark.parametrize(
    ("text", "detail"),
    [
        ("[tool.prscope]\nexlude = []\n", "exlude"),  # unknown key (a typo)
        ("[tool.prscope.risk]\ncolour = 1\n", "risk.colour"),
        ("[tool.prscope]\nmax_file_bytes = true\n", "max_file_bytes"),  # bool is not an int
        ("[tool.prscope]\nmax_file_bytes = 25.0\n", "max_file_bytes"),  # nor is a float
        ("[tool.prscope]\nmax_file_bytes = 0\n", "max_file_bytes"),
        ("[tool.prscope]\nmax_file_bytes = 10000000000\n", "max_file_bytes"),  # absurd
        ("[tool.prscope]\nmax_conftest_tests = -1\n", "max_conftest_tests"),
        ("[tool.prscope]\nmax_conftest_tests = 1001\n", "max_conftest_tests"),  # ADR-0029
        (
            "[tool.prscope]\nsource_roots = [" + ", ".join(f'"r{i}"' for i in range(65)) + "]\n",
            "source_roots",
        ),
        (
            '[[tool.prscope.projects]]\nname = "' + "n" * 129 + '"\nroots = ["a"]\n',
            "projects",
        ),
        ('[tool.prscope]\nsource_roots = "src"\n', "source_roots"),
        ('[tool.prscope]\nsource_roots = ["../up"]\n', "source_roots"),
        ('[tool.prscope]\nsource_roots = ["/abs"]\n', "source_roots"),
        ('[tool.prscope]\ntest_patterns = ["a/b/**"]\n', "test_patterns"),
        ("[tool.prscope]\nexclude = [1]\n", "exclude"),
        ('[[tool.prscope.projects]]\nname = ""\nroots = ["a"]\n', "projects"),
        ('[[tool.prscope.projects]]\nname = "a"\nroots = ["a"]\nextra = 1\n', "projects"),
        ("[tool.prscope.risk]\ndirect_saturation = 0\n", "risk.direct_saturation"),
        ("[tool.prscope.risk]\nreach_saturation_percent = 101\n", "risk.reach_saturation_percent"),
        ("[tool.prscope.risk]\nflag_points = { packaging_changed = -2 }\n",
         "risk.flag_points.packaging_changed"),
        ("[tool.prscope.risk]\nflag_points = { new_flag = 2 }\n", "risk.flag_points.new_flag"),
        ('[tool]\nprscope = "on"\n', "tool.prscope"),
        ("[tool.prscope]\nrisk = 3\n", "risk"),
        ("[tool.prscope]\nfollow_bases = [\"heuristic\"]\n", "follow_bases"),  # fixed (ADR-0006)
        ("[tool.prscope.risk]\nmedium_at = 20\n", "risk.medium_at"),  # fixed (SPEC §5 F5)
    ],
)  # fmt: skip
def test_each_invalid_value_is_named_and_falls_back(text: str, detail: str) -> None:
    config = _cfg(text)
    assert _invalid(text) == [detail]
    assert config.risk.medium_at == 30 and config.ingest.max_file_bytes == 1_000_000


@pytest.mark.parametrize(
    "weights",
    [
        "{ direct_reach = 0, transitive_reach = 0, hub_position = 0, change_breadth = 0, "
        "test_gap = 0, structural_flags = 0 }",  # sums to 0
        "{ direct_reach = 25 }",  # not all six
        "{ direct_reach = -5, transitive_reach = 50, hub_position = 15, change_breadth = 10, "
        "test_gap = 15, structural_flags = 15 }",  # negative
        "{ direct_reach = 25, transitive_reach = 20, hub_position = 15, change_breadth = 10, "
        "test_gap = 15, structural_flags = 15, extra = 0 }",  # unknown factor
    ],
)
def test_invalid_weights_reject_the_whole_table(weights: str) -> None:
    text = f"[tool.prscope.risk]\nweights = {weights}\ndirect_saturation = 8\n"
    config = _cfg(text)
    assert _invalid(text) == ["risk.weights"]
    assert config.risk.weights == DEFAULT_RISK.weights  # never renormalised
    assert config.risk.direct_saturation == 8  # other keys still apply


@pytest.mark.parametrize(
    ("data", "detail"),
    [
        (b"[tool.prscope\n", "TOMLDecodeError"),
        (b"\xff\xfe[tool.prscope]\n", "UnicodeDecodeError"),
        (b"x = " + b"[" * 300_000 + b"]" * 300_000 + b"\n", "max_config_bytes"),
        (b"x = " + b"[" * 50_000 + b"]" * 50_000 + b"\n", "RecursionError"),
    ],
)
def test_an_unreadable_file_means_defaults_with_a_warning(data: bytes, detail: str) -> None:
    config = load(data, SOURCE)
    assert [(d.code, d.detail) for d in config.diagnostics] == [(Code.CONFIG_UNREADABLE, detail)]
    assert (config.source, config.risk) == ("defaults", DEFAULT_RISK)


def test_the_size_cap_comes_from_policy() -> None:
    small = IngestPolicy(max_config_bytes=10)
    config = load(b"[tool.prscope]\nexclude = []\n", SOURCE, small)
    assert [d.detail for d in config.diagnostics] == ["max_config_bytes"]


def test_a_long_unknown_key_is_capped_in_the_diagnostic() -> None:
    text = "[tool.prscope]\n" + "k" * 300 + " = 1\n"
    (detail,) = _invalid(text)
    assert len(detail) == 128


def test_changed_keys_compare_only_tool_prscope() -> None:
    base = (
        b'[project]\nname = "a"\n'
        b"[tool.prscope]\nexclude = []\n[tool.prscope.risk]\ndirect_saturation = 8\n"
    )
    head = (
        b'[project]\nname = "b"\n'
        b'[tool.prscope]\nexclude = ["x"]\n'
        b"[tool.prscope.risk]\ndirect_saturation = 8\nbreadth_saturation = 4\n"
    )
    assert changed_keys(base, head) == ("exclude", "risk.breadth_saturation")
    assert changed_keys(base, base.replace(b'"a"', b'"z"')) == ()
    assert changed_keys(None, None) == ()
    assert changed_keys(None, b"[tool.prscope]\nexclude = []\n") == ("exclude",)
    assert changed_keys(base, b"[tool.prscope\n") == ("tool.prscope",)  # head unreadable


def test_the_key_lists_are_the_keys_load_reads() -> None:
    """CONFIG_KEYS and RISK_KEYS come from load()'s own checks (the site's configuration page
    is made from them): every listed key is accepted with a valid value, and no other key is."""
    valid_top = {
        "exclude": '["build/**"]',
        "max_conftest_tests": "10",
        "max_file_bytes": "1000",
        "projects": '[{ name = "a", roots = ["src"] }]',
        "source_roots": '["src"]',
        "test_patterns": '["test_*.py"]',
        "risk": "{}",
    }
    valid_risk = {
        "breadth_saturation": "8",
        "direct_saturation": "8",
        "flag_points": "{}",
        "reach_min_denominator": "8",
        "reach_saturation_percent": "50",
        "test_gap_saturation": "2",
        "weights": (
            "{ direct_reach = 25, transitive_reach = 20, hub_position = 15, "
            "change_breadth = 10, test_gap = 15, structural_flags = 15 }"
        ),
    }
    assert set(CONFIG_KEYS) == set(valid_top)
    assert set(RISK_KEYS) == set(valid_risk)
    for key, value in valid_top.items():
        config = load(f"[tool.prscope]\n{key} = {value}\n".encode(), "cli")
        assert config.diagnostics == (), key
    for key, value in valid_risk.items():
        config = load(f"[tool.prscope.risk]\n{key} = {value}\n".encode(), "cli")
        assert config.diagnostics == (), key
    unknown = load(b"[tool.prscope]\nnot_a_key = 1\n", "cli")
    assert [d.code.value for d in unknown.diagnostics] == ["config-invalid"]
