# PRScope

PRScope will be an open-source GitHub Action and Python CLI that statically analyses a pull request's import graph and reports its potential blast radius (affected modules, related tests and an explainable impact score) in a single, self-updating pull-request comment.

> **Pre-release: under active construction, not ready for use. The actions and their inputs will change.**

**Website:** <https://asparagusd.github.io/PRScope/> (documentation and a live demo; it shows the same pre-release notice until v0.1.0).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/explorer-night.png">
  <img alt="The PRScope explorer on PRScope's own change 50edf97..3541022: modules on rings by hops from the 12 changed files, and the three-import path of src/prscope/reporting/changes.py drawn back to the change, each leg confirmed." src="docs/media/explorer-day.png">
</picture>

*The explorer on one of PRScope's own changes (the [demo](https://asparagusd.github.io/PRScope/demo/) has it live). Made with `node web/scripts/readme-media.mjs`.*

The product specification is in [docs/SPEC.md](docs/SPEC.md).

**What exists so far:**
- **The design:** docs/architecture/ and the ADRs in docs/adr/.
- **The scaffold:** a uv project for the `prscope` package, which needs Python 3.11 or newer and has no runtime dependencies.
- **One command for the checks:** `python tools/dev.py verify`, which CI runs on Linux and Windows.
- **A walking skeleton:** `prscope analyze --base <commit> --head <commit>` writes a report.json and a Markdown placeholder. Both say "incomplete", because no analysis stage is implemented yet.

Nothing analyses a pull request yet. Progress is tracked in [docs/PROGRESS.md](docs/PROGRESS.md).

Licensed under the [MIT License](LICENSE).
