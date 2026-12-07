# Test strategy, fixture catalogue and gates

Status: design, C1.7. This replaces SPEC §11's fixture mechanism (A33) and keeps all its required cases. Every gate here is a pass/fail condition recorded in docs/TEST_REPORT.md. Citations: `SPEC §n`, `A<n>`, `ADR-00nn`, `T<n>` (THREAT_MODEL.md), `P<n>` (RISK_MODEL.md §7), `E<n>` (IMPORT_RESOLUTION.md §12).

Facts checked (context7):
- Hypothesis `/hypothesisworks/hypothesis`:
  - a built-in `ci` profile ("`derandomize=True, deadline=None, database=None, print_blob=True`") is active when `CI` is set;
  - `settings.register_profile(name, parent, **kwargs)` and `load_profile`;
  - `st.recursive`, `@st.composite` and `RuleBasedStateMachine`.
- pytest `/pytest-dev/pytest`:
  - the session-scoped `tmp_path_factory`;
  - `--strict-markers` with markers declared in `pyproject.toml`.
- git-scm `git-mktree` (2.43): "Reads standard input in non-recursive `ls-tree` output format, and creates a tree object"; `-z` reads NUL-terminated input; gitlink entries "are always allowed to be missing".

## 1. Layers and what each proves

| Layer | Where | Proves | Runs in |
|---|---|---|---|
| **Unit** | `tests/unit/<layer>/` | Each pure function does exactly what its design doc says, per row of every decision table | `verify`, every commit |
| **Property** | `tests/property/` (Hypothesis) | The laws below hold for generated inputs, not just chosen ones | `verify` (profile `prscope-dev`); CI profile `prscope-ci` |
| **Fixture integration** | `tests/integration/*_fixtures.py` (blast, changeset, config, graph, index, resolution) | Every fixture repository gives exactly its `expected` data: changes, edges, affected, tests, findings, diagnostics, score | `verify` |
| **Golden** | `tests/golden/` | `report.json`, Markdown, job summary and the worked examples are byte-identical to reviewed files | `verify` |
| **Tripwire** | `tests/integration/test_gate_g2.py` (`test_tripwire_code_is_never_imported_or_run`) | Analysing code built to leave a trace if executed leaves none (T1, T2) | `verify` |
| **Static scan** | `tools/check_static_only.py` (`dev.py static-only`), tested by `tests/tools/test_check_static_only.py` | `src/prscope` has no `exec`, `eval`, `compile` in exec mode, `runpy`, `importlib.import_module`, `__import__`, or `subprocess` outside the runner or with `shell=True` (SPEC §11, HC1) | `verify` |
| **Publisher** | `tests/publish/` against a local fake GitHub API | Create, update, pagination, author and marker rules, PR verification, redirects without the token, retries, 403/404 fallback, artifact limits (T8, T10, T11, T17) | `verify` |
| **Workflow lint** | `python tools/dev.py workflows` | actionlint and zizmor are clean. Grep gates: no `pull_request_target`, no `${{` inside `run:`, no `pip install` under `actions/`, every `uses:` pinned by a 40-hex SHA (T4, T14) | `verify` from C2.5 |
| **Sandbox** | the public `prscope-sandbox` repository | Real PRs: same-repository, fork, second push, docs-only, failure, stale publish, Dependabot, first-time contributor (ADR-0012) | C8.6, before release |
| **Web unit** | `web/` (test runner chosen in C9.1 under HC8) | Data contract, mark grammar, number formatting, the code-point checker | web checks in `verify` from C9.1 |
| **Layout property** | `web/` | The layout is a pure function of the report: integer coordinates, same input gives the same output, no two node centres coincide, aggregates never show a stronger basis than their members (ADR-0014) | web checks |
| **Browser smoke** | Playwright (scripted), the `playwright` MCP for exploration | The explorer opens offline from one file; no CSP violation and no network request; the keyboard path; reduced motion snaps; the table view matches the plot | C10–C13 |
| **Screenshot review** | `python tools/dev.py shots` | Fixed fixtures in both themes and three widths match approved images; changes are reviewed under the design-review skill | C9–C13 |

**Property tests (Hypothesis).** These rules apply to all of them:
- **Profiles.** `prscope-ci` has parent `ci`, `max_examples=500`. `prscope-dev` has parent `default`, `max_examples=100`, `derandomize=True` (so `verify` is repeatable). Both are loaded in `tests/conftest.py`.
- **No database.** No example database is committed.
- **Shrinking.** A failure shrinks to a minimal case, which is added as an explicit `@example`.

The laws:
- **Parse totality.** `parse(bytes)` returns `Parsed` or `NotParsed` for any `st.binary(max_size=64 KiB)`, and for generated near-Python text with deep nesting. It never raises (static-only 2).
- **Order independence.** Permuting tree entries and discovery order gives the same index, edges and report bytes (HC4).
- **Traversal oracle.** On random graphs with at most 12 nodes, random kinds and bases and at least one cycle, the BFS result equals a brute-force oracle that enumerates all simple paths. The check covers `hops`, `why` (shortest, then strongest, then lexicographic), best basis, `origins`, `package_init_only` and `type_checking_only` (ADR-0006).
- **Score laws.** RISK_MODEL P1–P7 hold, including the dilution counterexample as an `@example`.
- **Escaping.** No Markdown output contains an unescaped `<`, `|` or `@` from input, and no JSON-in-HTML output contains `</`, U+2028 or U+2029 (A14).
- **Validator.** Every mutation of a golden report is rejected; `bool` and `1.0` are not ints (ADR-0011).
- **Configuration.** The validator never raises, and invalid input always falls back to defaults with a diagnostic (ADR-0010).

**Goldens.** Goldens change only through `python tools/dev.py goldens --update <name>`. It rewrites the named files and prints the diff. The commit carries the diff and a reason line, under "How verified". Tests never write goldens, and CI fails on any golden change it did not commit. Version fields (`tool.version`, `tool.python`, `tool.git`) are normalised before comparison (ADR-0001).

**Tripwires.** The `tripwire` fixture contains files that would leave a trace if executed. The test runs the CLI as a subprocess, `python -I -m prscope analyze`, from a temporary directory, and asserts:
- no file appears anywhere under the temporary root or `$HOME` stand-in;
- no environment marker is set, and the process's own `sys.modules` stays free of fixture names (checked through an introspection dump in the test build only);
- the exit code is 0 and the report lists the files as parsed.

**Fake GitHub API.** A `http.server` runs on 127.0.0.1 in a thread, with a second server as the redirect target for artifact downloads. Every request is recorded, and tests assert on method, path, headers and body:
- the `Authorization` header is present only on API-host requests, **never** on the redirect host (T11);
- `X-GitHub-Api-Version` is the pinned value;
- pagination via `Link`, 5xx retries (2), no retry on 4xx;
- the 403/404 fallback to the job summary;
- the four PR checks (THREAT_MODEL §5.4);
- the comment-identity rules (A22);
- zip bombs, `../` names and oversize artifacts.

## 2. The fixture builder

Fixtures are **built in code as real git repositories**, never from hand-made archives and never through a working tree. `tests/support/repo_builder.py` (C2.3) writes objects directly:
1. **Repository.** `git init --bare --template= --object-format=<sha1|sha256>` in `tmp_path`.
2. **Blobs.** All blobs in one `git hash-object -w --no-filters --stdin-paths` call, reading scratch files named by index. A symlink is a blob holding the target, with mode `120000`. A submodule is a gitlink with mode `160000` pointing at an object id that does not exist, which mktree allows.
3. **Trees.** Each directory level via `git mktree -z`, bottom-up. Because names never touch a filesystem, paths a filesystem would refuse (a newline, invalid UTF-8, `con.py` on Windows) can still be tested.
4. **Commits.** Via `git commit-tree`, with fixed author, committer, dates and messages, so commit ids are identical on every machine and goldens can contain SHAs. Then `git update-ref`.

The builder is test code. It uses argument-list subprocess calls with a scrubbed environment, like the product's runner, and lives outside `src/`, so HC1's runner rule is not affected.

**Fixture definition (as built in C2.3).** A fixture is a `Fixture` value in `tests/support/catalogue.py`, with these parts:
- `base`: a dict of `path → bytes | Executable | Symlink(target) | Gitlink(oid)`;
- `head`: a list of changes (`Add`, `Modify`, `Delete`, `Rename`, `ChangeMode`, `AddSymlink`, `AddSubmodule`). Merge shapes add a list of commits when C3 needs them;
- `expected`: the facts a test checks, and only facts the fixture determines. The configuration is the base `pyproject.toml` entry.

The session fixture `repo(name)` builds each catalogue entry once. When the catalogue grows, it may split into one module per fixture under `tests/fixtures/`. The IMPORT_RESOLUTION examples are the `EXAMPLES` keys of `tests/integration/test_gate_g3.py` (`e01_attribute` … `e23c_stdlib_stem`), one key per variant.

Generated fixtures take `(seed, size, shape)`. Every fixture builds in both object formats unless marked `sha1-only`.

## 3. Fixture catalogue

"Used by" names test files. Every fixture is also run by one of `tests/integration/*_fixtures.py` and has a golden report.

| Fixture | Contains | Change modelled | Used by |
|---|---|---|---|
| `pair` | `a.py`; `b.py` imports `a` | modify `a.py` | `unit/analysis/test_blast_radius.py`, `golden/` |
| `fan-in` | the SPEC §2 repository with tests | modify `auth.py`; variant: also delete `notifications.py` while `admin.py` imports it (DATA_MODEL §11) | `unit/analysis/test_blast_radius.py`, `test_related_tests.py`, `test_risk.py` (R0, cross-check 43) |
| `chain` | `d → c → b → a` | modify `a` | `unit/analysis/test_blast_radius.py` |
| `cycle` | `a ↔ b`, `c → a` | modify `a` | `unit/analysis/test_blast_radius.py`, `property/test_traversal.py` (seed case) |
| `relative` | E5, E6, E7, E8 (a, b, c), E9 | modify the relative targets | `unit/analysis/test_resolver.py` |
| `absolute` | E1–E4, aliases, multi-name and parenthesised imports | modify targets | `unit/analysis/test_resolver.py` |
| `src-layout` | `src/` as a root; variant: `src/__init__.py`, so `src` is a package with relative imports (ADR-0004) | modify a module | `unit/analysis/test_roots.py` |
| `init-packages` | packages, re-exports (E18), merge-by-kind (E21), attribute-or-submodule (E22); a version-bump variant (R7) and active-change variants (R8, R8b, a `_compat.py` edit behind an eager import, ADR-0016) | modify `core.py`; modify `__version__` | `unit/analysis/test_resolver.py`, `test_blast_radius.py`, `test_risk.py` |
| `namespace-packages` | E10; an open-namespace import | modify `ns/mod.py` | `unit/analysis/test_roots.py`, `test_resolver.py` |
| `external-lookalike` | E11 (`utils/requests.py`, `import requests`, an informational `possibly-internal`); E12 (`logging.py` shadowing the stdlib); a `[project] dependencies` shadow; E23 and variants (`backend/core` with no roots configured, a strong match; the PR deletes `__init__.py`; a `myapp/logging.py` stem; ADR-0015) | modify the look-alike | `unit/analysis/test_resolver.py` |
| `missing-module` | E13 | modify `app/main.py` | `unit/analysis/test_resolver.py` |
| `deleted-module` | `users.py` imports `auth` | delete `auth.py`; variants: type-change `auth.py` to a symlink (ADR-0007), `deleted-module-unused` (nothing imports it) | `integration/test_removed_modules.py`, `test_risk.py` |
| `renamed-module` | E20 | rename `auth.py` with one importer updated and one not; variants: `renamed-module-updated` (every importer updated), `renamed-module-same-name` (a move between roots that keeps the dotted name), `roots-moved` (an added `src/__init__.py` moves the roots, ADR-0007 caveat) | `unit/git/test_changes.py`, `integration/test_removed_modules.py` |
| `multi-change` | `auth.py`, `billing.py` and their importers; `billing` imports `auth` | modify both | `unit/analysis/test_blast_radius.py` |
| `syntax-error` | invalid syntax; NUL bytes; Python 3.14-only syntax under a 3.11 run | modify a sibling | `unit/analysis/test_parser.py`, `golden/` (Limitations) |
| `conditional-imports` | E15, E16; a TYPE_CHECKING-heavy hub (150 importers); a shortest-conditional with a longer-confirmed path | modify the targets | `unit/analysis/test_resolver.py`, `test_blast_radius.py`, `test_risk.py` |
| `dynamic-imports` | E17 | modify `plugins/csv_export.py` | `unit/analysis/test_parser.py`, `test_resolver.py` |
| `tests-importing` | direct test imports; a public-API test through `__init__` re-exports; in-function test imports; a name-only match; an ambiguous stem across 30 apps (ADR-0008) | modify the modules | `unit/analysis/test_related_tests.py`, `test_risk.py` |
| `conftest-scope` | `tests/api/conftest.py` with tests below it | modify the conftest | `unit/analysis/test_related_tests.py` |
| `monorepo-two-projects` | E14, with and without projects; an unconfigured variant that triggers `roots-suspect` | modify `utils.py` | `unit/analysis/test_roots.py`, `golden/` |
| `no-python-change` | any repository | modify `README.md` only | `golden/` (no-Python report), `unit/analysis/test_risk.py` (R3) |
| `config-changed` | `[tool.prscope]` at the merge-base | the PR edits weights and `exclude`; variants: an unknown key, `true` and `25.0` values, TOML 1.1 syntax, 300 KiB of nested arrays (ADR-0010) | `unit/test_config.py`, `integration/test_config_fixtures.py`, `golden/` |
| `hostile-content` | 100,000 nested parentheses; NUL bytes; a 1,000,001-byte file; latin-1 bytes with a `# -*- coding: latin-1 -*-` cookie; a UTF-8 BOM; 5,001 imports in one file | modify a sibling | `unit/analysis/test_parser.py`, `property/test_parse.py` (seed cases) |
| `hostile-paths` | names with spaces, `é`, CJK, emoji, a leading `-`, quotes, backticks, `@user`, `<!-- PRSCOPE_REPORT -->`, `a</script>b`, a newline, invalid UTF-8 bytes, ``we`ird|<b>@user.py`` (SPEC §11) | modify each | `unit/git/test_snapshot.py`, `unit/reporting/test_escape.py`, `golden/`, browser smoke (`</script>`) |
| `symlink-and-submodule` | a symlink to `../../etc/passwd`; a symlinked `.py`; a gitlink entry | add them | `unit/git/test_snapshot.py` |
| `git-hostile` | `.gitattributes` with `*.py -diff` and `*.py diff=x`; a 1,200-file rename; a criss-cross merge history (two merge bases); a head 3 commits behind base | as described (ADR-0002, ADR-0003) | `unit/git/test_changes.py`, `test_runner.py` |
| `tripwire` | module-level code that writes a file and sets a variable; `setup.py`, `conftest.py`, `sitecustomize.py` and `prscope/__init__.py` at the root; a `.pth` file | modify one of them | `security/test_tripwire.py` |
| `large-synthetic` | generated from `(seed, n_modules, layers, fan_in, cycle_ratio)`. Shapes: `layered-2k` (SPEC §11.16), `layered-5k`, `cap-20k`, `tree-100k-entries` (T15), `dilution` (960 added empty files) | modify a low-layer module | `integration/test_large.py` (marker `slow`), `tools/dev.py bench`, browser smoke |

**Hand-built inputs (no repository).** These are kept as data files:
- RISK_MODEL R0–R8b as `Counts` (`unit/analysis/test_risk.py`);
- graph and report objects for renderer goldens;
- the break-ui worst-case report for the explorer (C10.7).

## 4. SPEC §11 cases → fixture and test

| # | Case | Fixture | Test file |
|---|---|---|---|
| 1 | One file importing another | `pair` | `unit/analysis/test_blast_radius.py` |
| 2 | Multiple direct dependents | `fan-in` | `unit/analysis/test_blast_radius.py` |
| 3 | Multi-level chains | `chain` | `unit/analysis/test_blast_radius.py` |
| 4 | Circular imports | `cycle` | `unit/analysis/test_blast_radius.py` |
| 5 | Relative imports (including beyond top) | `relative` | `unit/analysis/test_resolver.py` |
| 6 | Absolute imports and `__init__` edges | `absolute` | `unit/analysis/test_resolver.py` |
| 7 | External packages | `external-lookalike` | `unit/analysis/test_resolver.py` |
| 8 | Missing modules | `missing-module` | `unit/analysis/test_resolver.py` |
| 9 | Deleted modules | `deleted-module` | `integration/test_removed_modules.py` |
| 10 | Renamed modules | `renamed-module` | `unit/git/test_changes.py`, `integration/test_removed_modules.py` |
| 11 | Multiple changed files | `multi-change` | `unit/analysis/test_blast_radius.py` |
| 12 | Syntax errors and NUL bytes | `syntax-error` | `unit/analysis/test_parser.py` |
| 13 | `__init__.py` packages | `init-packages` | `unit/analysis/test_resolver.py` |
| 14 | Namespace packages | `namespace-packages` | `unit/analysis/test_roots.py` |
| 15 | Tests importing modified modules | `tests-importing` | `unit/analysis/test_related_tests.py` |
| 16 | Large graphs (2,000 modules, < 20 s, two identical runs) | `large-synthetic` `layered-2k` | `integration/test_large.py` |

The additional SPEC §11 tests:
- risk in isolation: `unit/analysis/test_risk.py`, R0–R7;
- no affected modules: the `pair` leaf variant;
- no Python changes: `no-python-change`;
- escaping: `hostile-paths`;
- publishing: `tests/publish/`;
- security regression: `security/test_static_scan.py`.

## 5. Gates

A gate passes only when **every** condition holds on a clean checkout. `python tools/dev.py verify` must be green first. The verdict goes in docs/TEST_REPORT.md with command output, and the PR does not merge without it.

- **G0 (C1.G), design.**
  - Every design document exists.
  - Every amendment is decided.
  - ADR-0001–0014 are present, each under 50 lines.
  - A consistency sweep finds no contradiction (policy values, D-numbers, codes, wording).
  - A whole-set second opinion has been answered.
  - The pre-mortem is recorded.
- **G1 (C3), git layer.**
  - Every fixture's `ChangedFile` list and both snapshots equal `EXPECTED`, in SHA-1 and SHA-256.
  - `hostile-paths`, `symlink-and-submodule` and `git-hostile` produce exactly their expected diagnostics, with no exception.
  - The runner rejects non-hex and dash-leading values.
  - The batch reader handles `missing` and checks echoed oids.
  - `.gitattributes` in the PR changes no git output (ADR-0002).
  - Two runs give identical objects.
  - CI is green on Linux and Windows (the Windows leg is safe-to-cut item 7).
- **G2 (C4), parsing.**
  - The parse-totality property passes 500 `prscope-ci` examples.
  - `hostile-content` and `syntax-error` produce the exact diagnostics.
  - `tripwire` leaves no trace.
  - `ImportRecord`s for every E1–E22 statement equal `EXPECTED`.
  - Parse results are reused by blob id (a counter in tests).
- **G3 (C5), resolution and graph.**
  - Every E1–E22 edge set equals IMPORT_RESOLUTION §12 exactly: kind, basis, reasons, lines.
  - SPEC §11 cases 1, 5–8, 13 and 14 pass at graph level.
  - The order-independence property passes.
  - `prscope graph` on this repository agrees with `tools/repo_graph` on every Python edge (PROGRESS C5).
- **G4 (C6), blast radius.**
  - SPEC §11 cases 2–4 and 9–11 pass, and case 16 passes within its budget.
  - The traversal-oracle property passes.
  - The ghost, type-change and roots-caveat fixtures give their findings.
  - Two runs give byte-identical `report.json`.
- **G5 (C7), tests and score.**
  - Case 15 and the `tests-importing` variants pass.
  - The R0–R7 goldens are exact.
  - P1–P7 hold under `prscope-ci`.
  - The configuration properties hold, and `config-changed` gives exact diagnostics and findings.
- **G6 (C8), report and action.**
  - Goldens for every fixture pass (`report.json`, Markdown, summary).
  - 100 % of the validator mutation corpus is rejected, and the schema drift check is clean.
  - The fake-API publisher suite passes, including "token never sent to the redirect host" and "token never logged" (a sentinel token is searched for in captured logs).
  - Workflow lint is clean.
  - The sandbox shows:
    - exactly one comment on a same-repository PR and on a fork PR;
    - a second push edits that same comment;
    - a stale publish is refused;
    - a docs-only PR updates the comment;
    - an incomplete run replaces the comment;
    - a timed-out or cancelled run gets the trusted "no analysis" notice, and a re-run picks its own attempt's artifact;
    - a fork PR that edits the analyze workflow, adds one with the same name, or edits a protected local action gets only the trusted notice;
    - a second fork's PR sharing a victim's head SHA cannot cancel the victim's publish;
    - a PR against a base branch not listed gets nothing;
    - the observed `workflow_run.path` format is recorded (ADR-0017).
  - Dogfooding on this repository works.
  - The level distribution and comment length over all dogfood and sandbox PRs are recorded; more than half HIGH on ordinary PRs fires ADR-0009's revisit trigger (pre-mortem 5).
- **G7 (C12), craft.**
  - design-review passes on every view.
  - Reduced motion snaps all motion.
  - No CSP violation and no network request in any Playwright run.
  - The keyboard path completes the core tasks.
  - The approved screenshots match.
  - chrome-devtools traces show no task over 50 ms during transitions on the 2,000-module sample (`web/samples/large-synthetic-2000.json`; ADR-0061 replaced the never-built `hub-900`).
  - The size budgets of ADR-0045 (CSS as amended by ADR-0056) are met.
- **G8 (C13), release.**
  - SPEC §10 is reviewed point by point, with evidence.
  - T1–T18 each point at a green test.
  - The performance targets in §6 are measured and met, or the miss is recorded with a decision.
  - The accessibility audit is complete.
  - Every SPEC §14 acceptance criterion has evidence in TEST_REPORT.md.
  - The level distribution is re-recorded on the release candidate.
  - The release checklist is done.

## 6. Performance targets and measurement

Targets come from ARCHITECTURE §9. They are measured, never estimated (HC8), and recorded in docs/BENCHMARKS.md with the runner image, CPU count, and Python and git versions.

| Target | Measured by | How |
|---|---|---|
| 5,000 modules analysed in < 10 s | `python tools/dev.py bench --shape layered-5k` on `ubuntu-latest` (a workflow-dispatch job) | wall time per stage with `time.perf_counter_ns` (bench harness only; the product never reads a clock); median of 5 runs after 1 warm-up |
| SPEC §11.16: 2,000 modules in < 20 s, two identical runs | `integration/test_large.py` (marker `slow`, CI only) | the test asserts the time and byte equality |
| Install plus analysis < 30 s | sandbox runs (C8.6) | step durations from the run's jobs API, median of 5 PRs |
| Fetch time on a large repository | C8.6 against a large public repository (read only) | full history (`fetch-depth: 0`) against an incremental deepen until the merge-base appears; C8.5 adopts the faster one that always finds the merge-base (pre-mortem 6) |
| Memory | bench on Linux | peak RSS from `resource.getrusage` (Linux only, so Windows reports "not measured") |
| Comment ≤ 60,000 UTF-8 bytes | golden worst-case render at every cap | the test asserts the size |
| Explorer usable < 1 s after load | chrome-devtools on the 2,000-module sample (the cap) and the 150-module sample (ADR-0061) | the end of the startup long task (the main thread free for input) at 4× CPU throttling; median of 5. v0.1.0 misses it on the cap: 1,384 ms (ADR-0061) |
| Explorer JS ≤ 222,000 B, CSS ≤ 73,000 B, fonts ≤ 100,000 B base64, shell ≤ 400,000 B without data (ADR-0045; CSS amended by ADR-0056) | the explorer build script | byte counts of the inlined sections; the build fails over budget |

If a target is missed, the bench output is recorded, the debug-protocol skill runs, and either the code changes or an ADR changes the target. A target is never quietly relaxed.
