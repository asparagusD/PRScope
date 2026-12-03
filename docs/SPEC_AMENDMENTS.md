# SPEC amendments

Changes to docs/SPEC.md §1–§7 and §9–§14. CLAUDE.md makes SPEC "as amended by" this file the source of truth. Each entry gives what the spec says, what we propose, why, and a status. Every entry is **proposed** until C1.6 decides it; the deciding ADR is then named in its status line. `HC<n>` is a hard constraint in CLAUDE.md, and `D<n>` is a decision in docs/PROGRESS.md.

## A1 Compare the merge-base with the head
- **Spec says:** SPEC §5 F1 diffs `<base_sha>...<head_sha>` (three dots, so effectively from the merge-base). SPEC §4 step 4 and §6 still speak of "the base commit" for configuration and ghost nodes.
- **Proposed:** compute `merge_base = git merge-base base head` once, and use the pair (merge-base, head) for the diff, the base snapshot, ghost nodes and, subject to D4, configuration. `base.sha` from the event is used only to compute the merge-base.
- **Why:** one well-defined "before" state removes the ambiguity. `base.sha` moves as the base branch advances, so diffing against it would show other people's changes as this pull request's.
- **Status:** proposed (D2, D4).

## A2 Publish from a second, privileged workflow
- **Spec says:** SPEC §4 and §7 use one job with `contents: read` and `pull-requests: write` on `pull_request`. For forks, it falls back to the job summary.
- **Proposed:** an `analyze` workflow on `pull_request` with `contents: read` only, which uploads `report.json`, and a `publish` workflow on `workflow_run` with `pull-requests: write` and `actions: read`. The publish workflow validates the artifact strictly, renders the Markdown itself and never checks out PR code. The spec's single workflow survives as "simple mode", documented for private repositories without forks and never as the default.
- **Why:** no job holds PR data and a write token at once (HC5), and fork PRs get a comment without `pull_request_target`. Checked (docs.github.com, events page): a `workflow_run` workflow "is able to access secrets and write tokens, even if the previous workflow was not."
- **Cost:** two workflow files, which amends SPEC §14's "one workflow file". Comments only start once the workflow is on the default branch (checked: "only trigger a workflow run if the workflow file exists on the default branch").
- **Status:** proposed (D3).

## A3 Affected modules exclude test files
- **Spec says:** SPEC §5 F3 already lists tests under test impact. The summary line and the explorer counts are not specified.
- **Proposed:** in every count and list (summary, risk factors, explorer), "affected" means affected non-test files. Test files appear only under test impact. `conftest.py` counts as a test-support file.
- **Why:** one definition everywhere keeps the summary, the risk table and the explorer in agreement.
- **Status:** proposed (D12).

## A4 Every edge carries a basis
- **Spec says:** SPEC §5 F2 treats conditional imports as unconditional.
- **Proposed:** every edge, path and test mapping carries a basis: `confirmed`, `conditional` (inside `try`, `if TYPE_CHECKING`, other `if`, a loop, a function body, an ambiguous target or a literal dynamic import; class bodies run at import time and stay `confirmed`, IMPORT_RESOLUTION.md §8), `heuristic` (naming) or `not-analysed`. A path takes its weakest edge's basis, and nothing upgrades a basis. Conditional edges stay in the graph and are traversed. Heuristic links are never traversed.
- **Why:** HC3. Dropping type-only imports would hide real dependents; tagging them keeps the dependents and tells the reader how strong each one is.
- **Status:** proposed (D11; scoring weight in D12).

## A5 Package `__init__` edges are tagged and shown separately
- **Spec says:** SPEC §9 adds edges from `import a.b.c` to `a/__init__.py` and `a/b/__init__.py`.
- **Proposed:** keep these edges with `kind = "package-init"`. When a changed `__init__.py` is reached only through package-init edges, the importer is listed in a separate "imports a changed package" group and does not count as a direct dependent.
- **Why:** otherwise every module looks dependent on a top-level `__init__` (SPEC §15 weak point 8). Dropping the edges would hide real effects of package initialisation.
- **Status:** proposed (D8).

## A6 Deleted and renamed modules use the base graph
- **Spec says:** SPEC §9 adds ghost nodes from base paths, builds the graph from the head only, and documents that importers removed in the same PR are missed.
- **Proposed:** build the graph for both snapshots, with parses cached by blob id. Dependents of a deleted or renamed module come from the base graph unioned with ghost edges in the head graph. A head import that resolved at the merge-base but no longer resolves is a finding: "import of `X` no longer resolves".
- **Why:** this closes the gap SPEC §9 documents, and the cache keeps the base parse to changed blobs only.
- **Status:** proposed (D2).

## A7 Configuration from the base, edits flagged
- **Spec says:** SPEC §6 reads `[tool.prscope]` "at the base commit".
- **Proposed:** read it from the merge-base (D4 also weighs the base branch tip). If the PR changes `[tool.prscope]`, the report says that the new configuration takes effect only after merge, and lists the changed keys. Values are never applied.
- **Why:** a PR cannot lower its own score (SPEC §10.8), and the author is not surprised that the edit did nothing.
- **Status:** proposed (D4).

## A8 `report.json` is the single source of truth
- **Spec says:** SPEC §6 renders Markdown directly from analysis results.
- **Proposed:** analysis produces a versioned report (`schema_version`), validated against a strict schema (types, lengths, enums, no unknown fields) and written as canonical JSON. Markdown, HTML, the job summary and the explorer are renderers of the validated report and add no facts.
- **Why:** the publish job can render from validated data alone (A2). Golden tests cover one artifact, and the outputs cannot disagree.
- **Status:** proposed (D10).

## A9 The job summary is always written
- **Spec says:** SPEC §4 step 10 and §7 step 7 write the job summary only as a fallback after HTTP 403 or 404.
- **Proposed:** the analyze job always writes the Markdown report to `$GITHUB_STEP_SUMMARY`, truncated to fit.
- **Why:** it needs no write permission, so forks and runs whose publish failed still show the report. Checked (workflow commands page): "each step is restricted to a maximum size of 1MiB".
- **Status:** proposed (D3).

## A10 Zero runtime dependencies; TOML configuration
- **Spec says:** SPEC §1 says the MVP "should have" no third-party runtime dependencies.
- **Proposed:** "must": zero runtime dependencies, Python ≥ 3.11, configuration in `pyproject.toml` read with `tomllib`. There is no YAML configuration.
- **Why:** HC6, and a smaller supply-chain surface in a job that reads hostile data. YAML would need a third-party parser. Checked (context7 `/python/cpython`, What's New 3.11): `tomllib` is new in 3.11.
- **Status:** proposed (D1).

## A11 Graph visualisation is in scope as static files
- **Spec says:** SPEC §13 lists graph visualisation as a future extension, and SPEC §12 rules out a hosted dashboard.
- **Proposed:** bring in a single-file HTML explorer (an artifact and `prscope render --html`) and a static documentation site, both built from one design system and reading only `report.json`. Nothing is hosted beyond static files, and no network request is made. The Mermaid mini-graph in the comment is optional (safe-to-cut item 4).
- **Why:** the owner's instruction (CLAUDE.md Project). It stays inside SPEC §12 because nothing is hosted or stored.
- **Status:** proposed (D13, D14).

## A12 `conftest.py` affects its directory subtree, as a heuristic
- **Spec says:** SPEC §5 F4 notes that a changed conftest "may affect tests under `<directory>`" and lists none.
- **Proposed:** list the test files in that subtree with basis `heuristic` and the relation "a `conftest.py` above it changed", capped by policy. These links are never traversed.
- **Why:** it is useful for reviewers and honestly labelled. If this is cut (safe-to-cut item 6), the spec's note remains.
- **Status:** proposed (D11).

## A13 Distribution as two composite actions; PyPI deferred
- **Spec says:** SPEC §4 step 3, §7 and §14 install from PyPI or from git at a pinned commit.
- **Proposed:** ship `actions/analyze` and `actions/publish` as composite actions in this repository. Users pin them by full SHA, and each installs PRScope from its own pinned source into a fresh virtual environment. PyPI publication is a follow-up.
- **Why:** one pin covers code and workflow logic, and no package index is needed. HC5 already requires SHA pins.
- **Status:** proposed (D3, D14).

## A14 Escaping in every output
- **Spec says:** SPEC §5 F6 escapes repository strings in Markdown.
- **Proposed:** every string from a pull request (paths, module names, branch names, the title if it is ever shown, diagnostic text) goes through the escaping function of its output:
  - **Markdown:** HTML-escape, then `<code>` with `|` as `&#124;` and `@` neutralised.
  - **HTML:** text nodes only.
  - **JSON inside HTML:** `<`, `>`, `&`, U+2028 and U+2029 as `\u` escapes.
  - **Logs:** `repr` with control characters escaped.
- **Why:** HC2. JSON inside HTML and logs are new outputs that the spec did not cover.
- **Status:** proposed (D10).

## A15 The score's wording is "potential change impact"
- **Spec says:** SPEC §5 F5 calls it a "risk score" and adds a disclaimer.
- **Proposed:** the score's label everywhere is "potential change impact" (score and level), and the factor table shows the raw value, per-unit weight, cap and points. The words in honest-impact rule 6 are never used. The section heading in SPEC §2 becomes "Potential change impact: MEDIUM (43/100)".
- **Why:** HC3. "Risk" invites a reading as a likelihood of failure.
- **Status:** proposed (D12).

## A16 Determinism includes the PRScope and Python versions
- **Spec says:** SPEC §5 F5 and F6: identical inputs give identical output.
- **Proposed:** identical (commits, configuration, PRScope version, Python minor version) give byte-identical outputs. The report records both versions.
- **Why:** what `ast.parse` accepts depends on the running Python, and `sys.stdlib_module_names` can change between versions. Checked (context7 `/python/cpython`): `feature_version` is a "best-effort" attempt with no guarantee of identical parses, so it is not used to remove the dependency.
- **Status:** proposed (D9).

## A17 CLI subcommands
- **Spec says:** SPEC §6 defines `prscope analyze … [--publish]`.
- **Proposed:** `analyze` writes `report.json`; `render` writes Markdown or HTML from a report; `validate` checks a report; `publish` posts a validated report. The inspection commands are `changes`, `imports`, `graph`, `why` and `explain-risk`. Exit codes stay 0, 1 and 2 as in SPEC §6.
- **Why:** it separates the unprivileged job from the privileged one (A2) and lets each stage be inspected locally.
- **Status:** proposed (D3, D10).

## A18 Snapshots come from git objects, not the checkout
- **Spec says:** SPEC §4 steps 2 and 6 parse "every Python file in the head checkout".
- **Proposed:** read trees and blobs with `ls-tree -r -l -z` and `cat-file --batch`. Symlinks (120000) and submodules (160000) are dropped by mode, and sizes are checked before any read.
- **Why:** determinism (HC4), symlink safety without filesystem checks (SPEC §10.6), and A6 needs the base snapshot anyway.
- **Status:** proposed (D2).

## A19 PR files are never on PRScope's import path
- **Spec says:** SPEC §10.1 forbids importing repository code, but the SPEC §7 workflow runs `prscope` with the PR checkout as its working directory.
- **Proposed:** PRScope runs as `python -I` from a directory with no PR files. The objects are fetched into a separate directory, which is never the working directory.
- **Why:** a PR adding `prscope/__init__.py` or `sitecustomize.py` at its root must not be importable by the analyzer. This threat is not in SPEC §10. The behaviour of `-I` is to be checked in C1.5 against the Python docs.
- **Status:** proposed (D3).

## A20 Stale publishes are refused by head SHA
- **Spec says:** SPEC §7 relies on `concurrency` to stop an older run overwriting a newer report.
- **Proposed:** the publish job posts only if the API confirms that the PR's current head SHA equals the triggering run's head SHA, and that the PR's head repository and branch match the run's (THREAT_MODEL.md §5.4).
- **Why:** with two workflows, `concurrency` on the analyze job no longer orders the publish runs. The check also guards the untrusted PR number (actions-security 4).
- **Status:** proposed (D3).

## A21 An incomplete analysis still replaces the comment
- **Spec says:** SPEC §6 exit code 1 on an internal error, with nothing published.
- **Proposed:** before exiting 1, write a valid `report.json` with `status: "incomplete"`, the diagnostics and no findings. The publish job renders it as "analysis did not complete", with Limitations.
- **Why:** an earlier report must never stay on display as if it described the current head (HC3).
- **Status:** proposed (D10).

## A22 Comment identity requires a bot account
- **Spec says:** SPEC §7 step 2 matches the marker plus the author login.
- **Proposed:** the body starts with `<!-- PRSCOPE_REPORT -->`, the author login equals `comment_author`, and the author `type == "Bot"`. Update the oldest match and never touch others.
- **Why:** it stops a user account with the same login text from hijacking the report (actions-security 8).
- **Status:** proposed (D7).

## A23 The exit code never depends on the score
- **Spec says:** SPEC §12 says no merge blocking; SPEC §6 exit codes are 0, 1 and 2.
- **Proposed:** confirm this. The "policy exit" in C8.3 means exit codes defined in the policy module for usage, validation and internal errors only. A score threshold that fails the job is not built.
- **Why:** SPEC §12. A failing check would turn a potential-impact signal into a gate it cannot justify.
- **Status:** proposed (D12).

## A24 Limits beyond file size
- **Spec says:** SPEC §10.10 bounds file size, comment size and the job timeout.
- **Proposed:** the policy module also bounds the number of files, the total bytes parsed, the imports per file, the AST node count per file, the affected list length in the report, artifact size and entry count, and the explorer subgraph size. Hitting a limit is a diagnostic with basis `not-analysed`.
- **Why:** a hostile PR can be large in ways other than one file (HC2).
- **Status:** proposed (D10, values in C1.3).

## A25 The PR title is not used
- **Spec says:** SPEC does not use the title.
- **Proposed:** the report never contains the PR title, body or branch name. Only SHAs, the PR number and repository paths are used.
- **Why:** less untrusted text means less escaping surface. A14 still applies if this ever changes.
- **Status:** proposed (D10).

## A26 Ambiguous names resolve by root order
- **Spec says:** SPEC §9 prefers the importer's own root, and otherwise adds edges to all candidates.
- **Proposed:** the first candidate in the file's search order (its project's roots, then the shared roots, then `.`) wins. The edge is `conditional` with reason `ambiguous`, and an `ambiguous-module` diagnostic lists every candidate (IMPORT_RESOLUTION.md §9).
- **Why:** Python loads exactly one candidate, and the search order models which one. Projects give each file its own roots first, which keeps the spec's "same root" intent. The diagnostic keeps the other candidates visible instead of turning them into edges.
- **Status:** proposed (D11).

## A27 Literal dynamic imports become conditional edges
- **Spec says:** SPEC §9 detects `importlib.import_module` and `__import__` but resolves nothing, "not even for string literals".
- **Proposed:** a call whose name argument (and `package=`, if relative) is an `ast.Constant` string resolves like `import <name>`, with basis `conditional` and reason `dynamic-literal`. Non-literal calls stay detection-only (IMPORT_RESOLUTION.md §8).
- **Why:** a literal is as static as an import statement, so ignoring it hides real dependents. Nothing is evaluated, so HC1 holds.
- **Status:** proposed (D11).

## A28 Open namespace names are external
- **Spec says:** SPEC §9 calls an import "unresolved internal" when its top-level name exists in the index but the module does not.
- **Proposed:** when the top-level name exists *only* as PEP 420 namespace portions, an unknown submodule is classified external, with a `namespace-open` diagnostic.
- **Why:** installed distributions can add portions to a namespace package (a local `google/` folder next to an installed `google.protobuf`), so "unresolved internal" would be a false claim.
- **Status:** proposed (D11).

## A29 Projects scope resolution in monorepos
- **Spec says:** SPEC §9 offers multiple `source_roots` and says per-project reports are not MVP.
- **Proposed:** optional `[[tool.prscope.projects]]` entries, each with `name` and `roots`. A file's imports search its own project's roots, then the shared roots, then `.`. A name found only in another project gives `other-project` and no edge. Reports and scoring stay repository-wide.
- **Why:** two services that each have a `utils` package should not look like each other's dependents. The cost is one optional configuration table.
- **Status:** proposed (D4, D11).

## A30 Type changes keep their own kind
- **Spec says:** SPEC §5 F1 maps git status `T` to `modified`, and its `ChangedFile.status` has four values.
- **Proposed:** `ChangedFile.kind` adds `type-changed`, and the record gains `is_python` and `role` (DATA_MODEL.md §2).
- **Why:** a `.py` file turning into a symlink is no longer analysed (static-only 8). Calling it "modified" would hide that, which conflicts with HC3.
- **Status:** proposed (D10).

## A31 A structural score replaces the SPEC factor table
- **Spec says:** SPEC §5 F5 has six factors: direct, transitive, untested, deleted or renamed, lines changed and `__init__` changed. Each scores per unit up to a cap. The SPEC §2 example scores 43, medium.
- **Proposed:** the six factors of RISK_MODEL.md §3 (direct reach, transitive reach as a share, hub position by fan-in percentile, change breadth, test gap, structural flags), computed with integer arithmetic. The floor is any import that no longer resolves gives at least 30. Line counts carry no points. A PR with no Python source change scores 0 with a statement. SPEC §5 F5's levels, determinism and "show every factor" rules are kept. The SPEC §2 example recomputes to 33, still medium (RISK_MODEL.md §9 R0).
- **Why:** reach, centrality and resolution breaks describe potential impact better than edit size. Saturation stops one dimension from dominating. Integer steps keep the score byte-identical (HC4).
- **Status:** proposed (D12).
