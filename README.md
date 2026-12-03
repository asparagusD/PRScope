# PRScope

PRScope will be an open-source GitHub Action and Python CLI that statically analyses a pull request's import graph and reports its potential blast radius (affected modules, related tests and an explainable impact score) in a single, self-updating pull-request comment.

> **Pre-release: under active construction, not ready for use. The actions and their inputs will change.**

The product specification is in [docs/SPEC.md](docs/SPEC.md).

**What exists so far:** the design (docs/architecture/ and the ADRs in docs/adr/) and the first scaffold: a uv project for the `prscope` package (Python 3.11 or newer, no runtime dependencies), its empty layer packages and a `prscope --version` command. Nothing analyses a pull request yet. Progress is tracked in [docs/PROGRESS.md](docs/PROGRESS.md).

Licensed under the [MIT License](LICENSE).
