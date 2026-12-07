# PRScope architecture

Status: design, C1.1 · Decisions **D<n>** are recorded in docs/adr/ (ADR-00nn decides Dnn, C1.6). Amendments **A<n>** are in [SPEC_AMENDMENTS.md](../SPEC_AMENDMENTS.md).
Citations: `SPEC §n` is docs/SPEC.md, `HC<n>` is a hard constraint in CLAUDE.md (1 static only … 8 nothing unverified).

## 1. Summary

PRScope is a Python package with no runtime dependencies (HC6, A10), plus two composite GitHub Actions (A13). On a pull request, an unprivileged **analyze** job reads two immutable snapshots of the repository from git objects: the merge-base and the head (A1, ADR-0002, ADR-0003). It parses the head, and the merge-base versions of the changed files, with `ast` only (HC1, ADR-0007), and builds the internal import graph. It then walks the graph in reverse from the changed files and writes one versioned, validated `report.json` (A8, ADR-0011). The job also writes the report to the job summary (A9) and uploads it as an artifact. A separate **publish** job, triggered by `workflow_run`, has the only write permission. It never sees pull-request code: it validates the artifact, renders the Markdown itself and creates or edits one comment (A2, ADR-0012). A single-file HTML explorer and a static site are built from the same design system and read nothing but `report.json` (A11). No server of ours exists anywhere (HC6).

```mermaid
flowchart LR
  author([PR author]) -->|pushes| repo[(GitHub repository<br/>git objects)]
  reviewer([Reviewer]) -->|reads| comment[PR comment<br/>one, edited in place]
  reviewer -->|downloads, opens offline| explorer[Explorer artifact<br/>single HTML file]
  repo -->|pull_request| analyze[Actions: analyze job<br/>contents: read]
  analyze -->|report.json artifact| publish[Actions: publish job<br/>workflow_run]
  analyze -->|job summary| summary[Run summary page]
  analyze -->|artifact| explorer
  publish -->|REST, GITHUB_TOKEN| comment
  nope["✕ PRScope server, database, telemetry, LLM: none exist"]:::none
  classDef none stroke-dasharray:6 4,color:#888,fill:none
```

## 2. Containers

```mermaid
flowchart TB
  subgraph pkg["Python package src/prscope (zero runtime deps)"]
    cli[cli] --> pipeline[pipeline]
    cli --> reporting[reporting: markdown, html, summary]
    cli --> github[github]
    cli --> gitl[git]
    pipeline --> gitl
    pipeline --> analysis[analysis]
    pipeline --> config[config]
    pipeline --> model[model: types, policy, report schema]
    config --> analysis
    analysis --> model
    reporting --> model
    github --> model
    gitl --> model
  end
  subgraph actions["Composite actions"]
    a1[actions/analyze] --> cli
    a2[actions/publish] --> cli
  end
  subgraph web["web/ workspace (build time only)"]
    explorer[src/explorer] --> plot[src/plot]
    plot --> ui[src/ui]
    plot --> motion[src/motion]
    plot --> styles[src/styles]
    explorer -->|built to one file| tmpl[(package data:<br/>explorer template)]
    site[site] --> plot
  end
  reporting --> tmpl
```

| Container | Responsibility | Must never |
|---|---|---|
| `cli` | argparse, one subcommand per feature (A17), exit codes, logging setup; calls the renderers and the publisher; appends the job summary to `GITHUB_STEP_SUMMARY` | contain analysis logic; print a token |
| `pipeline` | wire git → analysis → report; turn every failure into a diagnostic | read the network or the working tree |
| `config` | read `[tool.prscope]` from pyproject.toml bytes the git layer gives it (ADR-0010); pure | read a file from disk itself; run anything from the TOML |
| `git` (`runner.py`, readers) | the only `subprocess` user (HC1): diff, merge-base, ls-tree, `cat-file --batch`, NUL-parsed | use a shell, read the working tree, follow a symlink or submodule |
| `analysis` | pure stages: parse, resolve, graph, blast radius, test impact, risk | import `git`, `github`, `reporting`, `subprocess`, sockets (rules.json) |
| `model` | frozen dataclasses, the policy module (every limit and weight), the report schema and validator | do I/O |
| `reporting` | pure renderers report → Markdown, report → HTML; the escaping functions | import anything but `model` and the stdlib; add a fact that is not in the report |
| `github` | the only network user: `urllib.request` REST client, artifact download, workflow-run checks, comment find/create/edit | log headers or the token; post Markdown it did not render |
| `actions/analyze` | run PRScope on pull-request data with `contents: read`, upload `report.json` and the explorer | hold a write token or a secret; run pull-request code |
| `actions/publish` | download, validate, render and publish with `pull-requests: write`, `actions: read` | check out or execute anything from the pull request |
| `web/` | Svelte components, explorer build, Astro site (ADR-0013) | make a network request; read anything but `report.json` through its schema |

## 3. The pipeline

Every stage is a pure function, except the two edges (git and GitHub), which SPEC §6 already isolates. A stage never raises past its boundary for a per-file or per-import problem: it emits a **diagnostic** and continues (SPEC §10.6). Only an invariant violation (programming error) raises, and the CLI turns that into an "analysis incomplete" report (§6 below).

| Stage | Input | Output | Failure behaviour | Serves |
|---|---|---|---|---|
| changes | `Shas(merge_base, head)`, policy | `list[ChangedFile]` sorted by path | unknown status → diagnostic `ignored-status`; bad SHA → usage error, exit 2 | SPEC §5 F1, A1 |
| snapshots | SHAs, policy limits | two `Snapshot`s: `path → BlobRef(oid, size, mode)` | symlink, submodule → diagnostic, entry dropped; excluded → dropped with no diagnostic; oversize → kept as a `not-analysed` node and never read | SPEC §5 F2 exclusions, §10.6, A18 |
| parse | `Snapshot` + blob bytes | `ParseOutcome(imports, flags, diagnostics, analysed)`, cached by blob id (DATA_MODEL.md §4, ADR-0020) | `SyntaxError`, `ValueError`, `UnicodeDecodeError`, `LookupError`, `RecursionError`, `MemoryError`, `OverflowError`, a tree deeper than `max_ast_depth`, or more than `max_imports_per_file` → a parse diagnostic (`syntax-error`, `null-bytes`, `decode-error`, `too-deep`, `too-many-imports`; any other parser exception `internal-error`; DATA_MODEL §3), file gets status `not-analysed` | SPEC §5 F2, §9 dynamic imports |
| resolve | parsed files, module index for each snapshot, policy roots | per-statement edges `(target, kind, basis, reasons, line)`, internal to `analysis` | unresolved internal, beyond top level, ambiguous → diagnostic plus the edge rules of IMPORT_RESOLUTION.md (C1.2) | SPEC §9, A4, A5 |
| graph | resolved imports | `DepGraph` (path-keyed forward and reverse adjacency, each edge with basis and kind) | none (pure); size limits are applied before this stage | SPEC §5 F2, §9 |
| blast radius | head graph with ghosts, merge-base index, changed set | `Affected(path, hops, why, basis, …)` (DATA_MODEL.md §6) | none; iterative BFS, so cycles and depth are safe | SPEC §5 F3, §9 cycles, A6 |
| test impact | affected set, test classification, policy patterns | `TestImpact(path, relation, basis, subject, via)`, `no_importing_test` and `no_related_test` (ADR-0008) | none | SPEC §5 F4, A3, A12 |
| risk | counts, policy weights | `Risk(score, level, factors, floors)` | invalid config value was already replaced by the default with a diagnostic | SPEC §5 F5, A15 |
| report | everything above, diagnostics, versions | `report.json` (canonical JSON, schema 1.1) | validator failure is a programming error: exit 1, and nothing is written | SPEC §5 F6, A8 |

> **Tradeoff: diagnostics instead of exceptions.** Gain: one hostile file cannot hide the rest of the impact (SPEC §10.6), and every gap is visible in Limitations (HC3). Pay: every stage carries a diagnostics list, and tests must assert on diagnostics as well as results. Checked: context7 `/python/cpython`: `ast.parse` on bytes keeps PEP 263 cookies, and NUL bytes raise `SyntaxError` ("source code string cannot contain null bytes").

## 4. The four invariants

| Invariant | Statement | Why a user cares | How the design enforces it | Gate |
|---|---|---|---|---|
| Static only (HC1) | Analysed code is bytes for `ast.parse`, never run, imported or installed | A hostile PR cannot run code in the maintainer's CI | git objects, not a checkout (A18); PRScope runs with `python -I` outside any PR files (A19); one subprocess module; AST self-scan in `verify` | G1, G2, G8 |
| Honest impact (HC3) | Potential impact only; every edge and mapping has a basis, nothing upgrades it; Limitations always printed | Reviewers can trust what is claimed and see what is not known | basis is a required field in model types and the schema; renderers refuse items without one; fixed wording (A15) | G4, G5, G6 |
| Determinism (HC4) | Same commits, config, PRScope version, Python minor version and git version give byte-identical outputs (A16) | A re-run never flips a comment; goldens are meaningful | sorted collections, canonical JSON, no clock, randomness or absolute paths, inputs read from immutable git objects | G3, G4, G6 |
| Least privilege (HC5) | Reading PR data needs only `contents: read`; only the job that never runs PR code can write | A compromised analysis cannot write to the repository | two workflows (A2), SHA-pinned actions, token only in an `Authorization` header, validated artifact, PR checks 0–4, `.github/` always protected and a pre-write re-read bound to the PR's `updated_at` (THREAT_MODEL.md §5.4, ADR-0062, ADR-0063) | G6, G8 |

## 5. Layer rules

These are the rules in `tools/repo_graph/rules.json`, which `graph-check` enforces:
1. `model/` and `analysis/` are pure: no `subprocess`, `socket`, `urllib`, `http`, and no `prscope.git`, `prscope.github`, `prscope.reporting` or `prscope.cli`.
2. Only `src/prscope/git/runner.py` imports `subprocess`.
3. Only `src/prscope/github/` imports `urllib` or `http.client`.
4. `reporting/` imports only `prscope.model`, `prscope.reporting` and the stdlib.
5. `tools/repo_graph/` never imports `prscope` (two implementations for the C5.5 self-check).
6. `src/` never imports `tests/`, `tools/` or `web/`.
7. `web/src/plot/` is independent of `web/src/explorer/` and `web/site/`.
8. `web/src/` never imports `web/site/`.
9. `web/src/ui/` is independent of `web/src/plot/` and `web/src/explorer/`.
10. React appears only in `web/site/src/demos/` (C12.6).
11. `gsap` appears only in `web/site/**` (ADR-0013).

Two more rules are stated here and not checked by rules.json: `web/` reads data only through the `report.json` schema (C10.1); only `pipeline` and `cli` may import both `git` and `analysis`. Rule 3 keeps its current wording: narrowing it to `urllib.request` was considered and rejected, because a stricter rule costs nothing.

## 6. Run lifecycle on GitHub

```mermaid
sequenceDiagram
  participant PR as pull_request event
  participant A as analyze job (contents: read)
  participant S as Job summary
  participant W as workflow_run
  participant P as publish job (pull-requests: write, actions: read)
  participant API as GitHub REST
  PR->>A: opened / synchronize / reopened
  A->>A: fetch objects, merge-base, analyze, validate
  A->>S: report as Markdown (always)
  A->>W: artifacts prscope-report-<attempt> (report.json) + prscope-explorer-<attempt>
  W->>P: completed (runs from the default branch's workflow file)
  P->>P: size and name check, stream report.json with a cap, strict schema validation
  P->>API: checks 0–4 (THREAT_MODEL §5.4, ADR-0017), then the PR's files
  alt every check holds, no protected path changed
    P->>API: re-read the PR: same head, same updated_at (ADR-0060, ADR-0063)
    P->>API: list comments, filter marker + bot author
    P->>API: PATCH oldest match, or POST
  else a protected path changed (.github/ always, ADR-0062)
    P->>API: trusted protected-paths notice
  else no valid artifact
    P->>API: trusted "no analysis" notice, if exactly one open PR matches this head (ADR-0017)
  else stale head or any mismatch
    P->>P: nothing is posted
  end
```

The checks (`github/run.py`): (0) the run is a `pull_request` run of the configured analyze workflow, and the PR's base branch is configured; (1) the run's conclusion is `success`, or `failure` with an incomplete report; (2) the PR is open and its head is the run's head; (3) its head repository and branch are the run's; (4) the report's head is the run's. A change under `.github/` or another protected path, or a file list at GitHub's 3,000-file cap, gets only the notice. Right before the write the PR is read again; if `updated_at` moved, the files are judged again and a third read must show the same head and `updated_at`.

- **Fork PR.** The analyze job gets a read-only token and no secrets. Checked, docs.github.com events page: "The `GITHUB_TOKEN` has read-only permissions in pull requests from forked repositories" and "secrets are not passed to the runner when a workflow is triggered from a forked repository". The job summary still works (A9). The publish job runs in the base repository with a write token. Checked: "The workflow started by the `workflow_run` event is able to access secrets and write tokens, even if the previous workflow was not." So forks get a comment, which SPEC §4 step 10 could not give them. The PR number is read from the artifact as an untrusted value and trusted only after checks 0–4 of THREAT_MODEL.md §5.4. The design does not use `workflow_run.pull_requests`, whose fork behaviour the docs read do not state.
- **Second push.** `concurrency` cancels the older analyze run. A publish run that still arrives late fails the PR verification and posts nothing, so an older report never overwrites a newer one (A20).
- **Docs-only PR.** The report says no Python files changed, gives the count of non-Python files, and still has Limitations. The comment is still updated, so it is never stale (SPEC §5 F1).
- **Analysis fails.** On an internal error the CLI exits 1, but first writes a minimal valid `report.json` with `status: "incomplete"`, the diagnostics and no findings. The analyze action uploads it with `if: always()`. The publish job then replaces the old comment with an "analysis did not complete" report, never leaving outdated impact on display (A21). If no artifact exists at all (a killed, timed-out or cancelled run), publish replaces the comment with a notice built from trusted fields only: "No analysis is available for head `<sha7>`" (ADR-0017).
- **Install timing.** Checked: `workflow_run` "will only trigger a workflow run if the workflow file exists on the default branch". So comments start after the publish workflow is merged. Until then the job summary is the output (README must say so). The job summary always ends with a "Where is the comment?" note saying this, so a first PR is never silent (pre-mortem 7).

- **The simple set.** `examples/simple/prscope.yml` is one workflow for repositories that never take fork PRs: its one job analyses the PR and holds `pull-requests: write`, so PR data and a write token share a job. Fork PRs get no comment there. The tradeoff is in THREAT_MODEL.md §5.5; the fork-safe pair below is the default.

> **Tradeoff: two workflows (ADR-0012).** Gain: no job ever combines PR data with a write token (HC5), and fork PRs get comments without `pull_request_target`. Pay: users add two workflow files (amends SPEC §14), and comments appear only once the workflow is on the default branch. An artifact handoff with strict validation is needed, and chaining is limited to three levels (checked, events page). Checked: docs.github.com events page (`pull_request`, `workflow_run`); REST artifacts page: list and download need "Actions" read, and the download URL "expires after 1 minute"; the publish job downloads with its own code, not a third-party action.

## 7. Two snapshots from git objects

The git layer reads `merge-base(base, head)` and `head` with `ls-tree -r -l -z --full-tree` (path, mode, blob id, size) and `cat-file --batch` (blob bytes). No file content is read through a working tree. The checkout is only an object store, and git runs with user and system config neutralised and PR-controlled attributes isolated (ADR-0002).

- **Determinism.** A commit's tree is immutable. The working tree is not: line-ending filters, `.gitattributes` smudging, untracked files and checkout options all change it.
- **Deleted, renamed and type-changed modules.** The merge-base index provides ghost names, and the merge-base versions of changed files show which imports they dropped. An import that resolved at the merge-base but not at head becomes a finding (ADR-0007).
- **Symlink and submodule safety.** Modes 120000 and 160000 are visible before any read, and those entries are dropped with a diagnostic. No path is ever resolved on disk, so nothing can point outside the repository (SPEC §10.6).
- **Size limits before reading.** `ls-tree -l` gives the blob size, so oversize files are never loaded.
- **Cost.** Full history must be fetched for `merge-base` (`fetch-depth: 0`), which is slow on very large repositories. A shallow fetch with `--shallow-exclude` or a deepening loop is a possible optimisation, not measured. At the merge-base only changed files are parsed (ADR-0007), and `ParseOutcome`s are cached by blob id.

> **Tradeoff: git objects over the checkout (ADR-0002).** Gain: determinism, deleted-module analysis, no filesystem attack surface, size checks before reads. Pay: a `cat-file --batch` reader and a NUL tree parser (about 150 lines in `git/`), and the full fetch. Checked: context7 `/python/cpython` for `ast.parse` bytes handling. Checked (git-scm 2.56): the `cat-file --batch` format, unquoted `ls-tree -z` output and `--end-of-options`. The isolation mechanism for attributes is chosen and proven in C3.

## 8. Frontend

- **Workspace.** `web/` holds Svelte 5 components (`src/plot`, `src/explorer`) and an Astro site (`site/`) that imports the same components (ADR-0013). It is a build-time workspace and never ships to users as a server.
- **One-file explorer.** The explorer builds to one self-contained `explorer.html` with all JavaScript, CSS and fonts inlined. It is built with vite-plugin-singlefile 2.3.4 on Vite 8 (`web/vite.explorer.config.ts`), adopted after the C9.1 spike (ADR-0013). The page carries a placeholder `<script type="application/json" id="prscope-report"></script>` and a CSP meta tag with `default-src 'none'; font-src data:; img-src data:; connect-src 'none'` and hashed inline script and style. GSAP is never in the explorer; it is used on the site only. The browser itself then refuses any network request (HC6).
- **Shipping.** The built file is committed as package data, `src/prscope/reporting/assets/explorer.html`, together with a hash of its build inputs. `verify` compares that hash on every OS, and Linux CI rebuilds and compares bytes (ADR-0013). The HTML renderer (`reporting/html.py`) loads it itself through `importlib.resources` on PRScope's own package; this read of package data is the renderer's only I/O, and a caller may pass the page bytes instead. The static scan forbids `importlib.import_module`, not `importlib.resources`. The renderer inserts the canonical report JSON with `<`, `>`, `&`, U+2028 and U+2029 escaped as `\u` sequences, so no `</script>` can close the tag (A14). The explorer reads the JSON with `textContent` and `JSON.parse`, then validates it against the same schema before rendering anything.
- **Delivery (ADR-0013).** The explorer is pruned to the affected subgraph under a size cap and uploaded as the `prscope-explorer` artifact, and is available locally through `prscope render`. It is never in the comment. The comment only links to the run page.
- **Site.** Astro static output deployed to GitHub Pages. Its live demo embeds a real `report.json` produced by PRScope from a fixture or from this repository, labelled as a demo (honest-impact 12).
- **No server needed.** The explorer is a file opened from disk. The site is static files. The only data is `report.json`, which is already in the artifact.

> **Tradeoff: one prebuilt HTML file in the wheel (ADR-0013).** Gain: zero runtime deps, works offline, no hosting, and the same bytes for every user. Pay: a Node toolchain at build time, a committed build output that must be checked for staleness in `verify`, and a wheel larger by the explorer size. Budgets (ADR-0045): JS ≤ 222,000 B minified, CSS ≤ 73,000 B (ADR-0056), fonts ≤ 100,000 B as base64, and the shell ≤ 400,000 B without data. Checked (npm registry): vite-plugin-singlefile 2.3.4 is MIT and peers on Vite 8 and Rollup 4.

## 9. Performance budgets

These are targets. The measured values are in docs/BENCHMARKS.md (C13.2): 5,000 modules end to end in 4.273 s on `ubuntu-latest`, and the CI job `bench` enforces the 10 s budget. The explorer target was missed at the 2,000-module cap; ADR-0061 records the measurement and keeps the target.

| Budget | Target | Notes |
|---|---|---|
| Analysis of 5,000 modules (head, plus changed files at the merge-base) | < 10 s on `ubuntu-latest` | stricter than SPEC §9's 60 s; parse dominates |
| Install plus analysis, typical repository | < 30 s | pip-less venv with a `.pth` to the action's own source; nothing from PyPI (ADR-0012) |
| Comment size | ≤ 60,000 UTF-8 bytes | SPEC §5 F6; the 65,536 figure is not in GitHub's docs and is not verified (ADR-0011, C13.2) |
| Job summary | ≤ 1 MiB per step | checked, workflow commands page: "each step is restricted to a maximum size of 1MiB" |
| Explorer | usable < 1 s after load on a mid-range laptop for the capped subgraph | measured with chrome-devtools in C13.2 |
| SPEC §11 case 16 | 2,000 modules < 20 s on CI, two byte-identical runs | kept as is |

## 10. Deliberately not built (SPEC §12)

| Not built | Why |
|---|---|
| AI code review, LLM detection | No LLM API (HC6), and it would be neither deterministic nor explainable |
| Automatic changes or patches | PRScope reads; the publish job's only write is one comment |
| Test generation, running tests, coverage, tracing | Running repository code breaks HC1 |
| Full semantic analysis (types, call graph, data flow) | Out of MVP size; symbol-level analysis is a SPEC §13 extension |
| Every language | Python's `ast` gives dependency-free extraction (SPEC §3) |
| Hosted dashboard, accounts, billing, database, paid APIs | No backend and $0 (HC6); the explorer and site are static files (A11) |
| Merge blocking and required checks | SPEC §12; no exit code depends on the score (A23), except the optional `prscope gate --fail-on`, which exits 4 when the owner's level is reached (ADR-0030) |
