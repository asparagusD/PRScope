---
title: Configuration
order: 30
summary: Every key PRScope reads from the [tool.prscope] table of pyproject.toml, with its default and range. The tables below are generated from the loader and the policy, so they cannot drift.
section: Reference
---

PRScope reads its settings from the `[tool.prscope]` table of the repository's root `pyproject.toml`. It takes that file from the **merge-base**, the commit the pull request branches from, so a pull request cannot change how it is analysed or scored. When a pull request changes the table, the report says so with a `config-changed-in-pr` finding, and the merge-base's values are still the ones applied.

You need no configuration to start. Every key has a default.

## How values are checked

Configuration is strict but never fatal:

- Each key is checked on its own. An unknown key, a wrong type, or a value out of range gives one `config-invalid` warning that names the key, and that key keeps its default. Whole numbers are whole: `true` and `1.5` are not numbers here.
- A file that cannot be read (too large, not UTF-8, not TOML) gives one `config-unreadable` warning, and every default is used.
- `risk.weights` is all or nothing: it names all six factors with whole numbers that sum to exactly 100, or the whole table is refused. Weights are never rescaled to fit.

Both warnings are printed in the report's limitations.

## A small example

PRScope's own repository uses three keys:

```toml
[tool.prscope]
source_roots = ["src", "tests"]
test_patterns = ["tests/**"]
exclude = ["tools/**", "web/**"]
```

## [tool.prscope]

[[figure:config:tool.prscope]]

## [tool.prscope.risk]

These keys tune the [impact score](../impact-score/). The defaults are the values the score is documented with. Changing them changes what the number means for your repository. Every report's factor table shows the weights it used, and the explorer's full score table says when they are not the defaults.

[[figure:config:tool.prscope.risk]]

## Fixed values

These are part of what the report claims, so they cannot be configured. A key for any of them is refused with `config-invalid`.

[[figure:config-fixed]]

## Trying a configuration locally

To see what a configuration does before you commit it, point the command line at a file:

```shell
uv run prscope analyze --base "$BASE" --head "$HEAD" --config pyproject.toml --markdown comment.md
```

With `--config`, the table comes from that file instead of the merge-base. The [command-line reference](../cli/) lists every option.
