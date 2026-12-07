# SPEC amendments

Changes to docs/SPEC.md §1–§7 and §9–§14. CLAUDE.md makes SPEC "as amended by" this file the source of truth. Each entry gives what the spec says, what we propose, why, and a status. Every entry was decided in C1.6, and its status names the deciding ADR in docs/adr/. "Changed" means the ADR adopted a different form than proposed, described in the status line. D-numbers follow the C1.6 brief (docs/PROGRESS.md, Decisions). `HC<n>` is a hard constraint in CLAUDE.md, and `D<n>` is a decision in docs/PROGRESS.md.

## A1 Compare the merge-base with the head
- **Spec says:** SPEC §5 F1 diffs `<base_sha>...<head_sha>` (three dots, so effectively from the merge-base). SPEC §4 step 4 and §6 still speak of "the base commit" for configuration and ghost nodes.
- **Proposed:** compute `merge_base = git merge-base base head` once, and use the pair (merge-base, head) for the diff, the base snapshot, ghost nodes and, subject to D10 (ADR-0010), configuration. `base.sha` from the event is used only to compute the merge-base.
- **Why:** one well-defined "before" state removes the ambiguity. `base.sha` moves as the base branch advances, so diffing against it would show other people's changes as this pull request's.
- **Status:** accepted (ADR-0003).

## A2 Publish from a second, privileged workflow
- **Spec says:** SPEC §4 and §7 use one job with `contents: read` and `pull-requests: write` on `pull_request`. For forks, it falls back to the job summary.
- **Proposed:** an `analyze` workflow on `pull_request` with `contents: read` only, which uploads `report.json`, and a `publish` workflow on `workflow_run` with `pull-requests: write` and `actions: read`. The publish workflow validates the artifact strictly, renders the Markdown itself and never checks out PR code. The spec's single workflow survives as "simple mode", documented for private repositories without forks and never as the default.
- **Why:** no job holds PR data and a write token at once (HC5), and fork PRs get a comment without `pull_request_target`. Checked (docs.github.com, events page): a `workflow_run` workflow "is able to access secrets and write tokens, even if the previous workflow was not."
- **Cost:** two workflow files, which amends SPEC §14's "one workflow file". Comments only start once the workflow is on the default branch (checked: "only trigger a workflow run if the workflow file exists on the default branch").
- **Status:** accepted (ADR-0012). Simple mode is documented only for repositories where fork PRs cannot run or get no write token.

## A3 Affected modules exclude test files
- **Spec says:** SPEC §5 F3 already lists tests under test impact. The summary line and the explorer counts are not specified.
- **Proposed:** in every count and list (summary, risk factors, explorer), "affected" means affected non-test files. Test files appear only under test impact. `conftest.py` counts as a test-support file.
- **Why:** one definition everywhere keeps the summary, the risk table and the explorer in agreement.
- **Status:** accepted (ADR-0009).

## A4 Every edge carries a basis
- **Spec says:** SPEC §5 F2 treats conditional imports as unconditional.
- **Proposed:** every edge, path and test mapping carries a basis: `confirmed`, `conditional` (inside `try`, `if TYPE_CHECKING`, other `if`, a loop, a function body, an ambiguous target or a literal dynamic import; class bodies run at import time and stay `confirmed`, IMPORT_RESOLUTION.md §8), `heuristic` (naming) or `not-analysed`. A path takes its weakest edge's basis, and nothing upgrades a basis. Conditional edges stay in the graph and are traversed. Heuristic links are never traversed.
- **Why:** HC3. Dropping type-only imports would hide real dependents; tagging them keeps the dependents and tells the reader how strong each one is.
- **Status:** changed (ADR-0006): a node's basis is its best path's weakest edge; edges whose only reason is `type-checking` are traversed and listed but not scored; `not-analysed` applies to nodes only.

## A5 Package `__init__` edges are tagged and shown separately
- **Spec says:** SPEC §9 adds edges from `import a.b.c` to `a/__init__.py` and `a/b/__init__.py`.
- **Proposed:** keep these edges with `kind = "package-init"`. When a changed `__init__.py` is reached only through package-init edges, the importer is listed in a separate "imports a changed package" group and does not count as a direct dependent.
- **Why:** otherwise every module looks dependent on a top-level `__init__` (SPEC §15 weak point 8). Dropping the edges would hide real effects of package initialisation.
- **Status:** changed (ADR-0005): edges merge per `(src, dst, kind)`; package-init edges are traversed, and `package_init_only` dependents are excluded from every score count.

## A6 Deleted and renamed modules use the base graph
- **Spec says:** SPEC §9 adds ghost nodes from base paths, builds the graph from the head only, and documents that importers removed in the same PR are missed.
- **Proposed:** build the graph for both snapshots, with parses cached by blob id. Dependents of a deleted or renamed module come from the base graph unioned with ghost edges in the head graph. A head import that resolved at the merge-base but no longer resolves is a finding: "import of `X` no longer resolves".
- **Why:** this closes the gap SPEC §9 documents, and the cache keeps the base parse to changed blobs only.
- **Status:** changed (ADR-0007): head graph with ghosts, a names-only merge-base index and merge-base parses of changed files only (no full base graph); `import-no-longer-resolves` is defined generically.

## A7 Configuration from the base, edits flagged
- **Spec says:** SPEC §6 reads `[tool.prscope]` "at the base commit".
- **Proposed:** read it from the merge-base (ADR-0010 considered the base branch tip and rejected it). If the PR changes `[tool.prscope]`, the report says that the new configuration takes effect only after merge, and lists the changed keys. Values are never applied.
- **Why:** a PR cannot lower its own score (SPEC §10.8), and the author is not surprised that the edit did nothing.
- **Status:** accepted (ADR-0010), with a caveat on findings when roots change in the PR (ADR-0007).

## A8 `report.json` is the single source of truth
- **Spec says:** SPEC §6 renders Markdown directly from analysis results.
- **Proposed:** analysis produces a versioned report (`schema_version`), validated against a strict schema (types, lengths, enums, no unknown fields) and written as canonical JSON. Markdown, HTML, the job summary and the explorer are renderers of the validated report and add no facts.
- **Why:** the publish job can render from validated data alone (A2). Golden tests cover one artifact, and the outputs cannot disagree.
- **Status:** accepted (ADR-0011): one field table in `model/` drives the validator and a generated JSON Schema.

## A9 The job summary is always written
- **Spec says:** SPEC §4 step 10 and §7 step 7 write the job summary only as a fallback after HTTP 403 or 404.
- **Proposed:** the analyze job always writes the Markdown report to `$GITHUB_STEP_SUMMARY`, truncated to fit.
- **Why:** it needs no write permission, so forks and runs whose publish failed still show the report. Checked (workflow commands page): "each step is restricted to a maximum size of 1MiB".
- **Status:** accepted (ADR-0012).

## A10 Zero runtime dependencies; TOML configuration
- **Spec says:** SPEC §1 says the MVP "should have" no third-party runtime dependencies.
- **Proposed:** "must": zero runtime dependencies, Python ≥ 3.11, configuration in `pyproject.toml` read with `tomllib`. There is no YAML configuration.
- **Why:** HC6, and a smaller supply-chain surface in a job that reads hostile data. YAML would need a third-party parser. Checked (context7 `/python/cpython`, What's New 3.11): `tomllib` is new in 3.11.
- **Status:** accepted (ADR-0001).

## A11 Graph visualisation is in scope as static files
- **Spec says:** SPEC §13 lists graph visualisation as a future extension, and SPEC §12 rules out a hosted dashboard.
- **Proposed:** bring in a single-file HTML explorer (an artifact and `prscope render --html`) and a static documentation site, both built from one design system and reading only `report.json`. Nothing is hosted beyond static files, and no network request is made. The Mermaid mini-graph in the comment is optional (safe-to-cut item 4).
- **Why:** the owner's instruction (CLAUDE.md Project). It stays inside SPEC §12 because nothing is hosted or stored.
- **Status:** accepted (ADR-0013, ADR-0014).

## A12 `conftest.py` affects its directory subtree, as a heuristic
- **Spec says:** SPEC §5 F4 notes that a changed conftest "may affect tests under `<directory>`" and lists none.
- **Proposed:** list the test files in that subtree with basis `heuristic` and the relation "a `conftest.py` above it changed", capped by policy. These links are never traversed.
- **Why:** it is useful for reviewers and honestly labelled. If this is cut (safe-to-cut item 6), the spec's note remains.
- **Status:** accepted (ADR-0008).

## A13 Distribution as two composite actions; PyPI deferred
- **Spec says:** SPEC §4 step 3, §7 and §14 install from PyPI or from git at a pinned commit.
- **Proposed:** ship `actions/analyze` and `actions/publish` as composite actions in this repository. Users pin them by full SHA, and each installs PRScope from its own pinned source into a fresh virtual environment. PyPI publication is a follow-up.
- **Why:** one pin covers code and workflow logic, and no package index is needed. HC5 already requires SHA pins.
- **Status:** changed (ADR-0012): each action installs PRScope with a pip-less venv and a `.pth` to its own source; nothing comes from PyPI.

## A14 Escaping in every output
- **Spec says:** SPEC §5 F6 escapes repository strings in Markdown.
- **Proposed:** every string from a pull request (paths, module names, branch names, the title if it is ever shown, diagnostic text) goes through the escaping function of its output:
  - **Markdown:** HTML-escape, then `<code>` with `|` as `&#124;` and `@` neutralised.
  - **HTML:** text nodes only.
  - **JSON inside HTML:** `<`, `>`, `&`, U+2028 and U+2029 as `\u` escapes.
  - **Logs:** `repr` with control characters escaped.
- **Why:** HC2. JSON inside HTML and logs are new outputs that the spec did not cover.
- **Status:** changed (ADR-0011): caps count code points; the comment budget is measured in UTF-8 bytes.

## A15 The score's wording is "potential change impact"
- **Spec says:** SPEC §5 F5 calls it a "risk score" and adds a disclaimer.
- **Proposed:** the score's label everywhere is "potential change impact" (score and level), and the factor table shows the raw value, weight (maximum points), saturation and points. The words in honest-impact rule 6 are never used. The section heading in SPEC §2 becomes "Potential change impact: MEDIUM (33/100)" (A31).
- **Why:** HC3. "Risk" invites a reading as a likelihood of failure.
- **Status:** changed (ADR-0009): the SPEC §2 heading becomes "Potential change impact: MEDIUM (33/100)"; every report states the weights are uncalibrated.

## A16 Determinism includes the PRScope and Python versions
- **Spec says:** SPEC §5 F5 and F6: identical inputs give identical output.
- **Proposed:** identical (commits, configuration, PRScope version, Python minor version) give byte-identical outputs. The report records both versions.
- **Why:** what `ast.parse` accepts depends on the running Python, and `sys.stdlib_module_names` can change between versions. Checked (context7 `/python/cpython`): `feature_version` is a "best-effort" attempt with no guarantee of identical parses, so it is not used to remove the dependency.
- **Status:** changed (ADR-0001): the tuple also includes the git version; the full Python and git versions are recorded, patch levels outside the guarantee.

## A17 CLI subcommands
- **Spec says:** SPEC §6 defines `prscope analyze … [--publish]`.
- **Proposed:** `analyze` writes `report.json`; `render` writes Markdown or HTML from a report; `validate` checks a report; `publish` posts a validated report. The inspection commands are `changes`, `imports`, `graph`, `why` and `explain-risk`. Exit codes stay 0, 1 and 2 as in SPEC §6.
- **Why:** it separates the unprivileged job from the privileged one (A2) and lets each stage be inspected locally.
- **Status:** accepted (ADR-0011, ADR-0012); extended by ADR-0030: `gate` joins the commands, and exit 3 (invalid report: `render`, `validate`, `gate`) and 4 (`gate` threshold reached) are added. `publish-run`, the privileged job's one command, joins with ADR-0017.

## A18 Snapshots come from git objects, not the checkout
- **Spec says:** SPEC §4 steps 2 and 6 parse "every Python file in the head checkout".
- **Proposed:** read trees and blobs with `ls-tree -r -l -z` and `cat-file --batch`. Symlinks (120000) and submodules (160000) are dropped by mode, and sizes are checked before any read.
- **Why:** determinism (HC4), symlink safety without filesystem checks (SPEC §10.6), and A6 needs the base snapshot anyway.
- **Status:** changed (ADR-0002): git is also isolated from PR-controlled attributes and user config; nothing is read through a working tree.

## A19 PR files are never on PRScope's import path
- **Spec says:** SPEC §10.1 forbids importing repository code, but the SPEC §7 workflow runs `prscope` with the PR checkout as its working directory.
- **Proposed:** PRScope runs as `python -I` from a directory with no PR files. The objects are fetched into a separate directory, which is never the working directory.
- **Why:** a PR adding `prscope/__init__.py` or `sitecustomize.py` at its root must not be importable by the analyzer. This threat is not in SPEC §10. The behaviour of `-I` was checked in C1.5 (THREAT_MODEL T2). Checked in C8.5: `-I` still processes the venv's `.pth` file, which is how both actions install PRScope (ADR-0012).
- **Status:** accepted (ADR-0012).

## A20 Stale publishes are refused by head SHA
- **Spec says:** SPEC §7 relies on `concurrency` to stop an older run overwriting a newer report.
- **Proposed:** the publish job posts only if the API confirms that the PR's current head SHA equals the triggering run's head SHA, and that the PR's head repository and branch match the run's (THREAT_MODEL.md §5.4).
- **Why:** with two workflows, `concurrency` on the analyze job no longer orders the publish runs. The check also guards the untrusted PR number (actions-security 4).
- **Status:** changed (ADR-0012): four API checks (THREAT_MODEL.md §5.4), not the head SHA alone; extended by ADR-0017 (workflow path and PR-files checks); ADR-0060 and ADR-0063 read the PR again before the write (unchanged head and `updated_at`).

## A21 An incomplete analysis still replaces the comment
- **Spec says:** SPEC §6 exit code 1 on an internal error, with nothing published.
- **Proposed:** before exiting 1, write a valid `report.json` with `status: "incomplete"`, the diagnostics and no findings. The publish job renders it as "analysis did not complete", with Limitations.
- **Why:** an earlier report must never stay on display as if it described the current head (HC3).
- **Status:** accepted (ADR-0011); extended by ADR-0017: when no artifact arrives at all, a trusted "no analysis for head" notice replaces the comment.

## A22 Comment identity requires a bot account
- **Spec says:** SPEC §7 step 2 matches the marker plus the author login.
- **Proposed:** the body starts with `<!-- PRSCOPE_REPORT -->`, the author login equals `comment_author`, and the author `type == "Bot"`. Update the oldest match and never touch others.
- **Why:** it stops a user account with the same login text from hijacking the report (actions-security 8).
- **Status:** accepted (ADR-0012).

## A23 The exit code never depends on the score
- **Spec says:** SPEC §12 says no merge blocking; SPEC §6 exit codes are 0, 1 and 2.
- **Proposed:** confirm this. The "policy exit" in C8.3 means exit codes defined in the policy module for usage, validation and internal errors only. A score threshold that fails the job is not built.
- **Why:** SPEC §12. A failing check would turn a potential-impact signal into a gate it cannot justify.
- **Status:** accepted (ADR-0009); narrowed by ADR-0030 to "`analyze`'s exit code never depends on the score": an opt-in `prscope gate --fail-on` exists for owners who choose that policy, outside the shipped workflows.

## A24 Limits beyond file size
- **Spec says:** SPEC §10.10 bounds file size, comment size and the job timeout.
- **Proposed:** the policy module also bounds the number of files, the total bytes parsed, the imports per file, the AST depth per file (`max_ast_depth`, ADR-0022), the affected list length in the report, artifact size and entry count, and the explorer subgraph size. Hitting a limit is a diagnostic with basis `not-analysed`.
- **Why:** a hostile PR can be large in ways other than one file (HC2).
- **Status:** changed (ADR-0007, ADR-0009, ADR-0022): budgets are counted per snapshot in a fixed order, and a cut analysis makes the score a lower bound with the `analysis-truncated` floor.

## A25 The PR title is not used
- **Spec says:** SPEC does not use the title.
- **Proposed:** the report never contains the PR title, body or branch name. Only SHAs, the PR number and repository paths are used.
- **Why:** less untrusted text means less escaping surface. A14 still applies if this ever changes.
- **Status:** accepted (ADR-0011).

## A26 Ambiguous names resolve by root order
- **Spec says:** SPEC §9 prefers the importer's own root, and otherwise adds edges to all candidates.
- **Proposed:** the first candidate in the file's search order (its project's roots, then the shared roots, then `.`) wins. The edge is `conditional` with reason `ambiguous`, and an `ambiguous-module` diagnostic lists every candidate (IMPORT_RESOLUTION.md §9).
- **Why:** Python loads exactly one candidate, and the search order models which one. Projects give each file its own roots first, which keeps the spec's "same root" intent. The diagnostic keeps the other candidates visible instead of turning them into edges.
- **Status:** accepted (ADR-0005).

## A27 Literal dynamic imports become conditional edges
- **Spec says:** SPEC §9 detects `importlib.import_module` and `__import__` but resolves nothing, "not even for string literals".
- **Proposed:** a call whose name argument (and `package=`, if relative) is an `ast.Constant` string resolves like `import <name>`, with basis `conditional` and reason `dynamic-literal`. Non-literal calls stay detection-only (IMPORT_RESOLUTION.md §8).
- **Why:** a literal is as static as an import statement, so ignoring it hides real dependents. Nothing is evaluated, so HC1 holds.
- **Status:** accepted (ADR-0005).

## A28 Open namespace names are external
- **Spec says:** SPEC §9 calls an import "unresolved internal" when its top-level name exists in the index but the module does not.
- **Proposed:** when the top-level name exists *only* as PEP 420 namespace portions, an unknown submodule is classified external, with a `namespace-open` diagnostic.
- **Why:** installed distributions can add portions to a namespace package (a local `google/` folder next to an installed `google.protobuf`), so "unresolved internal" would be a false claim.
- **Status:** accepted (ADR-0005).

## A29 Projects scope resolution in monorepos
- **Spec says:** SPEC §9 offers multiple `source_roots` and says per-project reports are not MVP.
- **Proposed:** optional `[[tool.prscope.projects]]` entries, each with `name` and `roots`. A file's imports search its own project's roots, then the shared roots, then `.`. A name found only in another project gives `other-project` and no edge. Reports and scoring stay repository-wide.
- **Why:** two services that each have a `utils` package should not look like each other's dependents. The cost is one optional configuration table.
- **Status:** accepted (ADR-0004).

## A30 Type changes keep their own kind
- **Spec says:** SPEC §5 F1 maps git status `T` to `modified`, and its `ChangedFile.status` has four values.
- **Proposed:** `ChangedFile.kind` adds `type-changed`, and the record gains `is_python` and `role` (DATA_MODEL.md §2).
- **Why:** a `.py` file turning into a symlink is no longer analysed (static-only 8). Calling it "modified" would hide that, which conflicts with HC3.
- **Status:** changed (ADR-0007): type-changed `.py` files also become ghosts.

## A31 A structural score replaces the SPEC factor table
- **Spec says:** SPEC §5 F5 has six factors: direct, transitive, untested, deleted or renamed, lines changed and `__init__` changed. Each scores per unit up to a cap. The SPEC §2 example scores 43, medium.
- **Proposed:** the six factors of RISK_MODEL.md §3 (direct reach, transitive reach as a share, hub position by fan-in percentile, change breadth, test gap, structural flags), computed with integer arithmetic. The floor is any import that no longer resolves gives at least 30. Line counts carry no points. A PR with no Python source change scores 0 with a statement. SPEC §5 F5's levels, determinism and "show every factor" rules are kept. The SPEC §2 example recomputes to 33, still medium (RISK_MODEL.md §9 R0).
- **Why:** reach, centrality and resolution breaks describe potential impact better than edit size. Saturation stops one dimension from dominating. Integer steps keep the score byte-identical (HC4).
- **Status:** changed (ADR-0009): package-init and type-checking-only dependents are not scored, the population comes from the merge-base, and the `analysis-truncated` floor is added; example R7. ADR-0016 supersedes ADR-0009: active `__init__` changes count in transitive reach (R8).

## A32 Default source roots
- **Spec says:** SPEC §6 and §9 use `["src"]` if `src/` exists, else `["."]`, with `.` as the lowest-priority fallback in §9.
- **Proposed:** `src` is a default root only when it contains `.py` files **and** has no `src/__init__.py`. `.` is always the last root. Roots are validated per snapshot. A `roots-suspect` diagnostic flags layouts that look misconfigured (ADR-0004).
- **Why:** when `src` is itself a package, treating it as a root breaks every relative import inside it. An unconfigured monorepo must report "roots look wrong" instead of a reassuring 0.
- **Status:** accepted (ADR-0004), extended by ADR-0015 (`possibly-internal`), as amended by ADR-0026.

## A33 Fixtures are built as git objects in code
- **Spec says:** SPEC §11 stores fixture repositories as plain directory trees, copied into a temporary directory, then `git init` and two commits.
- **Proposed:** fixtures are Python data built by a test helper that writes blobs, trees and commits directly (`hash-object`, `mktree -z`, `commit-tree`) with fixed identities and dates (TEST_STRATEGY.md §2). Every SPEC §11 case keeps its fixture.
- **Why:** paths a filesystem refuses (newlines, invalid UTF-8, Windows reserved names), symlinks and gitlinks can then be tested on every OS, and commit ids are identical everywhere, so goldens can contain SHAs.
- **Status:** accepted (C1.7; small and reversible, so no ADR).

## A34 Django's `tests.py` is a test file by default
- **Spec says:** SPEC §5 F4 makes a `.py` file a test when its name matches `test_*.py` or `*_test.py`, or a parent directory is `tests` or `test`.
- **Proposed:** the default file-name patterns also include the exact name `tests.py`, which Django's `startapp` creates in every app. `*_tests.py` and Django's wider `test*.py` stay out of the defaults; all patterns remain configurable.
- **Why:** HC3. Classed as a source module, a Django `tests.py` inflates reach and fan-in and charges a test gap the project does not have. Checked (context7 `/django/django`): "The default startapp template creates a `tests.py` file in the new application."
- **Status:** accepted (ADR-0025).

## A35 Report wording and granularity, recorded at the C13.4 audit
- **Spec says:**
  - SPEC §5 F4 labels a test relation "imports changed module" or "name match only", name-matches changed **or affected** modules, and shows `test_auth` as both an import and a name match.
  - SPEC §5 F6 and §9 list the files that could not be parsed, were skipped or have dynamic imports in the Limitations.
  - SPEC §11 case 10 reports "both importers" of a renamed module.
- **Proposed (as built since C7.2 and C8.2):**
  - **Labels.** A relation reads "<test> imports <module>", "<test> depends on <module> via <file> (N hops)" or "<test>: its file name matches <module>; no import found", each followed by its basis.
  - **Name matches.** They are made for changed source modules only. A test that also imports the module appears once, as the import relation (DATA_MODEL §6).
  - **Limitations.** The comment's Limitations give one line per diagnostic code with its count. The paths are in report.json's `diagnostics` and in the explorer.
  - **Renamed modules.** An importer updated by the same PR is a changed file, so it is listed under changed files and never as affected (SPEC §5 F3).
- **Why:**
  - A label that names both ends and the basis says more than a fixed phrase.
  - Name-matching affected modules would relate tests to code by spelling alone, many hops away (HC3).
  - Per-file lists in the comment would crowd out the impact lists under the comment's byte budget (ADR-0011). The report keeps every path.
- **Status:** accepted. Tested in C13.4: `test_markdown.py::test_test_relations_render_their_labels`, `::test_unparsable_files_are_listed_under_limitations`, `::test_unresolved_internal_imports_are_listed_under_limitations`, and `test_removed_modules.py` (`renamed-module`).

## A36 The comment's layout after the design (C13.5)
- **Spec says:** SPEC §5 F6 names the section "Test impact", gives the summary as one line of counts with "Risk **MEDIUM (43/100)**", and has a footer with short base and head ids. A15 and A31 write the level in capitals.
- **Proposed (ADR-0064):**
  - **Verdict.** The level is in sentence case ("Medium"). It is followed by one sentence of reach built from the report's counts. The sentence says "at least" when the score is a lower bound or files were not analysed.
  - **Heading.** "Related tests" replaces "Test impact".
  - **Score.** The factor table has no Reason column. The reasons are in a collapsed list under the table. RISK_MODEL §1's statement stays visible.
  - **Graph.** The Mermaid graph shows the nearest dependents only: edges into a changed, deleted or renamed-away file, each labelled with its basis.
  - **Footer.** The short base and head ids link to their commits when the publishing job names its own repository on github.com (ADR-0065). A full id printed bare was not linked in a posted comment.
  - **Unchanged.** The disclaimer stays verbatim, and the count of related test files stays as it was.
- **Why:**
  - It follows the design handoff (HANDOFF_SUMMARY §7) wherever no claim gets stronger.
  - The reasons stay in the report, and the definition stays in view.
- **Status:** accepted. Tested in C13.5: `test_markdown.py::test_the_reach_sentence_counts_modules_and_test_files_once`, `::test_the_reach_sentence_says_at_least_for_a_lower_bound`, `::test_the_reasons_are_collapsed_and_the_statement_stays_visible`, `::test_the_graph_shows_only_edges_into_changed_files_with_their_basis`, `::test_a_graph_over_the_cap_or_cut_says_so`, `::test_the_footer_links_commits_only_for_the_given_repository`, `tests/publish/test_run.py::test_the_footer_links_both_commits_to_the_jobs_own_repository`, and the goldens.
