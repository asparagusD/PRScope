# Changelog

All notable changes to PRScope are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/). Until 1.0.0, a minor version may change the report schema, the comment and the action inputs.

## [0.1.0] - 2026-12-08

The first release. Pin the actions by the full commit SHA of the `v0.1.0` tag.

**Release gates.** G0 to G6 passed. G7 (fidelity to the design handoff) and G8 (final acceptance) did not pass, and the maintainer skipped both. What is open is tracked as issues: #15 and #16, and #27 to #30. [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md) and docs/TEST_REPORT.md give the evidence.

### Analysis

- Reads both snapshots (the merge-base and the head) from git objects only, never the working tree. Paths are read NUL-separated; symbolic links and submodules are skipped; files over the size limit and trees over the file cap are reported, not read.
- Parses Python with `ast` only, with limits on file size, nesting depth and import count. Nothing from the analysed repository is imported, installed or run.
- Resolves absolute and relative imports against source roots, with defaults for `src/` and flat layouts, monorepo projects, namespace packages and package `__init__` re-exports. Every edge carries a basis: confirmed, conditional (inside `try`, `if TYPE_CHECKING` or a function, or an ambiguous target), heuristic or not analysed.
- Finds the blast radius by reverse traversal from the changed files: direct and transitive dependents, each with its hops, the shortest chain and the basis of its weakest edge. Deleted and renamed modules keep their importers.
- Relates test files to the change by import (to a changed or an affected module) and by file name (heuristic, reported but never traversed), notes changed `conftest.py` files, and lists changed modules that no test imports.
- Reports findings: an import that no longer resolves, an import dropped in the change, a changed package `__init__`, a packaging file, `[tool.prscope]` changed in the pull request, a parse failure or a dynamic import in a changed file.
- Scores a potential change impact from 0 to 100 from six factors (direct reach, transitive reach, hub position, change breadth, test gap, structural flags) and two floors. Every factor is shown with its value, cap, weight and points. The weights are uncalibrated, and the score is not the chance of a defect.
- Reads its configuration from `[tool.prscope]` in the merge-base's `pyproject.toml`, so a pull request cannot change how it is scored. Invalid keys fall back to their defaults with a warning.
- Gives the same report, byte for byte, for the same commits and configuration (with the same PRScope, Python minor and git versions).

### Outputs

- `report.json`, versioned by its own JSON Schema (schema 1.1), with size bounds on every list; all other outputs are rendered from the validated report.
- One pull-request comment, created once and then edited: the verdict and the reach of the change, the findings, the changed files, the affected modules with their basis, the related tests, the score with every factor, a graph of the nearest dependents and the limitations, within GitHub's comment size.
- The same report in the job summary.
- An explorer: one self-contained HTML file (uploaded as a workflow artifact) that draws the change as rings of hops, with a list view, the score, the tests and the key. It makes no network request and works with a keyboard and with reduced motion.

### GitHub Actions

- `actions/analyze` and `actions/publish`, used by two example sets: a fork-safe pair (`pull_request` with a read-only token, then `workflow_run` with `pull-requests: write`) and a simple single workflow for repositories without fork pull requests. `pull_request_target` is never used.
- The publish half checks out nothing, verifies the analyze run through the API (workflow path, head commit, repository, branch, an unchanged pull request), validates the artifact, and posts a notice instead of a report when a pull request changes `.github/` or the run left no usable report.
- An optional gate example that fails a check when the impact level reaches one the repository chooses. The analyze and publish workflows never fail on the score.

### Release

- Each `vX.Y.Z` tag runs the standard checks, builds a reproducible wheel and sdist, and checks them. The check installs the wheel into a clean environment, runs it, and confirms it holds `src/prscope` byte for byte with no runtime dependency. The release then publishes the wheel, the sdist and `SHA256SUMS`, and moves the `v0` tag to the release commit. Pin the actions by the release's full commit SHA; `@v0` is convenient but can be moved.

### Command line

`prscope analyze`, `changes`, `imports`, `graph`, `why`, `explain-risk`, `render`, `validate`, `gate`, `publish` and `publish-run`, with no runtime dependency beyond Python 3.11 or newer and git.

### Known limitations

Dynamic imports, plugins and framework registration are not traced; `sys.path` changes, import hooks, `.pth` files and stub files are not modelled; the pull request is compared with its merge-base, not the latest base. Every report prints these lines and any problem its own analysis met. Open issues are tracked on GitHub.

[0.1.0]: https://github.com/asparagusD/PRScope/releases/tag/v0.1.0
