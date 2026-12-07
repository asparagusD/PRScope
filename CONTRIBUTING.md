# Contributing to PRScope

Thank you for helping. PRScope reports the *potential* impact of a pull request from its imports, without running any code from it. Every change has to keep that promise. The rules below are how this repository keeps it.

## Before you start

- **Read the hard constraints** in [CLAUDE.md](CLAUDE.md) (static only, untrusted input, honest impact, deterministic output, least privilege, no runtime dependencies, layers) and the product specification in [docs/SPEC.md](docs/SPEC.md), as amended by [docs/SPEC_AMENDMENTS.md](docs/SPEC_AMENDMENTS.md).
- **Open an issue first** for anything larger than a fix, so the design can be agreed before the code. Report security problems privately, as [SECURITY.md](SECURITY.md) says, never in an issue.
- **Words matter.** PRScope says "potentially affected", "depends on" and "imports". It never says that a change will break something, and never says that a test covers it. The score is "potential change impact", never a risk of failure.

## Set up

You need Python 3.11 or newer, [uv](https://docs.astral.sh/uv/), git, and Node.js 24 (the version in `web/.nvmrc`) for the explorer and the site.

```shell
uv sync
npm --prefix web ci
```

## The one command

```shell
python tools/dev.py verify
```

It runs, in order: ruff check, ruff format --check, mypy, pytest, the static-only scan, the repo-graph check, the workflow checks (actionlint, zizmor and the repository's own rules), the web checks (`npm --prefix web run verify`) and the explorer in a browser. It must pass before every commit, and CI runs the same command. To skip the web checks while you work on Python only, set `PRSCOPE_SKIP_WEB=1`; CI does not skip them.

## Commits

One logical change per commit, with its tests in the same commit, and about 200 changed lines at most (split a larger one into a and b). Stage explicit paths (`git add <path>`), never `git add -A`. The message has this shape:

```text
<type>(<scope>): <imperative summary, at most 72 characters>

Chunk: C<n>.<m>
What:
- ...
Why:
- ...
Alternatives:
- ...
How verified:
- ...
Notes:
- ...
```

- **Types:** feat fix refactor test docs style chore build ci perf.
- **Scopes:** the list in [CLAUDE.md](CLAUDE.md), for example `parse`, `resolve`, `report`, `web` or `docs`.
- **How verified** quotes the commands you ran and their summary lines. Never claim something works unless you ran it.
- **Alternatives** names what else you considered and why it lost. A choice that is hard to reverse, crosses modules, touches security, changes what a report claims, changes a policy value or adds a dependency gets an ADR in [docs/adr/](docs/adr/) instead.

## The repo graph

[docs/repo-graph/REPO_MAP.md](docs/repo-graph/REPO_MAP.md) maps every file in this repository, with its purpose and its imports, and the graph check refuses an edge that breaks a layer (for example `analysis/` importing `git/`). It is a development tool, not the product.

- Before editing a file, look it up: `python tools/dev.py graph-query <file>`.
- After adding, removing or renaming a file, or changing its imports, add its purpose to `docs/repo-graph/purposes.json`, run `python tools/dev.py graph` and commit the result with the change.
- `python tools/dev.py graph-check` fails when the map is stale; `verify` runs it.

## Adding a fixture

Tests never read a checked-in repository. Each fixture is a small git history built in code from a base tree and a list of edits (A33).

1. Add a `Fixture` to [tests/support/catalogue.py](tests/support/catalogue.py): a name, the `base` files as bytes, the `head` edits (`Add`, `Modify`, `Delete`, `Rename`, `AddSymlink`), and `expected` facts. List it in `CATALOGUE` at the end of the file.
2. `expected` holds only what the fixture itself determines: the changed paths and kinds that git reports, and the blast radius the fixture is built to have. A test must never need the engine to know something that is not in the fixture.
3. Write the test against the fixture with the `repo` fixture from [tests/conftest.py](tests/conftest.py), for example `analyze(AnalyzeRequest(built.path, built.base, built.head))`.
4. To keep the fixture's full output as a golden, add its name to `CASES` in [tests/support/goldens.py](tests/support/goldens.py), then write the files and read every line of them before you commit:

   ```shell
   uv run python tools/dev.py goldens --update <case>
   ```

   Golden files change only on purpose. A diff in one is a change in what PRScope tells its users.

## The explorer and the site

They live in `web/` (Svelte 5 and Astro). They read only `report.json` through its schema, make no network request, and honour reduced motion. Look at a change in a browser at 390, 1024 and 1440 pixels wide in both themes before you send it.

## Licence

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE).
