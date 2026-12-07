# PRScope

> **Pre-release: not released yet.** The install steps below will work from v0.1.0. Until then, the actions are pinned to a pre-release commit, and their inputs and the report may still change.

PRScope is a GitHub Action and a Python command line that reads a pull request's Python imports, without running any of its code, and finds the modules and tests that depend on what changed. It posts one comment on the pull request and keeps it up to date: who imports the change, through which chain and on what basis, which tests are related, and a 0–100 *potential change impact* with every factor shown.

<img alt="PRScope: How far does this pull request reach? Static import analysis for Python pull requests. Open source, no server. Beside it, the explorer's plot of one change: 12 changed files at the centre, 29 modules one import away, 5 at two hops and 3 at three, and the three-import chain from model/policy.py out to reporting/changes.py." src="web/site/public/social-image.png" width="640">

**Website:** <https://asparagusd.github.io/PRScope/> has the documentation and a live demo.

## What it looks like

A real comment, posted by the fork-safe workflows on a pull request in PRScope's test repository that changes the hub module `auth.py` (the image is GitHub's own HTML for the comment, cut after the related tests):

<img alt="A PRScope comment on a test pull request that modifies src/auth.py: Potential change impact 37/100, Medium; 3 modules depend on a changed file directly and 3 more through them; 4 test files are related, all by import. Below the disclaimer and a summary table, the changed file, three directly affected modules each importing src/auth.py on line 1 (confirmed), three transitively affected modules with their hops and chain, and four related tests with their relation and basis." src="docs/media/comment.png" width="720">

The explorer is a single HTML file that each run uploads as an artifact. It draws the same report as rings of hops around the change:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/explorer-night.png">
  <img alt="The PRScope explorer on PRScope's own change 50edf97..3541022: modules on rings by hops from the 12 changed files, and the three-import path of src/prscope/reporting/changes.py drawn back to the change, each leg confirmed." src="docs/media/explorer-day.png">
</picture>

## Quick start

Copy two workflow files into `.github/workflows/` on your default branch. Together they are the fork-safe set:

- **[prscope-analyze.yml](examples/fork-safe/prscope-analyze.yml)** runs on `pull_request` with `contents: read` only. A pull request from a fork gets a read-only token and no secrets. It writes the report to the job summary and uploads it.
- **[prscope-publish.yml](examples/fork-safe/prscope-publish.yml)** runs on `workflow_run` from the default branch with `pull-requests: write` and `actions: read`. It checks nothing out. It verifies the analyze run, validates the report and posts the comment.

```yaml
# .github/workflows/prscope-analyze.yml (abridged; copy the whole file)
name: PRScope analyze
on:
  pull_request:
    types: [opened, synchronize, reopened]
permissions: {}
jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: asparagusD/PRScope/actions/analyze@17f49f94d272097acfae6c6e00500d91ab68256c # C13.3 pre-release
```

```yaml
# .github/workflows/prscope-publish.yml (abridged; copy the whole file)
name: PRScope publish
on:
  workflow_run:
    workflows: [PRScope analyze]
    types: [completed]
permissions: {}
jobs:
  publish:
    if: github.event.workflow_run.event == 'pull_request'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: read
      pull-requests: write
    steps:
      - uses: asparagusD/PRScope/actions/publish@17f49f94d272097acfae6c6e00500d91ab68256c # C13.3 pre-release
        with:
          analyze-workflow-path: .github/workflows/prscope-analyze.yml
```

- **Pins.** Pin each action by the full commit SHA of a release, with the version in a comment: `@<40-hex sha> # v0.1.0`. The pins above are a pre-release commit until v0.1.0 is tagged.
- **The `v0` tag.** `@v0` also works and follows every 0.x release, which is convenient but weaker. A tag can be moved, so whoever controls this repository decides what runs in your workflow. A full SHA cannot change. Never pin by branch.
- **When comments start.** GitHub runs `workflow_run` workflows only from the default branch, so comments start once both files are there. Until then, every run's job summary holds the report.

**A simpler set, with less protection.** For a repository that never takes pull requests from forks, one workflow can analyse and post: [examples/simple/prscope.yml](examples/simple/prscope.yml). One job then holds the pull request's files and a write token at the same time, and fork pull requests get no comment. Prefer the fork-safe set.

**An optional gate.** [examples/gate/prscope-gate.yml](examples/gate/prscope-gate.yml) fails a check when the impact level reaches one you choose. That is your policy, not PRScope's verdict, and the comment is posted either way.

## What the report means

**Basis.** Every link carries the reason PRScope believes it. A chain is only as strong as its weakest link, and nothing upgrades a basis.

| Basis | Meaning |
|---|---|
| confirmed | A statically resolved import that always runs. |
| conditional | Resolved, but inside `try`, `if TYPE_CHECKING` or a function, or the target is ambiguous. |
| heuristic | Inferred from a file name, not from an import. Reported, never followed further. |
| not analysed | The file could not be parsed, was skipped, or was beyond a limit. |

**Hops.** A module at 1 hop imports a changed file directly. A module at 2 hops imports one of those, and so on outward. The comment names each module's chain: "2 hops via `src/users.py` to `src/auth.py`".

**Related tests.** A test file is related when it imports a changed or affected module, or when its name matches a changed module (heuristic). Related does not mean the test exercises the changed code. Changed modules that no test imports are listed separately.

**Findings** are single facts worth a reviewer's attention. Examples are an import that no longer resolves, a changed package `__init__.py` with dependents, a changed packaging file, `[tool.prscope]` changed in the pull request, a changed file that cannot be parsed, and a dynamic import in a changed file.

**The score.** The potential change impact sums six factors: direct reach, transitive reach, hub position, change breadth, test gap and structural flags. It goes from 0 to 100: low below 30, medium from 30, high from 60. The comment shows each factor with its value, cap, weight and points, and why it scored.
- The score describes how far the change reaches through imports.
- It is not the chance that the change contains a defect, not a judgement of code quality, and not advice to merge or not.
- Its weights are uncalibrated: no defect data was used to choose them.

## What it cannot see

PRScope reads imports, not behaviour. A module it lists is *potentially* affected, not necessarily broken. A module it does not list may still depend on the change in ways imports do not show. Every report prints these limitations, plus each problem its own analysis met:

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported:
  - `sys.path` or `sys.modules` changes;
  - `.pth` files, import hooks, editable installs, `PYTHONPATH`;
  - `pkgutil` and `pkg_resources` namespace declarations;
  - computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`;
  - plugin entry points;
  - lazy imports switched on outside the source;
  - framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names);
  - stub files (`.pyi`) and compiled extensions.

## Configuration

You need none to start. PRScope reads `[tool.prscope]` from `pyproject.toml` **at the merge-base**, so a pull request cannot change how it is scored; the report says when one tries. An invalid key keeps its default and is named in the limitations.

| Key | Default | What it does |
|---|---|---|
| `source_roots` | unset | Directories that import names resolve against, in order. Unset: `src` is a root when it holds `.py` files and has no `src/__init__.py`, and the repository root is always last. |
| `projects` | none | Named groups of roots for a monorepo. A file's imports search its own project's roots first, then the shared roots, then the repository root; never another project's. |
| `test_patterns` | `test_*.py`, `*_test.py`, `tests.py`, `tests/**`, `test/**` | File-name patterns that make a file a test. Setting it replaces the defaults. |
| `exclude` | none | Path patterns PRScope does not read at all. |
| `max_file_bytes` | 1,000,000 | A Python file larger than this is not parsed and is named as not analysed. |
| `max_conftest_tests` | 200 | The most tests listed under one changed `conftest.py`. |
| `risk` | the documented defaults | Weights (six whole numbers that sum to 100), saturation points and flag points of the score. |

- **Monorepos and other layouts.** A monorepo, or any repository that imports its code from a directory other than `src` or the root, needs explicit `source_roots` or `projects`. The report prints `roots-suspect` when the roots look wrong.
- **Changing test patterns.** To also count `*_tests.py` files, list them with the defaults you keep: `test_patterns = ["test_*.py", "*_test.py", "*_tests.py", "tests.py", "tests/**", "test/**"]`. To stop treating a Django-style `tests.py` as a test, leave it out of the list.

The [configuration reference](https://asparagusd.github.io/PRScope/docs/configuration/) lists every key with its range.

## Security model

PRScope treats everything in a pull request as hostile: file contents, paths, branch names, titles and its own uploaded artifacts.
- It parses Python with `ast` as text and never imports, installs or runs the analysed code.
- It never uses `pull_request_target` and needs no secret.
- The job that writes the comment checks nothing out. It renders only from a strictly validated `report.json`, and it posts only after confirming through the API that the report belongs to the pull request's current head.
- A pull request that changes `.github/` gets a notice instead of a report.
- Every string is escaped for where it goes.
- Actions are pinned by full commit SHA.

The [security model](https://asparagusd.github.io/PRScope/docs/security/) and [SECURITY.md](SECURITY.md) have the details and how to report a vulnerability.

## On your laptop

The command line needs Python 3.11 or newer and git, and has no other runtime dependency. Run it from a clone of the repository you want to analyse. With [uv](https://docs.astral.sh/uv/), pinned to the same commit as the actions:

```shell
uv tool install git+https://github.com/asparagusD/PRScope@17f49f94d272097acfae6c6e00500d91ab68256c
prscope --version
# prscope 0.1.0.dev0
```

Each release also carries the wheel, the sdist and a `SHA256SUMS` file. Run the installed `prscope` command, or `python -I -m prscope`; never plain `python -m prscope` from inside a repository you are analysing, because that puts its files on the import path.

Commits are given as full ids. For example, in a clone of PRScope, on one of its own changes:

```shell
BASE=$(git rev-parse 50edf97) HEAD=$(git rev-parse 3541022)
prscope analyze --base "$BASE" --head "$HEAD" --markdown comment.md --html explorer.html --json report.json
# analysed 164 modules, 37 potentially affected, impact 68/100 HIGH
prscope why src/prscope/reporting/changes.py --base "$BASE" --head "$HEAD"
# src/prscope/reporting/changes.py is potentially affected: 3 imports from a changed file, basis confirmed.
#   src/prscope/reporting/changes.py:16 imports src/prscope/model/report.py (import, confirmed)
#   src/prscope/model/report.py:21 imports src/prscope/model/report_schema.py (import, confirmed)
#   src/prscope/model/report_schema.py:23 imports src/prscope/model/policy.py (import, confirmed)
# src/prscope/model/policy.py is changed (modified).
```

`prscope explain-risk` shows how the score was computed. `prscope graph --at <commit> --explain <file>` shows how each import of one file resolves. `prscope --help` lists every command, and the [command-line reference](https://asparagusd.github.io/PRScope/docs/cli/) has each one's help.

## How it was built

- **Design first.** It started from a specification ([docs/SPEC.md](docs/SPEC.md), amended in [docs/SPEC_AMENDMENTS.md](docs/SPEC_AMENDMENTS.md)), an architecture ([docs/architecture/](docs/architecture/)) and decision records ([docs/adr/](docs/adr/)). The explorer, the site and the comment come from a design handoff ([design/HANDOFF_SUMMARY.md](design/HANDOFF_SUMMARY.md)) with a fixed mark grammar: dashed for conditional, dotted for heuristic, hatched for not analysed.
- **Tests.** Small git histories are built in code as fixtures, and golden files hold every rendered output. Property tests check the traversal against an oracle.
- **Gates.** A static-only scan forbids executing analysed code. A repository map checks the layers. Workflow linters run, and every action is pinned by SHA.
- **Reviews.** Accessibility, performance and security reviews are recorded in [docs/TEST_REPORT.md](docs/TEST_REPORT.md) and [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md).
- **Progress.** Each step is logged in [docs/PROGRESS.md](docs/PROGRESS.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md): the one command that runs every check, the commit format, the repository map and how to add a fixture. If a result looks wrong, open an issue with `prscope why` or `prscope graph --explain` output.

## Licence

[MIT](LICENSE).
