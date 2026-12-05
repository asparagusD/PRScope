# Progress

Tick an item in the same commit that completes it (atomic-commit skill). Times are in hours. "Planned" is set at the start of a chunk, and "actual" when it closes. A chunk more than 50% over its plan cuts from the safe-to-cut list in CLAUDE.md, recorded under "Cuts".

## C0 foundation
Time: planned 1.5 / actual 1.0. Measured from git and file timestamps: the C0 plan began about 17:05 +0600; first commit 17:09; last C0 commit 18:00; close 18:05.
- [x] C0.1 environment + repo
- [x] C0.2 design skills
- [x] C0.3 MCP servers + reviewer
- [x] C0.4 repo graph
- [x] C0.5 CLAUDE.md + workflow skills
- [x] C0.6 decision-record skill
- [x] C0.7 guardrails + logs

## C1 system design
Time: planned 8 (2.25 in the close brief) / actual 1.6 (about 1 h 37 min). Measured from git and file timestamps: the C1 plan began about 18:05 +0600; first commit 18:16; merge fb84aec at 19:36; close finished 19:42.
Gate: G0 (design complete and reviewed): **G0: PASS** (2026-12-03, docs/TEST_REPORT.md)
- [x] C1.1 architecture + amendments
- [x] C1.2 import resolution
- [x] C1.3 data model + policy
- [x] C1.4 risk model
- [x] C1.5 threat model
- [x] C1.6 decisions D1–D14 and ADRs
- [x] C1.7 test strategy
- [x] C1.G gate G0

## C2 scaffold
Time: planned 5 (1.5 in the close brief) / actual 0.6 (about 36 min). Measured from git: the branch was created 19:40 +0600 (reflog); first commit 19:46; merge 76dcffa at 20:13; close finished about 20:16. CI: run 47123927063 green on ubuntu and windows × Python 3.11 and 3.15 at ec92ab6.
- [x] C2.1 project + package
- [x] C2.2 verify + static-only scan
- [x] C2.3 fixture repository builder
- [x] C2.4 CLI walking skeleton
- [x] C2.5 CI

## C3 git layer
Time: planned 6 (1.5 in the close brief) / actual 1.0 (about 1 h 0 min). Measured from git: the branch was created 20:15 +0600 (reflog), as the first step of the C3 plan; first commit 20:27; merge 60edcc6 at 21:14; close finished about 21:15. CI: run 47135540224 green on ubuntu and windows × Python 3.11 and 3.15 at e8ab3c7.
Gate: G1 (exact and injection-proof): **G1: PASS** (2026-12-03, docs/TEST_REPORT.md; CI run 47134061841 green on ubuntu and windows × Python 3.11 and 3.15)
- [x] C3.1 model types. Deviation from the C3.1 brief, kept to ADR-0002, DATA_MODEL §1 and THREAT_MODEL T5 after a second opinion: paths decode as strict UTF-8 (not surrogateescape) and a newline or other C0 control character gives `path-rejected`; the policy lives in `model/policy.py`, not `src/prscope/policy.py` (ARCHITECTURE layer table, repo-graph reporting rule).
- [x] C3.2 git runner (ADR-0018: `--attr-source` on the empty tree, git 2.43.0 or newer; the dubious-ownership retry is not verified locally).
- [x] C3.3 changes. Decided: `x.py` renamed to `x.txt` stays one `renamed` record (is_python true, role of `x.py`), a deletion for Python by its old side; role comes from the regular-file side, so a `.py` turned symlink keeps its source role with `symlink-skipped` (ADR-0007), while symlink- or submodule-only entries are `other`.
- [x] C3.4 snapshots (ADR-0019: one long-lived `cat-file --batch` per snapshot, superseding ADR-0002's `subprocess.run(input=)` rule; `python_files(first=…)` takes the ADR-0007 order from C3.5).
- [x] C3.5 CLI wiring (report schema 0.2; goldens for multi-change and renamed-module via `dev.py goldens --update`).
- [x] C3.G gate G1

## C4 parsing
Time: planned 6 (1.5 in the close brief) / actual 2.1 (about 2 h 10 min). Measured from git: the branch was created 21:16 +0600 (reflog), as the first step of the C4 plan; first commit 21:42; merge 11949c4 at 23:22; close finished about 23:26. That is 43% over the close brief's 1.5, under the 50% that requires a cut, so nothing was cut. CI: run 47160966439 green on ubuntu and windows × Python 3.11 and 3.15 at 68e602f.
Gate: G2 (never throws, never executes): **G2: PASS** (2026-12-03, docs/TEST_REPORT.md; CI run 47159142841 green on ubuntu and windows × Python 3.11 and 3.15)
- [x] C4.1 import records. ADR-0020: the brief's types, completed for IMPORT_RESOLUTION §8 (a `branch` context, tag tuples, a `package=` anchor, dynamic-site lines, an explicit `analysed` field); parse diagnostics carry no path so outcomes can be cached by blob; `Basis` and `Reason` added in `model/basis.py`. The `branch` context was removed again by ADR-0021.
- [x] C4.2 guarded parse. No interpreter crash on 18 deep-nesting shapes at 100,000 levels on 3.11.9, 3.12.13 and 3.14.3 (child-process probe; a CI test repeats ten of them on 3.15). The parser's MemoryError and OverflowError are `too-deep` as the brief says, and `out-of-memory` stays reserved. NUL bytes and decoding are checked before `ast.parse`, so the diagnostics are the same on every Python. An unexpected parser exception is a per-file `internal-error`.
- [x] C4.3 import extraction. Records merge per (form, module, names, level, context) and keep the first line, as the brief says; IR section 4 now says an edge lists the line of each distinct record. `max_imports_per_file` is counted on statements before merging. `max_ast_depth` was deferred here and decided by ADR-0022 in C4.G.
- [x] C4.4 context and dynamic imports. ADR-0021: one context per record (type-checking > function-local > guarded > top-level); `branch` removed; `with` and `finally` guarded; TYPE_CHECKING, importlib and `__import__` count only through names the file binds solely by importing them. Dynamic literals are records with a `dynamic-literal` reason; computed names are sites with a `dynamic-import` diagnostic and no record. `is_effectively_empty` is computed for every file. Split into a (contexts) and b (dynamic imports).
- [x] C4.5 cache + imports (was "cache + explain"). `parse_snapshot` reads each Python file in ADR-0007 order through a `ParseCache` keyed by blob id, a plain value passed in. Every file costs its size against `max_total_parse_bytes`, cached or not, and one `limit-hit` marks the cut. `prscope imports <path> --at <sha>` prints one file's records. Report schema 0.3 adds `parsed`, `not_analysed` and `diagnostics_by_code`, named as in DATA_MODEL §8. A parser defect is now a failed outcome for that blob (`internal-error` joins PARSE_FAILURE_CODES).
- [x] C4.G gate G2. ADR-0022 (`max_ast_depth` 1,000, measured) first; one CI failure on Linux 3.15 fixed in 1939404 (DEBUG_LOG).

## C5 resolution and graph
Time: planned 8 (2.0 in the close brief) / actual 1.9 (about 1 h 52 min). Measured from git: the branch was created 23:24 +0600 (reflog), as the first step of the C5 plan; first commit 23:38; merge 93f22c6 at 01:13; close finished about 01:16. That is under the close brief's 2.0, so nothing was cut. CI: run 47181833000 green on ubuntu and windows × Python 3.11 and 3.15 at 0399b87.
Gate: G3 (the product's engine agrees with tools/repo_graph on every Python edge of this repository): **G3: PASS** (2026-12-04, docs/TEST_REPORT.md; CI run 47179820062 green on ubuntu and windows × Python 3.11 and 3.15)
- [x] C5.1 roots + module index. `analysis/roots.py` follows A32 (src is a default root when it holds `.py` files and has no `src/__init__.py`), not the brief's "when it holds Python packages". `RootsConfig` is a plain value until C7.5 reads it from the merge-base. A configured root absent from one snapshot is set aside in `missing_roots`; `bad-root` for a root missing from both snapshots is the pipeline's to emit (C5.5). Ambiguity is recorded per search order (shared, and each project's).
- [x] C5.2 absolute imports. Split: a (b4c60d5, `FileFlags.bindings`) and b (`analysis/resolver.py`, `model/resolution.py`). Search order is IR §2's (own project, shared roots, `.`), read from the brief's "own project's roots and nowhere else" as "never another project's" (A29). Targets say how they were reached (`Via`: module, package, submodule, attribute-of-package, parent-package; the last is the package-init kind). A namespace-only top-level name that is a stdlib name is standard library (IR §7 updated, PEP 420). Deferred: `excluded-target` and the symlink note (need excluded names in the index), ghosts (C6.3) and `possibly-internal` (an aggregate per top-level name, C5.4).
- [x] C5.3 relative imports. The anchor comes from the longest root (IR §2, E9), not the brief's "first root"; the anchor's root is searched first, and only a name two roots give to different files is `conditional` [ambiguous] (a src-layout file is under both `src` and `.`, and tagging all of them would weaken E5–E8). Removing every package component is `beyond-top` (IR §6 wording fixed, checked with `importlib.util.resolve_name`). `from . import x` no longer counts as a rival binding in `module_bindings` (DEBUG_LOG). Relative records never get `shadows-stdlib` or `shadows-dependency`.
- [x] C5.4 dependency graph. Split: a (627a491, the model) and b (the builder). Types in `model/graph.py` (DATA_MODEL §5; reports read them), builder in `analysis/graph.py`. Edges merge per (src, dst, kind), not per pair: the brief's "every reason kept" would put reasons on a confirmed edge, which DATA_MODEL forbids, so an edge keeps the reasons of its strongest statements and every line (IR §4, ADR-0005). `build_graph(files, outcomes, layout, roles)` takes the Layout built from the snapshot's files. A target beyond the `max_files` cap becomes a not-analysed node. Deferred to C5.5, where both snapshots are at hand: `roots-suspect` and `possibly-internal` (ADR-0015).
- [x] C5.5 graph command + self-check. `prscope graph --at <sha> [--format text|json|mermaid] [--explain <file>]`; the analyze pipeline builds the head graph (report schema 0.4: `modules`, `edges_by_basis`, `unresolved_imports`, `cycles`). Self-check on HEAD: PRScope and `tools/repo_graph` agree on every Python edge under src/ and tests/ except repo_graph's `python-sibling` edges (a test's own directory on `sys.path`, not modelled, IR §1). One repo_graph error fixed: `from a.b import c` (a submodule) now also links `a/__init__.py`. A rule forbids `tools/repo_graph/**` from importing prscope. Default roots only until C7.5 reads `[tool.prscope]`.
- [x] C5.G gate G3. The first mapping failed: E20 (ghosts) and E23 (`possibly-internal`) had no implementation (DEBUG_LOG). Fixed in 0da7507 (ghost names, moved forward from C6.3; the "no longer resolves" finding stays in C6.3) and 8484887 (`possibly-internal`), then re-run. Gate checks and a graph benchmark in ac37017: 30 worked-example cases, 0 edges from 4 look-alike imports across every fixture, the unsupported list, 200 byte-identical shuffles, monorepo projects, and 3.767 s for the analysis so far at 5,000 modules (budget 10 s).

## C6 blast radius
Time: planned 6 (1.5 in the close brief) / actual 1.7 (about 1 h 40 min). Measured from git: the branch was created 01:15 +0600 (reflog), as the first step of the C6 plan; first commit 01:22; merge 25172ab at 02:54; close finished about 02:57. That is 13% over the close brief's 1.5, under the 50% that requires a cut, so nothing was cut. CI: run 47199872268 green on ubuntu and windows × Python 3.11 and 3.15 at 397f978.
Gate: G4 (the blast radius matches a brute-force oracle): **G4: PASS** (2026-12-04, docs/TEST_REPORT.md; CI run 47199073546 green on ubuntu and windows × Python 3.11 and 3.15)
- [x] C6.1 reverse traversal. `analysis/blast_radius.py` (the brief's name) and `model/impact.py`. `Affected.origins` follows DATA_MODEL §6, every changed file reachable from the module at any distance, not the brief's "origins at that distance": the report contract and the G4 oracle define it so, and hops and `why` already name the nearest origin. `Affected` holds no `basis` until C6.2 computes one (honest-impact 2). The `chain` naming follow-up stays open (not in the C6.1 brief).
- [x] C6.2 path basis. `BlastPolicy.follow_bases` (fixed, strongest first). `Affected` gains `why_edges`, `basis` (ADR-0006's best path basis, not the brief's "basis of its why-path", which is kept as `why_basis`) and `strongest_why`; `limiting_edge` and `why_notes` are derived. The tie-break keeps one predecessor per basis level: the smallest conditional route can leave a predecessor by a path that is not its own `why`. The traversal-oracle property (simple paths, shuffled adjacency) starts here and passed 500 `prscope-ci` examples. Still open: `package_init_only` and `type_checking_only` (C6.4), and the PEP 810 lazy-import ADR, due before C6.G.
- [x] C6.3 deleted + renamed. Split: a (ghosts as seeds, dependents of removed modules) and b (findings). Kept to ADR-0007, not the brief's "two graphs": the head graph with ghosts plus a merge-base layout of `ls-tree` names, no merge-base parse. It finds the same dependents (an unchanged importer still reaches the ghost; one that changed its import is a changed file) and the same findings, and the brief's tests pass as written. `import-no-longer-resolves` is ADR-0007's generic rule: a head import of a file present at the merge-base (its old path if renamed) that reached a repository file there and reaches only a ghost or nothing at head, with `roots_changed` evidence when the default roots moved (`roots-moved` fixture). A same-name move between roots needs no special case: the name resolves to the new path, so the ghost has no importers. `pipeline.blast_at` wires it; the report fields stay for C6.5. Still open from ADR-0007: `import-dropped-in-change` (needs merge-base parses of changed files) and the bulk-added-files fixture, both in C6.4.
- [x] C6.4 changed-set semantics. `analysis/changeset.py`: origins (changed Python files at head, ghosts for deleted, renamed-away and type-changed ones, changed tests included), `BlastRadius` with source `affected`, `test_dependents` for C7 and `ChangedDependency` for a changed file that reaches others. "Base-graph origins" follow ADR-0007 as in C6.3: ghosts on the head graph. `Affected` gains `package_init_only` and `type_checking_only` (the oracle checks both). Findings: `init-changed` (dependents, and those reaching it only through package-init edges), `packaging-changed` (policy `packaging_files`, tox.ini added), `parse-failed-in-change` (dependents still found: their edges come from their own parses, so no merge-base parse is needed) and the new code `dynamic-import-in-change`. The fixture first expected `api/users.py` to import `app/__init__.py` directly; IR resolves `from .. import config` (a submodule) to a parent-package edge, so the fixture gained `loader.py` (`from app import load`). Moved to C6.5: `import-dropped-in-change` (needs merge-base parses of changed files). Moved to C6.G: the bulk-added-files fixture and the PEP 810 ADR.
- [x] C6.5 pipeline + why. Report schema 0.5: affected records (hops, why, basis, why_basis, strongest_why, origins, both only-flags), changed_dependencies, findings, the graph induced on changed and affected files (`analysis/report_graph.py`: changed files, then affected by (hops, path), capped by `ReportPolicy` with `truncated`; edges between the nearest nodes first; lines capped with their count) and the blast-radius stats; `max_report_affected` cuts with `limit-hit`. `prscope why <file> --base --head` prints the chain one import per line (file:line, kind, basis), the stronger longer path and the only-flags, or why a file is not listed (changed, no path, edges not followed, not analysed). Goldens regenerated and reviewed for chain (now a full report plus `why.txt`), cycle, deleted-module (with `why.txt`), multi-change and renamed-module. DATA_MODEL §11 checked against the new `worked-example` fixture: two statements were wrong and are fixed (the merge-base parse reads the 2 changed files only, not 'the other 7 reused'; line counts are illustrative like the SHAs), and the affected fragment gains `why_basis` and `strongest_why`. `import-dropped-in-change` landed first in its own commit (0f5c6f3). Not done: a `--trace` flag for the debug ladder (not in the C6.5 brief); the Markdown lists are not capped until C8.2.
- [x] C6.G gate G4. A repeated-relaxation oracle on graphs up to 60 nodes (500 `prscope-ci` examples, two mutations caught), the fixed examples, cycles, catalogue findings and no changed file listed across all 33 fixtures. The 5,000-node cycle first took 8.023 s; 812718d (shared why-path suffixes, constant-time record checks) brought it to 0.420 s (DEBUG_LOG). 5,000 modules end to end: 4.100 s (BENCHMARKS).

## C7 tests and risk
Time: planned 6 (1.75 in the close brief) / actual 2.7 (about 2 h 42 min). Measured from git: the branch was created 02:56 +0600 (reflog), as the first step of the C7 plan; first commit 03:15; merge 5d1beb9 at 05:35; close finished about 05:38. That is 54% over the close brief's 1.75, past the 50% that requires a cut: see Cuts. CI: run 47227492024 green on ubuntu and windows × Python 3.11 and 3.15 at de6eacb (3.11: 1313 passed, 2 skipped; 3.15: 1314 passed, 1 skipped).
Gate: G5 (the score is bounded, monotone, deterministic and explainable): **G5: PASS** (2026-12-04, docs/TEST_REPORT.md; local `CI=1` verify; CI runs with the C7 pull request)
- [x] C7.0 prerequisites. ADR-0024 (lazy imports: a top-level `lazy import` is `conditional` [lazy]; the report schema records the new reason with the 0.6 bump, done after C7.4). ADR-0025 (Django's `tests.py` is a default test pattern, A34; checked with context7 `/django/django` and `/pytest-dev/pytest-django`).
- [x] C7.1 test classification. `analysis/test_impact.py` and `Relation`/`TestImpact` in `model/impact.py`. Classification by policy patterns was already applied when the graph is built (C5.4, `analysis/graph.py`). One import relation per test file the traversal reached, from its own record: `imports-changed` at 1 hop, `imports-affected` with `via` = `why[1]`, `subject` = the changed file `why` ends at; `TestImpact` gains `hops` and `why` (DATA_MODEL §6). Order kept to DATA_MODEL §6, `(path, relation, subject)` with the import relations first, not the brief's "relation strength, hops, path": it is the report contract, and renderers can group. `BlastView.test_impact` carries the records; report.json's `tests` stays empty until C7.4b's schema bump. `no_importing_test` (the test-gap input) moved to C7.2 with the unmapped lists. Catalogue: `tests-importing`.
- [x] C7.2 heuristics. `related_tests` in `analysis/test_impact.py` gives a `TestMapping`: import relations plus unambiguous name matches; `AmbiguousNameMatch` entries with a `name-match-ambiguous` diagnostic; one `ConftestScope` per changed conftest.py (subtree, count, capped by `RelatedTestPolicy.max_conftest_tests` with `limit-hit`); `no_importing_test` (`Unmapped`, name matches beside) and `no_related_test`. Mirror preference: the test's directory without test-directory names equals the module's package path (resolves ADR-0008's 30-app clash). A name match that is also import-related appears once, as the import relation (DATA_MODEL §6 changed from "two entries"). `Relation.CONFTEST_SCOPE` removed: the brief's collapsed entry replaces a relation per test. Name matching applies to changed modules only (the brief), not affected ones (SPEC F4). pytest scope quoted from its fixtures reference. Catalogue: `conftest-scope`; `BlastView.tests` replaces `test_impact`.
- [x] C7.3 risk factors. `analysis/risk.py` `measure(RiskInputs, graph) -> RawFactors` (`model/risk.py`), each value with its integer inputs and subjects; `RiskPolicy` (all RISK_MODEL §8 values, weights checked to sum to 100) and `FACTOR_NAMES`/`FLAG_NAMES` in `model/policy.py`. ADR-0016's inert/active rule in `analysis/init_change.py`: the pipeline reads each changed `__init__.py` at both snapshots; statements are compared by an iterative fingerprint (like `ast.dump` without positions), not `ast.dump` itself, which recurses. Test gap kept as RISK_MODEL §3.5's count `u`, not the brief's "share" (§3.5 rejects a share: it breaks P3). Hub tie and empty rules written into RISK_MODEL §3.3. `BlastView.factors`; report.json unchanged until C7.4b. Catalogue: `init-packages-version-bump`. `roots-suspect` is still due before C7.4 (its own commit).
- [x] C7.4 score. `score(raw, policy) -> Risk` and `band` in `analysis/risk.py`: exact `num/den` fractions, points `weight * num // den` rounded once per factor (Σ points = pre_floor by construction), both floors recorded (`applied` only when a source module changed), clamp, fixed bands. `RiskFactor` keeps raw, normalised ‰, weight, points, saturation, template id, details and subjects; `Risk` adds `pre_floor`, `lower_bound` and the no-source `note`. Floor conditions come from `measure` (findings without `roots_changed`, `too-many-files`, the parse budget's `limit-hit`, a changed file under a strong `possibly-internal` directory). Wording in `reporting/risk.py`, as DATA_MODEL says ("renderers own the sentences"), not in the record the brief describes; the hub sentence gives counts instead of RISK_MODEL's percentage. Fixed policy values `flag_saturation`, `medium_at`, `high_at`, `floor_minimum`. Prerequisites in their own commits: roots-suspect (04f7c55) and ADR-0026 (6c6b7d0). `BlastView.risk`. Then, in its own commit: report schema 0.6 carries the test mapping (`tests`, `no_importing_test`, `no_related_test`, `ambiguous_name_matches`, `conftest_scopes`), the stats `related_tests`, `no_importing_test`, `no_related_test`, and the full `risk` record; the Markdown comment shows the score heading, RISK_MODEL §1's statement verbatim, the factor table with reasons, floors, the related tests with SPEC F4's "Related means" sentence and the untested lists (C8.2 still caps and styles them). Goldens regenerated and reviewed.
- [x] C7.5 configuration. Split a/b. **C7.5a** (loader): `src/prscope/config.py` (`load`, `changed_keys`) validates `[tool.prscope]` per key (`config-invalid` naming the key, `config-unreadable` for size, decode, encoding or nesting); `git/snapshot.py` `read_root_file` reads the root `pyproject.toml` of a commit (top level only, a directory or symlink is absent); the pipeline reads the merge-base's, re-lists changes when the test patterns differ, and applies roots, projects, test patterns, exclusions, `max_file_bytes`, `max_conftest_tests` and the risk policy everywhere (`graph_at` reads its own commit's); `bad-root` for a configured root missing from both snapshots; `config-changed-in-pr` from the head's `[tool.prscope]`; `analyze --config FILE` (source `cli`); report schema 0.7 adds `config`. Kept to ADR-0010, not the brief: no `.prscope.toml` (ADR-0010 rejected a second file), followed bases and level thresholds stay fixed (ADR-0006, SPEC §5 F5) and are rejected as keys, and the comment budget is not configurable (DATA_MODEL §10 lists it as fixed; C8.2 uses it). Catalogue: `config-changed`. **C7.5b**: `prscope explain-risk --base --head [--config]` prints the debug ladder (configuration and roots, raw values with inputs and subjects, `num/den` and per 1000, `weight x num // den`, the pre-floor sum, both floors, the band, the reason sentences and RISK_MODEL §1's statement) through `reporting/explain_risk.py`, with paths through `terminal`; `RiskFactor` keeps `num`/`den` (checked against points and normalised, not in report.json). Goldens: `explain-risk.txt` for chain, deleted-module and the new cases fan-in (R0, 33) and worked-example (DATA_MODEL §11, 43).
- [x] C7.G gate G5. Score properties P1, P3–P7 over random policies (`tests/property/test_score.py`, 500 examples each under `prscope-ci`); end-to-end monotonicity, hash-seed determinism over all 37 fixtures, the wording scan and SPEC F4 (`tests/integration/test_gate_g5.py`). The first run failed: adding an importer of one changed module lowered the score from 35 to 30 when it tied a second changed module with the hub. Fixed in ee55b83 (ADR-0027: other changed modules count below a hub with fan-in above 0, `also_changed` disclosed); no worked example or golden score moved.

## C8 report and action
Time: planned 10 (2.25 in the close brief) / actual 4.7 (about 4 h 40 min). Measured from git: the branch was created 05:42 +0600 (reflog), as the first step of the C8 plan; first commit 05:59; merge 77b0a83 at 10:18; close finished about 10:22. That is about 105% over the close brief's 2.25, past the 50% that requires a cut: see Cuts. CI: run 47264091199 green on ubuntu and windows × Python 3.11 and 3.15 at 5b21f80, after a 3.15-only fix (DEBUG_LOG). The dogfood analyze ran on PR 8 (run 47264091205, `Contents: read, Metadata: read`, 84/100 HIGH over 170 modules); no comment yet, since `dogfood-publish.yml` reaches main only with this merge.
Gate: G6: **G6: PASS** (2026-12-04, docs/TEST_REPORT.md)

**Spec MVP complete.**
- [x] C8.0 prerequisites. a: ADR-0028 (bounded path lists in report.json; implemented in C8.1). b: the `bulk-added-files` fixture (ADR-0007) found that added files were parsed in the first group, before files present at the merge-base; fixed so they come last (DEBUG_LOG).
- [x] C8.1 report.json + validator. a: schema 1.0 (`model/report_schema.py` field table, generated `reporting/report.schema.json`, writer `reporting/report_json.py` with ADR-0028 path bounds and ADR-0029 caps, truncation and byte budget; ADR-0029). b: `reporting/validate.py`, the strict validator (size and depth before parsing, strict JSON, the field table, cross-field rules, typed problems with JSON pointers, never raises), `prscope validate FILE` (exit 0 valid, 2 invalid), every fixture's report validated, a mutation corpus over the worked-example golden. Its first run caught `config.roots` holding `.`, which is a root, not a path (new `root` kind).
- [x] C8.2 Markdown. `reporting/escape.py` is the only place untrusted text becomes Markdown; kept to SPEC §5 F6 and A14 (`<code>` with numeric references), not the brief's backtick code spans, whose literal content would put a file named `<!-- PRSCOPE_REPORT -->.py` into the comment's source. `.` and `_` are now references too (Markdown is parsed inside inline HTML: `www.` autolinks, emphasis). The renderer: marker, verdict naming the head (ADR-0017), disclaimer, summary table, Findings, Changed files, Directly affected with the importing line, Transitively affected with hops and via, Test impact in three groups, the factor table (value with its saturation, ADR-0009's honest-impact 7), the Mermaid mini-graph (1 edge or more, at most 25 nodes), Limitations and a footer. Budget per ADR-0011 (graph first, then rows from the longest list), not the brief's fixed section order. Goldens for pair, no-python-change, hostile-paths, large-synthetic (comment only, 600 modules) and the earlier cases.
- [x] C8.3 summary + render + policy exit. `analyze --summary` appends the job summary (the comment within 1 MiB plus a "Where is the comment?" note) to GITHUB_STEP_SUMMARY; `analyze` prints one line and writes report.json only with `--json`; `prscope render --from --markdown` validates strictly, then renders (exit 3 when invalid). Both build the Markdown from a view of the validated JSON (`reporting/view.py`, A8), so they cannot disagree; schema 1.1 adds `why_notes` for that. ADR-0030: the brief's `analyze --fail-on` became `prscope gate --from report.json --fail-on high|medium|never` (exit 4, default never) after a second opinion disagreed: a failing analyze run would force publish to trust the artifact's own status (THREAT_MODEL check 1). Exit codes live in `model/policy.py` (`ExitCode`); `validate` now exits 3 for an invalid report.
- [x] C8.4 publisher. `github/context.py`, `client.py`, `publisher.py` and `prscope publish FILE --pr N [--author] [--dry-run]`. Kept to A22 and SPEC §7, not the brief: the OLDEST of our comments is edited (actions-security 8), and "our identity" is the configured bot login with `type == "Bot"` (docs.github.com does not state which identity GITHUB_TOKEN acts as; C8.6 records it). FILE is report.json, validated and rendered by publish itself, not a Markdown body (actions-security 3); a report naming another PR or repository is refused. A POST is not retried after a 5xx (it may have landed); the publisher looks once more instead. Plain http only through a loopback switch the CLI never sets. The no-network test guard landed here (tests/conftest.py).
- [x] C8.5 actions + workflows. a: `prscope publish-run`, the publish job's one command: `github/run.py` (THREAT_MODEL §5.4 checks 0-4, ADR-0017's path, base branch, attempt, protected paths, file cap and lookup by head), `github/artifacts.py` (one artifact per attempt, 302 followed without the token, zip caps, no extraction), `reporting/notices.py`; A21's incomplete report on an internal error; `python -I` with a venv `.pth` checked (ADR-0012's open fact). b: `actions/analyze` and `actions/publish` (composite; kept at ADR-0012's `actions/` paths, not the brief's `analyze/`, `publish/`), `tools/workflow_rules.py`, `python tools/dev.py workflows` (rules, actionlint, zizmor `--offline`) in `verify`; ADR-0031 (zizmor locked, actionlint pinned by SHA-256 from its release). No `fail-on` input on analyze (ADR-0030) and no metadata file (the report carries the number and head). c: `examples/` (fork-safe pair, simple, gate) pinned to e72edc2; zizmor had not audited examples/ (a directory yields only what GitHub would run), so every file now goes by path and the audited count is checked; it then reported `dangerous-triggers` on `workflow_run`, kept by ADR-0032 as one scoped, test-enforced ignore (actions-security 9 reworded).
- [x] C8.6 sandbox end to end. `tools/sandbox.py` (standard library, `gh` only) created the private `prscope-sandbox`, pinned the fork-safe pair to c6f19eb and ran 9 cases (a–h plus a re-run): one comment each, h and the re-run edited theirs, the analyze token read-only, publish without a checkout; every expectation held (TEST_REPORT). The brief's `.prscope.toml` is `[tool.prscope]` in pyproject.toml (SPEC §6). Fork path **not verified** with a real fork (no second owner; user decision): simulated with the read-only analyze token.
- [x] C8.7 dogfood. `.github/workflows/dogfood.yml` and `dogfood-publish.yml`: the fork-safe pair, both actions pinned to efaf5ae (ADR-0033, not the brief's local actions: running the PR's own analyzer would, by ADR-0017, have made every PR that touches `src/` or `actions/` get only a notice, and a default-branch checkout in the publish job would break workflow_rules rule 4; second opinion disagreed with the base-checkout variant). workflow_rules 8 keeps both pins equal; `dev.py workflows` requires the pin to be an ancestor of HEAD. `[tool.prscope]` in pyproject.toml (the brief's `.prscope.toml`; roots `src` and `tests`, tests `tests/**`, `tools/**` and `web/**` excluded): a local run against the merge-base gives no diagnostics (155 modules); with `src` alone it gave `roots-suspect` (the tests import `support` and `publish` from `tests/`). Closer steps 5 and 8 added to CLAUDE.md. Not run on GitHub yet: analyze runs first on the C8 pull request, and comments start once C8 is on main.
- [x] C8.G gate G6. **G6: PASS.** Sandbox PRs 1–12 read back through gh and the github server: one comment each, edits on second push, re-run and reopen; analyze token `Contents: read, Metadata: read` in all 14 analyze runs, no checkout in all 16 publish runs, workflows clean; forged artifacts (Markdown, another PR's number, 30 MB) rendered nothing: the number case posts nothing, the other two get ADR-0017's trusted "no analysis" notice (the brief said no comment; decision 4 is why); marker hijack left untouched; hostile path inert in `body_html`; no token pattern in 31 logs; re-run artifacts byte-identical (SHA-256 9889c608…). Every SPEC §14 criterion passes, with evidence in TEST_REPORT. Fix commits: 5377927 (`test_large.py`, SPEC §11 case 16) and fd2c2fa (sandbox clone line endings). Not verified: the fork cases, stale publish on GitHub, timeout or cancel notice, an unlisted base branch, and the dogfood (it first runs on the C8 PR).

## CD1 Claude Design
Time: planned 6 / actual —
- [x] CD1.0 references. `docs/design/REFERENCES.md`: 43 references studied in the browser (playwright, study screenshots in the git-ignored `design/references/`), the category's clichés, and ten principles each traced to a reference. land-book, MoMA, FlowingData and the LA Times were not reachable; Mobbin is not connected. A second opinion (agree with changes) revised five principles: no slant or log scale, dash patterns reserved for basis, text qualifiers, table parity.
- [x] CD1.1 directions and choice. Three directions drawn on a Claude Design canvas from real `prscope analyze` reports (PR #8, and a 150-module stress fixture); images and the link in `design/handoff/`. Chosen: A, "Plotting sheet" (ADR-0034, `docs/design/DIRECTION.md`), with C's section as the List view and B's tones as the Night theme. Scores A 16, B 12, C 17: A is chosen over C for honest edges, ADR-0014 and identity, and must pass the C10.2 hub fixture. A second opinion (agree with changes) caught a short SHA in the site snippet, now fixed.
- [x] CD1.2 full system. The Soundings system on a Claude Design canvas (38 artboards, link and images in `design/handoff/`, tokens in `cd1.2-tokens.json`): tokens, every component in six states, explorer screens 1–10 at 1440, 1024 and 390 in Day and Night, site home, docs and demo at 1440 and 390, the comment layout and the social image, all from real reports (commit 3541022 for the 3-hop flow, PR #8, a 2,000-module synthetic, fixtures). ADR-0035: levels in ink only, magenta only for changed files, two designed theme tables. Computed contrast caught Day ink4 at 2.85:1 on the 1-hop tint (now 3.36:1). A second opinion (agree with changes) found one blocker, the missing uncalibrated-weights sentence, now on the score panel, comment and docs. Deferred to CD1.3: per-sector changed counts on the plot, the stock hero layout, motion. Follow-up for C8 copy: the not-analysed limitation line says "1 Python file could not be analysed; they may also depend on the change", which is wrong when the unparsed file is itself changed (E10c).
- [x] CD1.3 craft and motion. Two artboards on the Soundings canvas, `D01-Details` (every edge, pattern and mark at 400 % with measurements) and `D02-Motion` (eight storyboards with milliseconds and easing, what is never animated, the reduced-motion version of each); images `design/handoff/cd1.3-*.png`. The craft pass changed the system and every `cd1.2-*.png` was exported again: a new mark (a course line in the double neatline, ink-only inside the explorer), 1 px icons on the half-pixel grid, node outlines with a whole number of dashes or dots, 1°/5°/10°/45° neatline ticks, 20 px hop badges and a 12 px text minimum, file:line leg labels, the score scale ordered by contribution with a hollow floor, changed counts on sector labels, the hero as a title block. Checked at 4x device scale with playwright. A second opinion (agree with changes) led to: no counting-up numbers anywhere, no motion on the Plot · List switch, Enter selection animating like a click while roving focus never does, 6 dots on an 8 px heuristic node, a distinct Plot icon, sector opening 280 ms and score assembly 300 ms. The sounding (1300 ms) is the brief's one exception to principle 10's 300 ms. Not done: a 1x-DPR pixel check of every line style in `shots` (C9.5), goldens with reduced motion forced (C9.5), labels that sit over legs when there is no other room.
- [x] CD1.4 critique. `docs/design/CRITIQUE-0.md`: a design-director critique of the Soundings canvas on eight points, then a second opinion (agree with changes) answering what it had seen elsewhere, what looked unfinished and where it overclaimed; ADR-0036. Fixed on the canvas and re-exported (all `cd1.2-*`, `cd1.3-*`; new `cd1.4-*`):
  - The squint test now lands on the change, then ring 1, then the score (32 px numeral, tinted segments).
  - Costume removed: the neatline degree ticks, the 1300 ms sounding (now one 200 ms fade), "range band", "course line" in user copy.
  - No decorative magenta or hatching: the mark, the empty-state icon and the limits heading.
  - A checkbox replaces the pill switch, and the Plot icon is no longer the RSS glyph.
  - Limitations print in full at 1024. E04 counts match the real report (55 = 54 + 1; 2 conditional imports by a changed test). E06 method note true per factor (risk.py). E10a redrawn from its golden. Outlined hop badges. No "newer commits" banner. Course legs revealed with a clip.
  - New: E11 150-module stress at 1024 in both themes (real `large_synthetic(150, 7)` report), Q01 legibility (greyscale, computed contrast, colour removed), C03 missing component states, E10g loading, S04 404.
  - Open, as canvas notes: the north gutter and label-against-leg placement, 44 px phone hit areas (C10); the site snippet Copy button, the hero's two frames (C12); level cells (C9); raw codes in limitation lines (C8 copy); test role by file name for `analysis/test_impact.py` (follow-up).
- [x] CD1.5 handoff summary. `design/HANDOFF_SUMMARY.md`: tokens with computed contrast, the four line styles with exact dash, dot and hatch values, geometry, motion tokens; IBM Plex under SIL OFL 1.1 (Reserved Font Name "Plex"), six Google `latin` woff2 files measured at 105,556 B; every component with variants and states; screen notes; the eight storyboards as a table; the chunk map (C9 tokens, primitives, motion language; C10 explorer; C11 site; C12 motion; C13.5 comment); 15 gaps with assumptions. Prototype bundle in `design/handoff/prototype/` (46 artboards as standalone HTML, canvas version 1796368863-9196); one PNG per artboard in `design/screens/` named `<surface>-<screen>-<theme>-<width>.png`, replacing the `cd1.2/1.3/1.4-*` images (name map in the handoff README). Mark grammar checked again over every artboard: no violation. Reconciled on the canvas: M01 Related tests 55 and its `---:` note, D02 reduced-motion first paint, T01 and the token file (score 32/36, ring tint, outlined badge, ink-only mark, sector 280 ms). Comment against `reporting/markdown.py`: seven renderer changes for C13.5 (verdict sentence, disclaimer wording, Related tests 55, "Related tests" heading, factor table without Reason plus a one-sentence note, Mermaid graph, footer links). Time: planned 2.0 h, actual 0.3 h of work plus the PR checks.

## C9 design system
Time: planned 8 (2.5 in the close brief) / actual 7.3 (about 7 h 20 min, a lower bound). Measured from git and file timestamps: the branch was created 13:48 +0600 on 12-04 (reflog); first commit 14:25; no commit or file change from 14:37 until 00:43 on 12-05 (playwright-mcp captures for C9.2), counted as idle; merge 96446fc at 07:09; close finished about 07:15. That is about 190% over the close brief's 2.5, past the 50% that requires a cut: see Cuts. CI: run 47458249107 green on ubuntu and windows × Python 3.11 and 3.15 and the web job at b893bd4. PR 10's PRScope comment was the trusted notice "PRScope did not report on head b893bd4": expected, since C9.1 changed `.github/workflows/ci.yml`, a protected path (ADR-0017); the dogfood analyze run 47458249111 itself succeeded.
- [x] C9.1 web scaffold + context.
  - **a, workspace:**
    - `web/` is one npm workspace: Svelte 5 (runes forced), Vite 8, strict TypeScript 6, Vitest, ESLint and Prettier, plus an Astro 7 site sharing `web/src` through `$web`.
    - ESLint refuses fetch, XMLHttpRequest, WebSocket, EventSource and sendBeacon everywhere in `web/`.
    - Repo-graph rules: ui independent of plot and explorer; GSAP only on the site.
    - `dev.py verify` step 8 runs the web checks; a CI web job runs them with `npm ci --ignore-scripts`.
    - The singlefile spike passed on Vite 8: one 25,086 B explorer.html.
    - ADR-0037: native dialog, Popover API and APG tabs. bits-ui measured +144 KB and melt +86 KB against the 150 KB budget.
  - **b, design context:**
    - `docs/design/BRIEF.md` is reconstructed from the record: the CD1.1 prompt text was not found.
    - `PRODUCT.md` and `DESIGN.md` (Impeccable seed, with the authority order and taste dials per surface).
    - ADR-0038: Impeccable's hooks and the taste skill's Stop hook stay off; the detector runs by hand with `--no-config`.
  - Both second opinions: agree with changes, adopted.
- [x] C9.2 tokens + fonts.
  - **a, tokens:**
    - `tokens.css` holds the Day and Night primitives (`--p-*`), the scales (space, radius, border, type, geometry, motion) and the semantic layer components use.
    - Night applies by `data-theme` or the system preference; forced colours map to system colours.
    - Tests: handoff parity, WCAG AA for every text and mark token in both themes, the basis grammar by pattern, and a scan for hard-coded values.
    - The lab token sheet was rendered with playwright in both themes.
  - **b, fonts (ADR-0039):**
    - Six Plex faces, subset to 205 characters (Basic Latin and Latin-1, unhinted) and renamed (OFL Reserved Font Name). They come from hash-pinned npm tarballs that are never installed, because IBM's packages run telemetry on postinstall. `web/.npmrc` sets `ignore-scripts=true`.
    - 68,608 B raw, 91,484 B as base64 inlined; the OFL notice is an HTML comment in every page head; chrome-devtools shows no request but the file and its `data:` fonts.
- [x] C9.3 mark grammar + primitives.
  - **a, marks (6cbc7e4):** LineStyle, Hatch, NodeMark, BasisChip, HopNumeral, LevelMark, PathLabel and the Key, built from the same marks. Node outlines follow D01's drawn values (whole dashes; dots = floor(perimeter / 4), at least 6), not the summary's round(perimeter / 3.2).
  - **b, controls (a30aa1c):** Button, SegmentedControl, Tabs (APG, automatic activation), SearchField ("/" and Escape), Checkbox, Switch and FilterChip in six states, 44 px on coarse pointers, forced colours checked.
  - **c, surfaces:** Tooltip, Popover (native, works without JS), Dialog (native modal), Toast, Banner, TableRow, TreeRow, CodeLine, CautionsBox (refuses an empty list), TitleBlock, EmptyState and scrollbar styling.
  - Every component renders with svelte/server; report strings are text with visible escapes for control, bidi and zero-width characters.
  - break-ui (lab `?data=worst`): fixed a path clipped before the webfont loaded, an empty path that vanished, two-digit hop badges, a disabled tab that looked unselected, forced-colours text lost on its backplate, a collapsed table path column, a wrapped "via" path, orphaned metadata separators and a right-to-left title that reversed its escapes.
  - **Follow-ups:**
    - C9.4: enter and exit motion for tooltip, popover, dialog and toast.
    - C9.5: the C9.2 token sheet's Type rows overflow the lab at 360 px.
    - C10: below about 480 px a four-column TableRow leaves the via column under the 5-character floor; the sub-1024 layout is the list, so the explorer never draws it there.
- [x] C9.4 motion language.
  - `docs/design/MOTION.md`: purpose (order, cause, connection), tokens and when each is used, what moves (transform, opacity, stroke-dashoffset; colours cross-fade), never animated, enter and exit, interruption, reduced motion, tool per job.
  - `web/src/motion/`: tokens read from CSS; reactive reduced motion; Svelte transitions (`fade`, `rise`, `grow`, `drawStroke`); the sequencer (play, reverse at a speed, skip, interrupt, completion per run, destroyed with its component); the number stepper; the engine contract.
  - ADR-0040: the explorer's engine is the Web Animations API, the site's a GSAP timeline (`web/site/src/motion/`), both held to one contract. GSAP core with a timeline measured 91,772 B minified (61 % of the 150 KB JS budget), so it stays out of the explorer; the motion module is 5,552 B.
  - Dashed and dotted legs draw through a solid mask path, so the basis pattern never changes while a line draws (replaces the handoff's clip reveal).
  - The C9.3 follow-up is done: tooltip, popover and dialog enter and exit by CSS (`@starting-style`), the toast by `rise`; neighbour tooltips show at once; reduced motion keeps a 100 ms fade without the scale.
  - Found by the contract run in Chrome: `Animation.pause()` lands a frame late; the engine pins the time.
  - **Follow-ups:**
    - C9.5: run the lab's contract (`[data-contract]`) in `shots`, with and without reduced motion.
    - C10.8: run the engine under the real explorer CSP.
    - C10: check whether Popover, which places itself on `toggle`, shows a frame at its unplaced position as it enters (not checked); `beforetoggle` would place it first.
- [x] C9.5 lab + shots + design-language skill.
  - **a, lab and shots (fdf2355):**
    - The lab has six pages: tokens, marks, controls, states, surfaces and motion. Each shows its sheet in Day and Night at 1x and 2x beside its design/screens artboard.
    - A States sheet shows each control in all six states.
    - `python tools/dev.py shots` (ADR-0041) runs playwright-core 1.65.1 on the installed Chrome. It covers 36 shots at 1440, 1024 and 390, with reduced motion on, plus a contact sheet and a manifest recording the Chrome version.
    - It forces hover, active and focus-visible through CDP. It runs the sequencer contract with and without reduced motion, which was the C9.4 follow-up.
    - It fails on console output, page errors, CSP violations, outside requests and sideways scroll.
    - Shots found VisuallyHidden widening the page from inside scrollers (fixed in the component) and the token type rows overflowing, which was the C9.2 follow-up. Both now pass at 1440, 1024 and 390 in shots, and at 360 and 768 in a one-off Chrome check.
  - **b, skill:**
    - `.claude/skills/design-language/SKILL.md` has the one idea, the mark grammar and its three forbidden uses, magenta, lettering, focus and disabled, tokens, supporting devices, motion, copy, the avoid list and the lab-then-shots habit.
    - design-review and CLAUDE.md now load it.
  - `/design-sync` was not run. The Claude Code docs say it publishes a React design system's components and that the user runs it. PRScope's components are Svelte 5, and the skill is not among those this session can invoke. Nothing was synced. Later design edits start from the lab, the shots and design/HANDOFF_SUMMARY.md.
  - **Follow-ups:**
    - CI shots job (Chrome on the runner).
    - The explorer and site screens join shots in C10 and C11.
    - 768 and 360 join the shot widths if C10's layouts need them.
- [x] C9.6 critique 1.
  - `docs/design/CRITIQUE-1.md`:
    - critique 22/32 and audit 15/20, both Good;
    - 26 findings: 15 high or medium, each fixed in its own commit (C9.6b–p); the 11 low fixed after it (C9.6q–v), finding 23 needing no change;
    - Impeccable's critique ran in two isolated sub-agents, plus the detector, a 400 % pass with measured line contrast, and a second opinion on the contact sheet.
  - **Fixes:**
    - the not-analysed strip, from 1.76 to 3.48:1;
    - heuristic underline and chip dots on whole pixels, from 3.2 to 15.4:1;
    - tabs, rows and the floating surfaces in every state, in the lab and in shots (48 now);
    - off filter chips look chosen, not disabled;
    - test rows say "test" and changed rows say "changed";
    - "4 · 1 changed";
    - checked and on hover states;
    - a loading checkbox keeps its tick;
    - a disabled segmented control looks disabled;
    - ellipsis on search fields;
    - 24 px targets for the checkbox and switch (the switch's coarse 44 px had never reached its button);
    - the skill's ring-tint wording;
    - specimen weights;
    - the Tab focus ring.
  - Lab: `?zoom=4`; pages `overlays` and `dialog`.
  - **Low findings, fixed after the critique (C9.6q–):**
    - 16: primitives named as in T01 (C9.6q).
    - 15: neutral state fills and a leading rule on selected rows, ADR-0042 (C9.6r).
    - 18, 22, 24 (lab part): a shortcuts dialog, TitleBlock `level`, banners at the main column's width, a scroll cue on the States table (C9.6s).
    - 19: banners lead with "Note:" or "Warning:" (C9.6t).
    - 17, 20, 23: the empty-state glyph in the skill, the 6 px gap and 1 px radius traced to C01, the detector's false positives recorded (C9.6u).
    - 21, 26: storyboard 2 in small on the motion page; LineStyle swatches on the token sheet (C9.6v).
  - The dev server sometimes served stale component modules after an edit. Every clip was retaken after a restart, and shots always build fresh.
  - **Follow-ups:**
    - C10: the neutral state fills beside the plot (finding 15, ADR-0042); the basis of a changed module in the data contract (finding 7).
    - C10.7: the styled scrollbar in the explorer's side column (seen in the lab, C9.6s).
    - C12.8: critique 2.

## C10 explorer
Time: planned 12 / actual —
- [x] C10.1 data contract. `web/src/explorer/data/`: `report.gen.ts` (readonly `Report` types and `SCHEMA` as data) is generated from `report.schema.json` by `web/scripts/report-types.mjs` (own script, no dependency, ADR-0011's "tool chosen in C10.1"); it refuses any keyword `check.ts` does not implement, and `contract.test.ts` fails on drift. `readEmbeddedReport()` reads `<script type="application/json" id="prscope-report">` as text, parses, checks (types, required and unknown fields, enums, code-point caps, patterns, ranges, plus edge endpoints from SCHEMA_GAPS) and returns a `Report` or a `missing` / `damaged` (pointer and reason, 80 code points) / `newer-version` problem; a newer report is never read in part. `view.ts` is the only thing components read: rings by hops (ring 0 the changed Python files), sectors by top-level package, counts by basis, tests by relation. C9.6 finding 7 settled: a changed module has no basis (it is the origin), only its analysis status. `python tools/dev.py samples` writes 11 real reports to `web/samples/` (9 catalogue fixtures including a 2,000-module synthetic, and this repository's C7 and C8 merges), normalised like the goldens; `tests/tools/test_samples.py` regenerates one byte for byte.
  - **Not covered by the TS check** (the Python validator has them): list orders and the other SCHEMA_GAPS rules; `1.0` versus `1` (JSON.parse cannot tell them apart).
- [x] C10.2 plot layout
  - C10.2a sheet frame: `web/src/plot/sheet.ts` (centre disc and outer radius from the handoff; ring bands by the √ rule weighted by population, each at least the spacing wide, only short bands lifted; sector spans of at least 3° outside the 14° north gap, by largest remainder) and `trig.ts` (sine and cosine from + and * only, so every engine gives the same bits, which closes ADR-0014's unchecked `Math.sin`). fast-check 4.10.3 joins the web dev dependencies (ADR-0043, second opinion: agree with changes, all adopted).
  - C10.2b placement: `web/src/plot/layout.ts`, `layoutPlot(input, {size})` gives positions as data. The changed files sit at the centre (one at the centre point, several on rows in path order). Ring k holds k hops, and rings past `maxRings` (8) merge into one "8+" ring. Sectors are top-level packages, with tests in their own group. A segment spaces its modules by the chord at each row's own radius, wraps onto the band's rows, and becomes one counted aggregate when it cannot fit; an aggregate shows its weakest basis. Past 300 marks the largest segments aggregate first. Labels sit outside the mark, end-anchored on the left half, and are dropped on collision; past 50 marks the plot names nothing. `courseLine` gives the legs from the change outward, with each edge's basis and line from a lookup and a marked gap where a path was cut. Name-match tests have no hop distance, so the plot lists them as unplotted. The input is structural (`PlotInput`), because plot/ may not import the explorer.
  - **Hub fixture (ADR-0014 gate):** 900 direct dependents in 12 packages become 12 counted aggregates on a 220 px ring 1 (75 each, weakest basis confirmed); no module is lost. Whether the focused ring's labels stay legible is a rendering question, so it is judged in C10.3, where the plot draws.
  - Fixed on the way (cc11e58): the view took a file's module name in sort order, so `src/users.py` was `src.users` and chain split into two sectors.
- [x] C10.3 plot rendering
  - C10.3a drawing: `web/src/plot/Plot.svelte` draws a layout's data in SVG and computes no position; `plot-boundary.test.ts` fails on `Math` or arithmetic in a geometry attribute. It draws:
    - ring tints by depth, 0.75 px ring rules and ring labels ("1 hop 29") in the north gap;
    - sector ticks and sector labels with magenta changed counts;
    - aggregate bars as linear counts, with the weakest basis's line style;
    - node marks from `NodeGlyph`, and mark labels with a ground halo;
    - the "n changed" caption, the hatched not-analysed place and the double neatline.
    The anchors come from `anchors.ts`; a sector label gives way to the place, ring labels, marks and their labels. It renders on the server (snapshots for chain and fan-in), keys marks by path, and lab pages show it on prscope-c8 and the 2,000-module sample.
    - **Not done as asked:** the brief's neatline "graduated ticks" were retired in the handoff (CD1.4: "No degree ticks"); only sector-boundary ticks are drawn.
    - **Caller's duty:** the plot is laid out at the width it is drawn, never scaled down, so its text stays at 12 px; the lab does this, and the explorer must in C10.7.
  - C10.3b interaction: the plot is one tab stop with a roving focus (`keyboard.ts`, pure, tested as a key-press table). Left and Right move along a ring by bearing (wrapping), Up and Down move to the nearest bearing on the next ring with a stop, and Home goes to the change. Enter or Space selects; Escape clears. A ring's label is the first stop on its ring: focusing it emphasises its band (other bands fall back to the ground, as in E03), and Enter pins that. Every stop has a name ("src/users.py, source module, 1 hop, confirmed"), and the plot has a `<desc>` summary that counts related tests apart from modules. One tooltip (`PlotTooltip`) shows the path, hops and basis on hover after the delay, and at once on keyboard focus. Selection (thin ring) and focus (2 px ring) are both ink.
    - **Measured (dev build, 2,000-module sample):** mount 36–49 ms with 485 stops; a key press 1.6–9.4 ms. The production trace comes with the built explorer in C10.8.
    - **ADR-0014 hub gate:** 900 direct dependents give 12 aggregates; focusing ring 1 names each one ("pkg3, 1 hop: 75 modules, 75 confirmed; weakest confirmed"), and the list (C10.5) names the modules. The radial layout stays; layered columns are not needed.
- [x] C10.4 inspector. Selecting a module draws its course line: the report's own why-path, one leg per step from the change outward, in its edge's line style, with a hop badge and file:line on each leg; the marks and groups off the path dim. In this chunk the course line appears at once; the animated version is C12. `explorer/inspect.ts` turns a selection into data, and `Inspector.svelte` (E02) shows:
  - the path, source or test, hops and basis;
  - the legs as "file:line imports module" with each edge's basis, ending at the changed file;
  - the reason in plain words ("Conditional: the import at src/both_paths.py line 5 is inside a function.");
  - how many files reach it, and how many files in the report's graph import it directly;
  - the file's diagnostics, and a stronger path at a greater distance when the report has one;
  - "listed but not scored" for package-init-only and type-checking-only modules;
  - notices for a cut graph, a cut path or a step missing from the graph; Copy path; and the GitHub link.
  - **ADR-0044 amends T13:** one link from report data, built by `link.ts` from a re-validated slug, a 40-hex commit and a segment-encoded path; `web/tests/links.test.ts` refuses every other link. Second opinion: agree with changes, all adopted.
  - **New samples:** `large-synthetic-150` (hops 1 to 5, E11) and `conditional-imports` (conditional paths and a stronger longer path).
- [x] C10.5 list view + filters, in two commits over the size budget: a, the row, filter, count and fragment model (a9fae08); b, the UI. `explorer/Explorer.svelte` is the working surface: Plot · List, search, one chip per basis and "Show tests", the plot or the list, and the inspector, all on one state.
  - **List (E05):** tabs Changed · Direct · Transitive · Tests · Findings, each a sortable grid (path, hops, basis, via, origin; changed files show the change, findings the subject and finding). Via is the record's own why-path ("line 16 → model/report.py:21 → …"), from `inspect.legsFor`; a test row is its nearest, then strongest, record, as the plot places it. Sorting is total (key, then path, then id); missing hops or origins sort last both ways. `list.ts` is pure and cached per view.
  - **Filters and counts:** hiding a basis removes its rows and its marks (the plot is laid out again from the filtered input; the change is never removed). Tabs read "9 of 14" when filtered; a chip counts the rows of its basis whatever its own switch says. Search is a case-insensitive path substring: it filters the tables and dims (never moves) plot marks; "/" focuses it, Escape clears it. A filtered-empty table is a designed state with "Clear search and filters"; an empty table says what is absent.
  - **Shared state:** the selection is one id for plot, list and inspector, so it survives a view switch, and a filter that hides it clears it. View, tab, sort, hidden bases, tests, query and selection live in the URL fragment (`state.ts`): only non-defaults, in one order; every value is checked against a closed set or the report, so a hand-made link can only choose real states. No storage.
  - **Windowed:** fixed 36 px rows (44 px on coarse pointers, token `--list-row-height`), 8 rows of overscan, `aria-rowcount` and `aria-rowindex`; one tab stop with a roving row focus (arrows, Page Up/Down, Home, End, Enter, Escape). Measured (playwright, dev server, Chrome headless): 2,000-module sample, 34 rows in the DOM, 60 scroll steps of 600 px at a 13.3 ms median frame (p95 15.2 ms).
  - **Checked with playwright:** the main task with the keyboard only (List, Tests tab, sort by hops, select, back to Plot with the mark still pressed, back to List with the row still selected, "/" search, Escape) and the accessibility tree (a named grid, sortable column headers, a selected row, named gridcells). No sideways scroll at 360, 768, 1024 and 1440 with hostile paths, 2,000 rows and findings; below 600 px the table scrolls in its own frame.
  - **Follow-ups:** the inspector's leg labels cut a short path mid-name ("src/prscope/model/po:") at 1440 (C10.4 component, seen here); the phone layout, list first (C10.7); the score, tests and findings panels beside the list (C10.6).
- [ ] C10.6 score + tests + findings + key
- [ ] C10.7 states
- [ ] C10.8 single file + embedding

## C11 site
Time: planned 6 / actual —
- [ ] C11.1 shell + home
- [ ] C11.2 docs
- [ ] C11.3 live demo
- [ ] C11.4 build + deploy

## C12 motion and craft
Time: planned 10 / actual —
Gate: G7
- [ ] C12.1 motion plan
- [ ] C12.2 the sounding
- [ ] C12.3 course line
- [ ] C12.4 score + micro-interactions
- [ ] C12.5 scroll narrative
- [ ] C12.6 Stageshow demos
- [ ] C12.7 motion review
- [ ] C12.8 critique 2 + polish
- [ ] C12.G gate G7

## C13 release
Time: planned 8 / actual —
Gate: G8
- [ ] C13.1 accessibility
- [ ] C13.2 performance
- [ ] C13.3 security review
- [ ] C13.4 spec coverage + audit
- [ ] C13.5 README + docs
- [ ] C13.6 packaging
- [ ] C13.G gate G8
- [ ] C13.7 release

## Decisions
Decided in C1.6 (C1.6 brief numbering). Each has an ADR in docs/adr/ with options, checked facts and a second opinion. The C0 table used different numbers. Its old D6 (licence: MIT) was settled in C0 by the repository itself. Its old D5 (public `prscope`, private `prscope-sandbox`) was settled in C0 for `prscope`; ADR-0012 changed the sandbox to public. Its comment identity, `__init__` edges, parser Python and explorer delivery now live in ADR-0012, ADR-0005, ADR-0001 and ADR-0013.

| ID | Question | Decision | Changed from the starting position? | ADR |
|---|---|---|---|---|
| D1 | Runtime dependencies | None; Python ≥ 3.11; actions pin one recorded Python minor | refined: always pinned `setup-python`, git version in the determinism tuple | ADR-0001 |
| D2 | How code is read | Git objects only; hardened batch protocol; PR attributes isolated | refined | ADR-0002 |
| D3 | What is compared | merge-base…head, `-M50% -l1000`, `--all` diagnostic, behind-base limitation | refined | ADR-0003 |
| D4 | Module identity and roots | Path nodes, per-root index, `src/__init__` exception, per-snapshot roots, `roots-suspect` | refined | ADR-0004, ADR-0015 |
| D5 | Edge semantics | IR as written, but merged per kind; `attribute-or-submodule`; package-init edges unscored | **changed** (merge rule) | ADR-0005 |
| D6 | Basis and traversal | Four classes; best-path node basis; type-checking-only unscored | refined | ADR-0006 |
| D7 | Deleted and renamed modules | Head graph + ghosts (incl. type changes) + merge-base index and changed-file parses; generic finding | **changed** (no full base graph) | ADR-0007 |
| D8 | Test mapping | Imports through re-export hops; scoped name matches; two named lists | refined | ADR-0008 |
| D9 | Risk model | RISK_MODEL with exclusions, merge-base population, lower-bound floor | refined; active `__init__` changes count as reach (G0) | ADR-0009, superseded by ADR-0016 |
| D10 | Configuration | TOML from the merge-base; size cap; strict types; never fatal | **changed** (unknown keys warn, not fail) | ADR-0010 |
| D11 | Report contract | One field table; generated schema; UTF-8 byte budget; index edges | refined | ADR-0011 |
| D12 | Publishing and packaging | Two workflows, two composite actions, pip-less install, public sandbox | refined (sandbox now public); workflow-path and PR-files checks, trusted notices (G0) | ADR-0012, ADR-0017 |
| D13 | Frontend stack | Svelte 5 + Vite + Astro; TS 6; GSAP on the site only; budgets; two-level drift check | refined | ADR-0013 |
| D14 | Graph layout | Deterministic radial SVG, population-scaled rings, hierarchical aggregation | refined (layered columns as measured fallback) | ADR-0014 |

## Cuts
- **C9 close: a third colour theme** (safe-to-cut item 3; Day and Night only). C9 ran about 190% over its close brief (7.3 h against 2.5 h): the lab and shots harness, critique 1 and its 26 fixes. Every C9 deliverable is done, so the cut is the next item on the list; no chunk has started it.
- **C8 close: the site's scroll narrative** (safe-to-cut item 2; the site ships static). C8 ran about 105% over its close brief (4.7 h against 2.25 h): the sandbox and gate work (two sandbox rounds, forged-artifact and hijack cases, a T2 run) and a 3.15-only CI failure. Every C8 deliverable and G6 are done, so the cut is the next item on the list; no chunk has started it.
- **C7 close: the README animation** (safe-to-cut item 1). C7 ran 54% over its close brief (2.7 h against 1.75 h), and every C7 deliverable was already built and gated, so the cut is taken from the first item on the list, which no chunk has started. The README keeps a static image instead.

## Follow-ups
- **Publish log detail:** `no valid artifact` does not say which check refused it (schema or size); log the refusal kind (fixed words) in `publish-run`.
- **ADR-0033 residual:** publish checks the PR's current base branch when it runs, not when the report was made (a fork could retarget it); add a check that the report's base matches the PR's base.
- **`queue: max`:** ADR-0017 decision 8 and THREAT_MODEL §5.1 have it, but examples/fork-safe and the dogfood do not. Not settled at C8.G; settle it from the docs before the release (C13).
- **C8.7 dogfood first runs:** the analyze half ran on PR 8 and its report was right (the PR's 3 `[tool.prscope]` keys flagged; merge-base defaults gave `roots-suspect` and 7 `possibly-internal`, as A7 intends). C9's PR got the protected-path trusted notice (it changed `.github/`), so the first full comment is still to be read: check it on C10's pull request.
- **Removed-import findings:** PR 8's report lists "`markdown.py` no longer imports `prscope.reporting.text`" while `text.py` still exists; accurate, but possibly noise on refactors. Judge it on C10's comments (C9's had no report); if it recurs, decide with honest-impact whether a dropped import that still resolves is a finding.
- ~~Before C8.1, decide with an ADR how report.json bounds why-path length: every path is kept in full, so a chain of n modules gives about n²/2 path entries (G4 scope note). `max_report_affected` bounds the count only.~~ Decided in C8.0: ADR-0028 (per-record bound K = 32 plus a whole-report byte budget); C8.1 implements it.
- ~~Decide the basis of Python 3.15 explicit lazy imports (PEP 810) with an ADR before C7.1 (carried from C6; see the entry below).~~ Done in C7.0: ADR-0024.
- ~~Add ADR-0007's bulk-added-files fixture (a PR cannot push real importers out of the parse budget with added files) before C7.G.~~ Done in C8.0 (`tests/integration/test_bulk_added_files.py`), with a fix to the parse order.
- `test_builder_leaves_nothing_outside_its_directory` compares the whole system temp directory, so another application's file can fail it (DEBUG_LOG, C7.G). Narrow it to what git or the builder could write, by an explicit rule, not by loosening.
- ~~Write `tests/integration/test_large.py`~~ done in C8.G (no `slow` marker: about 13 s with the build).
- Optional: `prscope why --trace` for the C6 debug ladder (frontier hop by hop, chosen predecessor).
- ~~`bad-root` for a configured root missing from both snapshots.~~ Done in C7.5a.
- ~~Emit `roots-suspect` (ADR-0015, IR §2) before C7.4.~~ Done between C7.3 and C7.4: `build_graph` emits one per reason (`no-internal-edges`, `nested-src`, `possibly-internal`); thresholds are fixed `GraphPolicy` values; a match is a file importing a strongly matched name (IR §2). Still open from C5.2: `bad-root` for a configured root missing from both snapshots (needs C7.5's configured roots), `excluded-target`, and the symlink or submodule note on imports.
- ~~Decide before C7.4 applies the `analysis-truncated` floor whether a namespace-open name (A28: the index knows it) counts as a strong `possibly-internal` match.~~ Done: ADR-0026 excludes the name's own portions under the importers' roots; `namespace-packages` still fires through `lib/ns` until C7.5 reads its roots. Today `namespace-packages` (`from ns import plugin`, with `src/ns/` a namespace) fires `roots-suspect` and would get the floor, although its roots are right; this would change ADR-0015's rule, so it needs a superseding ADR.
- ~~Decide at the start of C6, with an ADR, the basis of Python 3.15 explicit lazy imports (PEP 810).~~ Done in C7.0 (ADR-0024). Not done in C5: no C5 brief included it. Until then a `lazy import` is an ordinary record, `confirmed` at top level on 3.15. Checked with context7 (`/python/cpython`, ast.rst): `ast.Import` and `ast.ImportFrom` gain `is_lazy` in 3.15 (`lazy import x`, `lazy from m import y`), and `__lazy_modules__` makes listed module-scope imports lazy too. Today such a statement is an ordinary record (confirmed at top level) on 3.15 and a syntax error on 3.11; a module loaded only on first use is arguably `conditional`. Also add it to IMPORT_RESOLUTION §10's limitations if it stays unmodelled.
- ~~Add `bindings` (an `__init__`'s module-level names) to the parse outcome before C5 resolves E8c and E22 (`attribute-or-submodule`).~~ Done in C5.2a: `FileFlags.bindings`, module scope including module-level blocks (the weaker claim, honest-impact 5).
- ~~Decide `max_ast_depth` with an ADR before G2.~~ Done: ADR-0022, 1,000, measured below CPython's ceiling.
- Publish PRScope to PyPI.
- ~~Run `gh auth refresh -s workflow` before the first push that adds `.github/workflows/`~~ Done: `gh auth status` lists the `workflow` scope (C0 close).
- ~~Decide in C1 whether to narrow the repo-graph `urllib` rule to `urllib.request`~~ Decided in C1.6: keep the stricter rule (ARCHITECTURE.md §5).
- Create `prscope-sandbox` as a **public** repository holding fixtures only, before C8.6 (ADR-0012).
- ~~Add the `gsap` ban to tools/repo_graph/rules.json in its own commit in C9.1 (ADR-0013).~~ Done in C9.1a, in the workspace commit (the C9.1 brief listed the rules there).
- **Impeccable version age (HC8):** 4.13.1 was published 2026-12-02 and installed in C0, under two weeks old. On or after 2026-12-16, reinstall it pinned with `npx impeccable@4.13.1 install --providers=claude --scope=project`, or pin an older release; record which (ADR-0038).
- **The CD1.1 brief text:** if the original prompt turns up, add it verbatim as an appendix to `docs/design/BRIEF.md`.
- **Node on this machine:** 24.14.0, while `.nvmrc` says 24.22.3 and jsdom and astro-eslint-parser declare 24.15 or later. Every check passed, but the pinned version is exercised only in CI.
- ~~Verify Django's default `tests.py` layout from Django's docs before C7.1 (ADR-0008).~~ Done in C7.0: ADR-0025.
- Show the active test patterns in the report's configuration section, and add README lines on adding `*_tests.py` or removing `tests.py` (ADR-0025 second opinion). Not done in C7.5a (the brief's config section lists roots and projects); due with C13.5's README.
- In C8.6, check whether `GET /pulls/{n}` needs Contents read under the publish permissions (ADR-0012).
- ~~Before C8.5's publish action runs `prscope publish`: the workflow-run verification (THREAT_MODEL §5.4 checks 0-4, ADR-0017's workflow path, base branch, protected paths and trusted notices) and the artifact download (size and entry checks, decompression cap, redirect without the token). C8.4 publishes to a PR number it is given; nothing may pass it a number from the artifact until then.~~ Done in C8.5a.
- ~~Write the incomplete report.json on an internal error in `analyze` (A21) before C8.5 uploads it with `if: always()`.~~ Done in C8.5a.
- Bring `tools/repo_graph/` under ruff lint and format in its own commit. C2.2 excludes it; at 100 columns it has 23 findings, 21 of them in build.py.
- ~~In C2.3 or later, add an autouse guard that refuses non-loopback sockets in tests ("no network in any test"). C2.2's brief did not include it.~~ Done in C8.4 (`tests/conftest.py`, `no_network`).
- In C6.1, add SPEC §11 case 3's linear `d → c → b → a` as its own catalogue entry. The C2.3 brief gave the name `chain` to the SPEC §5 F3 example, while TEST_STRATEGY §3 uses `chain` for the linear one; rename one of them and update TEST_STRATEGY then.
- ~~Add `python tools/dev.py workflows` and run it in `verify` (actions-security 9, TEST_STRATEGY workflow lint). It covers actionlint, zizmor and the grep gates: no `pull_request_target`, no `${{` in `run:`, no `pip install` under `actions/`, and 40-hex `uses:` pins. actionlint and zizmor become dev dependencies, each with a licence and age check. C2.5 linted ci.yml with one-off `uvx` runs of actionlint 1.7.12 (actionlint-py) and zizmor 1.32.0.~~ Done in C8.5b (ADR-0031).
- Decide in C3.3/C3.4 how a `path-rejected` diagnostic shows the rejected name: `Diagnostic.path` is `RepoPath | None`, so it needs `path=None` plus a capped, escaped rendering, which DATA_MODEL §3's fixed-vocabulary `detail` rule does not allow yet (second opinion, C3.1).
- ~~Add a crash test in C3.4/C3.5: a tree with a name holding the byte 0xFF and a name holding a newline gives valid UTF-8 JSON and two `path-rejected` diagnostics.~~ Done in C3.5 (`tests/test_cli_changes.py`, hostile-paths through `prscope changes --json`).
- C3.3 used `diff --raw` instead of the brief's name-status: the same records plus both modes, which the symlink and submodule rule needs. Still to build for G1: the 1,200-file rename fixture and `.gitattributes` fixture in the catalogue (`git-hostile`), and `behind_base` and partial-clone detection (C3.5).

## Errata
History is never rewritten; known faults in pushed commits are recorded here.
- **98d0f0b message:** "299 mutations of the worked-example golden" was not counted; the corpus is 276 keys, each dropped, duplicated under a new name and retyped, so 828 refused mutations (`pytest -k mutation`: 276 passed).
- **C8.5b over the ~200-line rule:** about 600 hand-written lines (actions 190, workflow rules 140, actionlint tool 90, dev.py 40, tests 90, ADR-0031 45).
- **C8.5a over the ~200-line rule:** about 1,250 hand-written lines (run 250, artifacts 120, client 50, notices 35, cli 90, incomplete report 55, policy 25, fake API 60, tests 560), split from the actions and workflows (C8.5b) as the brief allowed.
- **C8.4 over the ~200-line rule:** about 1,000 hand-written lines (client 200, context 80, publisher 100, cli 90, fake API 130, tests 400), split by the brief only if needed; client and publisher are tested together through the fake.
- **243cee6 Notes:** "no fixture yields a complete run without a merge-base" is wrong; a shallow clone gives an incomplete report (tests/test_cli_changes.py), so `gate` on an incomplete report can be tested; follow-up.
- **C8.3 over the ~200-line rule:** about 750 hand-written lines (view 250, cli 120, summary 50, renderer and risk changes 90, schema and policy 30, tests 190, ADR-0030 and docs 40), plus reviewed goldens.
- **C8.2 over the ~200-line rule:** about 900 hand-written lines (renderer 430, escaper 80, policy 30, tests 300, golden tooling 25, docs 35), plus reviewed goldens. Splitting escaping from the renderer would have needed an interim renderer and two rewrites of every golden comment.
- **C8.1b over the ~200-line rule:** about 750 hand-written lines (validator 400, cli 30, schema root kind 10, validator tests 230, contract and cli tests 70, docs 10).
- **C8.1a over the ~200-line rule:** about 1,100 hand-written lines (field table and emitter 420, writer 210, report model 60, config and policy 40, pipeline and cli 45, tests 280, ADR-0029 and docs 60), plus the generated schema, reviewed goldens and the graph. The brief allowed one a/b split; the writer, the table and the schema it emits are one contract.
- **5c87436 message:** its How verified line calls the fault fixed in ee55b83 a "bug", a word honest-impact 6 keeps out of commit messages; "fault" was meant.
- **5c87436 over the ~200-line rule:** about 210 hand-written lines (the gate G5 integration checks), after splitting the property tests into 4d1aa12.
- **C7.5b:** about 230 hand-written lines (renderer 85, cli 30, model and score 20, pipeline 6, tests 75, golden tooling 10), plus reviewed goldens.
- **C7.5a over the ~200-line rule:** about 700 hand-written lines (config 280, git reader 25, pipeline 120, report and cli 60, unit tests 210, fixture and integration tests 120), plus reviewed goldens. The brief allowed one a/b split, used for the explain-risk command.
- **f5e188f (report schema 0.6) over the ~200-line rule:** about 330 hand-written lines (report 95, Markdown 95, sentences 45, pipeline 15, tests 80) plus reviewed goldens; its own commit by the user's choice. The errata line was missed in that commit and is added here.
- **C7.4 over the ~200-line rule:** about 640 hand-written lines (score 150, model 90, policy 20, sentences 85, pipeline 35, unit tests 260). The C7.4 brief fixed it as one commit.
- **C7.3 over the ~200-line rule:** about 900 hand-written lines (risk 230, init change 115, model 95, policy 85, pipeline 60, unit tests 400, fixture and fixture tests 95). The C7.3 brief fixed it as one commit; the inert/active rule was planned as C7.3a and went in with it.
- **C7.2 over the ~200-line rule:** about 620 hand-written lines (test mapping 190, model 75, policy 17, pipeline 8, unit tests 250, fixture and fixture tests 65, docs 30). The C7.2 brief fixed it as one commit.
- **C7.1 over the ~200-line rule:** about 380 hand-written lines (model 58, test impact 42, pipeline 5, unit tests 165, fixture 67, fixture tests 37, docs 15). The C7.1 brief fixed it as one commit.
- **e532bb9 message:** it says the no-changed-file check covers "47 fixtures"; the catalogue has 33 (47 is the gate file's test count).
- **C6.5 over the ~200-line rule:** about 750 hand-written lines (report model 120, report graph 50, pipeline 90, why renderer 80, cli 30, Markdown 40, policy 25, tests 280, golden tooling 25, docs 15), plus reviewed goldens. The C6.5 brief fixed it as one commit; `import-dropped-in-change` went in its own commit first.
- **C6.4 over the ~200-line rule:** about 600 hand-written lines (changeset 150, traversal 55, model 60, policy and pipeline 40, unit tests 200, fixture tests and fixtures 115, oracle 40). The C6.4 brief fixed it as one commit. Its dictated header was 80 characters; the commit uses a 62-character subject.
- **C6.3 over the ~200-line rule after its a/b split:** a is about 250 hand-written lines (pipeline 75, fixtures 90, fixture test 60, docs 10), b about 230 (findings 120, model 45, tests 50, pipeline 15).
- **C6.2 over the ~200-line rule:** about 500 hand-written lines (traversal 150, model 75, policy 25, unit tests 140, oracle property 125). The C6.2 brief fixed it as one commit. Its dictated header was 83 characters; the commit uses a 71-character subject instead.
- **C6.1 over the ~200-line rule:** about 350 hand-written lines (traversal 90, model 40, unit tests 180, fixture test 40). The C6.1 brief fixed it as one commit.
- **a2a88b1 subject:** it starts with a UTF-8 byte order mark, added by PowerShell when the message was piped to `git commit -F -`, and it is 80 characters, over the 72 limit, as the C6.1 brief dictated it. Commit messages are now written through a Bash heredoc.
- **C5.5 over the ~200-line rule:** about 680 hand-written lines (renderers 200, pipeline 110, cli 45, model and escaper 40, CLI tests 110, self-check 100, other tests and goldens tooling 25, rule and fix 6), plus one reviewed golden. The C5.5 brief fixed it as one commit.
- **C5.4b over the ~200-line rule:** about 450 hand-written lines (builder 130, tests 280, catalogue 30, fixture test 45), after the brief's a/b split (C5.4a, the model, was about 330 with its tests).
- **C5.3 over the ~200-line rule:** about 400 hand-written lines (resolver 60, unit tests 190, catalogue rows 130, bindings fix and docs 20). The C5.3 brief fixed it as one commit.
- **C5.2b over the ~200-line rule:** about 850 hand-written lines (resolver 230, model 95, unit tests 300, fixture test 60, catalogue rows 230). The brief allowed one a/b split; the bindings went into C5.2a, and the decision table and its classification share one lookup, so they stay together.
- **C5.1 over the ~200-line rule:** about 780 hand-written lines (roots 230, unit tests 210, fixture test 65, catalogue fixtures and index tables 270). The C5.1 brief fixed it as one commit.
- **C4.1–C4.3 PROGRESS lines garbled:** 4b02b41, 9645dad and 0378710 wrote their C4 tick lines through PowerShell `python -c`, whose backtick escapes turned code spans into control characters (`\b`, `\a`) or dropped the backticks. Rewritten in the G2 verdict commit; a control-character scan of every tracked text file now finds none.
- **C4.5 over the ~200-line rule:** about 560 hand-written lines (pipeline 110, cache 45, renderer 90, cli 30, report 10, tests 240, goldens tooling 15), plus 105 lines of reviewed goldens. The C4.5 brief fixed it as one commit.
- **C4.4b over the ~200-line rule:** about 430 hand-written lines (aliases 85, dynamic 90, walker changes 60, tests 200). Splitting further would separate the dynamic-call reader from its tests.
- **C4.4a over the ~200-line rule:** about 500 hand-written lines (context walker 150, tests 240, fixture 70, ADR-0021 and docs 55). Splitting the context rules from their tests and fixture would leave a commit whose code its tests cannot exercise.
- **C4.3 over the ~200-line rule:** about 300 hand-written lines (extractor 70, policy 17, tests 205, docs 5). The C4.3 brief fixed it as one commit.
- **C4.2 over the ~200-line rule:** about 400 hand-written lines (parser 85, tests 230, catalogue 55, docs 10). The C4.2 brief fixed it as one commit.
- **C4.1 over the ~200-line rule:** about 560 hand-written lines (model 200, tests 250, ADR-0020 and DATA_MODEL 110). The C4.1 brief fixed it as one commit.
- **C3.5 over the ~200-line rule:** about 700 hand-written lines (pipeline, report, renderers, cli 380; golden tooling 120; tests 200), plus 162 lines of reviewed goldens. The C3.5 brief fixed it as one commit.
- **C3.4 over the ~200-line rule:** about 640 hand-written lines (reader 170, snapshot 170, tests 250, ADR-0019 and docs 50). The C3.4 brief fixed it as one commit.
- **C3.3 over the ~200-line rule:** about 720 hand-written lines (changes 230, classify and model 90, catalogue 100, tests 300). The C3.3 brief fixed it as one commit.
- **C3.2 over the ~200-line rule:** about 600 hand-written lines (runner 290, tests 250, ADR-0018 37, cli and policy 20). The C3.2 brief fixed it as one commit.
- **C3.1 over the ~200-line rule:** about 650 hand-written lines (model 339, tests 307). The C3.1 brief fixed it as one commit.
- **C2 commits over the ~200-line rule:** the C2.2 commit, about 510 hand-written lines (scanner 172, its tests 130, configuration and verify). The brief fixed it as one commit. C2.3a, about 510 lines (builder 330, tests 180). The builder alone is over the limit, and splitting it further would leave a commit whose code its tests cannot exercise. The C2.4 commit, about 420 lines (cli, pipeline, report, Markdown and the end-to-end tests); the brief fixed it as one commit.
- **C1 claims made before the check ran:**
  - 3f4cc9c says "MCP: n/a (json and dataclass options are as documented…)". `dataclass(slots=True)`, `StrEnum` and the `json.dumps` options were checked with context7 only before f4160b9.
  - d226805 says "graph-check: OK" without having run it in that exact state. It was re-run afterwards at d226805 in a temporary worktree (OK, 547 files), as 3f4cc9c records.
- **C1 commits over the ~200-line rule:**
  - a2ddd01: 232 lines (the worked examples kept whole);
  - 3f4cc9c: 255;
  - ca92d33: 430 (the C1.6c alignment, a brief-fixed commit);
  - 01d0619: 248;
  - the C1.G commit, which carries the G0 review fixes as one gate commit.
- **C1 close:**
  - PR 1 was merged during C1.G, before the close brief arrived, with subject `merge(C1): system design`. The close brief asked for `merge(C1): system design and decisions` and the PR title "C1: System design". The PR title and body were edited afterwards (bullets from `git log` plus the decision table). The merge commit is not rewritten.
  - Two MCP checks planned in C1 were run late, at close. `claude-code-docs` (planned for C1.6, subagent tool restrictions) confirmed that the `tools` field limits a subagent to the listed tools. The `github` server (planned for C1.G) confirmed PR 1 merged, 15 commits, 32 files. Neither changes any decision.
- **Subjects over the 72-character limit.** Six subjects are longer than the CLAUDE.md format allows:
  - 64bc00f (90 characters);
  - 1c36af3 (82);
  - 0e8a869 and 222d27f (75 each);
  - 047b056 and d3f4e40 (80 each).

  All were the headers dictated for C0. From C1 on, subjects stay at 72 characters or fewer, and a part a/b commit gets a distinct subject.
- **Older body format.** 64bc00f through 222d27f predate the bulleted body format set in CLAUDE.md at C0.5. They use prose paragraphs under the same headings (Chunk, What, Why, Alternatives, How verified, Notes).
- **Commits over the ~200-line rule:**
  - 0e8a869: 1,025 lines, the repo-graph tool in one part;
  - 779aada: 316 lines, where the C0.5 brief asked for one commit;
  - d3f4e40: 351 lines of templates.

  Vendored and generated files are excluded from these counts.
- **Wrong line count.** The cf09761 body says CLAUDE.md is 169 lines; it was 168.
- **No PROGRESS tick in C0.1–C0.6.** Those commits have none because docs/PROGRESS.md was only created in C0.7 (d3f4e40), which ticked all seven.
