# Test report

Status values: `pass`, `fail`, `not run`, `not verified`. Evidence is a command with its real output, a CI run link, a screenshot path or MCP evidence; never an assertion without one.

## Gates

| Gate | Chunk | Verdict | Evidence |
|---|---|---|---|
| G0 | C1.G | **pass** | see "G0 evidence" below |
| G1 | C3.G | **pass** | see "G1 evidence" below; CI run 47134061841 |
| G2 | C4.G | **pass** | see "G2 evidence" below; CI run 47159142841 |
| G3 | C5.G | **pass** | see "G3 evidence" below; CI run 47179820062 |
| G4 | C6.G | **pass** | see "G4 evidence" below; CI run 47199073546 |
| G5 | C7.G | **pass** | see "G5 evidence" below; CI runs with the C7 pull request |
| G6 | C8.G | **pass** | see "G6 evidence" below; sandbox runs (private repository) |
| G7 | C12.G | **not passed; skipped by the maintainer's decision (2026-12-07)** after 17 rounds. Tokens, states, mark grammar, motion, honesty and offline pass; fidelity did not reach a clean round | see "G7 evidence", "G7 re-run" and rounds 3 to 17 below; open items in issues #13 to #18 |
| G8 | C13.G | not run | |

## G0 evidence (2026-12-03)

Pass conditions from TEST_STRATEGY.md §5:
1. **Every design document exists.** ARCHITECTURE, IMPORT_RESOLUTION, DATA_MODEL, RISK_MODEL, THREAT_MODEL, TEST_STRATEGY and PREMORTEM are in docs/architecture/.
2. **Every amendment is decided.** A1–A33 each have an accepted or changed status naming an ADR (or "small, no ADR" for A33). `grep -c 'proposed (' docs/SPEC_AMENDMENTS.md` gives 0.
3. **ADRs.** ADR-0001–0017 are present. ADR-0009 is superseded by ADR-0016. The longest is 47 lines (`wc -l docs/adr/*.md`).
4. **Consistency sweep.** A read-only subagent audited the six architecture documents, the ADRs, SPEC_AMENDMENTS, rules.json and CLAUDE.md, and listed 33 mismatches. All are fixed in the C1.G commit except two, which are explained:
   - **The gitcli version citations** (2.52 against 2.56) are both accurate. Each records the page version read at that time.
   - **The edits to CLAUDE.md** (the `goldens` command, subprocess scoped to `src/`, the determinism tuple, GSAP for the site only) follow the C1.G brief's instruction to fix mismatches across CLAUDE.md.
5. **Whole-set second opinion.** Weak points and attack, with the answers:
   - **W1, wrong roots look external:** fixed by ADR-0015 (`possibly-internal`, a lower-bound floor).
   - **W2, package-init side effects score LOW:** fixed by ADR-0016, which supersedes ADR-0009.
   - **W3, a killed run leaves a stale comment:** fixed by ADR-0017 (a trusted "no analysis" notice).
   - **Attack: a fork swaps its analyze workflow to forge its own report:** fixed by ADR-0017 (the workflow-path check, protected paths and the base-branch check). The "maintainers can re-run it" claim is withdrawn.
   - **A second review of ADR-0015–0017:** "agree with changes" on all three, and all changes are adopted:
     - the strong match is computed on both snapshots;
     - the path-based active-`__init__` rule with a closed inert list, and R8/R8b;
     - an ID-keyed concurrency queue, the PR lookup by head, configurable protected paths and the base-branch check.
6. **Pre-mortem.** Recorded in docs/architecture/PREMORTEM.md: eight failure modes, and four design changes applied (roots shown in the footer, level distribution recorded, fetch strategy measured, the job-summary note).
7. **Checks.**
   - `python tools/dev.py graph-check`: OK (see the C1.G commit).
   - The forbidden-word and secret scans on the staged diff are clean.

Verdict: **G0: PASS.** Implementation may start (C2). The facts not yet checked are listed under "Not verified".

## G1 evidence (2026-12-03)

The gate tests are in `tests/integration/test_gate_g1.py` (commit d4af6b3). Each item below names the test that proves it.

1. **The change list equals an independent computation.** `test_every_fixture_matches_an_independent_computation` covers all 9 catalogue fixtures in SHA-1 and SHA-256 (18 cases). The independent side:
   - uses the builder's own git helper with a different environment;
   - runs plain `merge-base` and `diff --name-status -z -M50%`;
   - parses the result separately and restates the path rules independently.

   It compares the merge-base, every (kind, path, old path), the `path-rejected` count and `is_python`.
2. **Hostile paths round-trip byte for byte.** `test_hostile_paths_round_trip_byte_for_byte`: the 8 acceptable names of `hostile-paths` come back identical through:
   - `changed_files`;
   - the snapshot listing and blob reads;
   - `report.json`;
   - `prscope changes`.

   The newline name and the invalid UTF-8 name are `path-rejected`.
3. **No path in a shell string.** `test_no_path_is_ever_part_of_a_shell_string` parses every file under `src/` with `ast`:
   - every `shell=` is the constant `False`;
   - there is no `os.system` or `os.popen`;
   - `subprocess.run` and `Popen` appear only in `git/runner.py`, and always on the `argv` list built there.

   `python tools/dev.py static-only`: `static-only OK: 22 files, 0 offenders`.
4. **Refs are rejected before any other git command runs.**
   - `test_option_like_or_spaced_refs_run_no_git_at_all`: `--upload-pack=touch x`, `-n1`, `a b` and `main<TAB>tab` start no process at all.
   - `test_a_blob_id_is_rejected_before_any_other_git_command`: a blob id fails at `rev-parse --verify --end-of-options <id>^{commit}`, and no `diff`, `merge-base`, `ls-tree`, `cat-file` or `rev-list` runs.
   - The runner unit tests reject non-hex and dash-leading values.
5. **No file content is read from the working tree.** `test_no_content_is_read_from_the_working_tree`: the `fan-in` report is byte-identical in four states:
   - from the bare repository;
   - from a checkout;
   - from the checkout with every work-tree file overwritten and `* -diff` written to `.gitattributes`;
   - from the checkout with everything except `.git` deleted.

   The runner test `test_pr_and_home_attributes_do_not_steer_git` shows plain git printing `-` under the same attributes, while the runner prints `2 1`.
6. **A symlink to `/etc/passwd` is never opened.** `test_a_symlink_to_etc_passwd_is_never_opened`: with `open`, `io.open` and `os.open` guarded and blob reads recorded, symlinks to `/etc/passwd` and `../../.git/config` are never opened and never requested by blob id. Each gets `symlink-skipped`.
7. **Other TEST_STRATEGY G1 conditions.**
   - `test_rename_limit_and_behind_base`: 1,200 edited renames give `rename-limit-hit`, and a head 3 commits behind base gives `behind_base` 3.
   - Criss-cross history gives `multiple-merge-bases` (`tests/unit/git/test_changes.py`).
   - The batch reader handles `missing` and refuses a reply for another id (`test_the_batch_reader_checks_the_echoed_id`).
   - Two runs give identical reports.
8. **Benchmark at 5,000 modules.** docs/BENCHMARKS.md, "Git layer": changed files 0.036 s, listing 0.481 s, reading all 5,250 Python files 1.789 s, each the best of 3.
9. **Checks.**
   - Local `python tools/dev.py verify`: OK, 293 passed.
   - `graph-check OK: 636 files, 191 edges, 0 without purpose, 0 stale outputs, 0 forbidden edges (8 rules)`.
   - CI run 47134061841 on PR 3 at d4af6b3 (git 2.56.1 on Linux, 2.56.1.windows.1 on Windows):

| CI leg | Result |
|---|---|
| ubuntu-latest, Python 3.11 | `293 passed in 10.14s`, `verify OK: 6 steps` |
| ubuntu-latest, Python 3.15 | `293 passed in 9.51s`, `verify OK: 6 steps` |
| windows-latest, Python 3.11 | `293 passed in 91.55s`, `verify OK: 6 steps` |
| windows-latest, Python 3.15 | `293 passed in 104.78s`, `verify OK: 6 steps` |

Scope notes:
- Checked at chunk close: git-scm git-cat-file (last updated in 2.56.0), `--buffer`: "Normally batch output is flushed after each object is output, so that a process can interactively read and write from `cat-file`." ADR-0019's one-request-in-flight reader relies on this.
- The `git-hostile` and `symlink-and-submodule` cases are built inside the tests (`commit-tree`, the `listing` fixture), not as catalogue entries. The builder has no merge shapes yet.
- Snapshot listings are compared exactly on the `listing` fixture (both formats), on `hostile-paths` and on the 5,000-module synthetic repository, not on every catalogue fixture.

Verdict: **G1: PASS.**

## G2 evidence (2026-12-03)

The gate checks are in `tests/integration/test_gate_g2.py` and `tests/property/test_parse.py` (commit 5225034). The static-only scan's own tests are in `tests/tools/test_check_static_only.py` (commit eabdc31). Each item names its proof.

1. **The parser never raises (properties, `prscope-ci`).** `HYPOTHESIS_PROFILE=prscope-ci`, locally. Every input goes through `parse_module`, `extract_imports` and `ParseCache.outcome`:
   - `test_arbitrary_bytes_never_raise` (up to 64 KiB): 500 passing, 0 failing.
   - `test_mutated_valid_sources_never_raise`: 500 passing, 0 failing, 27 invalid. The inputs are every `src/prscope` module and catalogue source, with bytes deleted, inserted and swapped.
   - `test_deep_near_python_never_raises`: 500 passing, 0 failing. Eleven openers, nested up to 4,000 deep.
   - No counter-example was found, so there were none to keep as unit tests.
   - CI sets `CI`, so all four legs below also ran these under `prscope-ci`.
   - Scope: random bytes mostly end at the decode check (typical runtime under 1 ms). The mutated sources (about 0–5 ms) and the deep text (about 0–22 ms) reach the parser and the walker.
2. **Nothing from the analysed repository runs (tripwire, T1 and T2).** `test_tripwire_code_is_never_imported_or_run`:
   - The `tripwire` fixture is checked out to a real working tree: `setup.py`, `conftest.py`, `sitecustomize.py`, `usercustomize.py`, `prscope/__init__.py`, `prscope/cli.py`, a `.pth` file and app modules. Each writes a sentinel and raises `SystemExit` if run.
   - The analysis runs in a `python -I` child, from inside the checkout, with the checkout as `--repo`. Exit 0, empty stderr, all 11 files parsed.
   - The sentinel exists nowhere.
   - No module in `sys.modules` has a file in the checkout or the repository. The checkout and `''` are not on `sys.path`.
   - `python -I -m prscope analyze` from the checkout gives the same result.
3. **The static-only scan is the authority.**
   - `python tools/dev.py static-only`: `static-only OK: 30 files, 0 offenders`.
   - Its tests show every `FORBIDDEN` name and every prefix (`os.exec`, `os.spawn`, `os.posix_spawn`) reported, generated from the scanner's own sets.
   - `re.compile`, `ast.parse` and `x.compile()` are not reported.
   - Since ADR-0022, recursive AST helpers and self-recursive functions are banned in `analysis/` and `model/`.
4. **No analysed content in any output.** `test_no_analysed_content_reaches_any_output`, for `hostile-content`, `syntax-error` and `tripwire`:
   - It covers `report.json`, `comment.md`, the stdout of `analyze`, `changes` and `changes --json`, and `imports` in text and JSON for every Python file of the fixture.
   - None contains a canary from the files' text: nested parentheses, `#` runs, latin-1 and UTF-8 `été`, `def broken(`, the docstring, `ValueError, TypeError`, `write_text`, `TRIPWIRE_FIRED`.
   - Every stderr is empty, and every exit code is 0.
5. **5,000 modules, and no reparse.** docs/BENCHMARKS.md, "Parse stage": 5,250 files and 4,629 distinct blobs.
   - Head parse: 2.615 s, best of 3.
   - Heap peak: 5.6 MiB (tracemalloc).
   - A second snapshot of the same commit with the same cache parsed **0** files.
   - `test_a_second_snapshot_of_the_same_commit_parses_nothing` repeats the check at 300 modules.
6. **Other TEST_STRATEGY G2 conditions.**
   - `hostile-content` and `syntax-error` give exactly their expected results per file. These are read from git in `tests/unit/analysis/test_parser.py` and `tests/integration/test_parse_stage.py`.
   - The records for every IMPORT_RESOLUTION E1–E22 statement equal the expected table (`test_records_for_every_worked_example`, 28 cases).
   - Outcomes are reused by blob id: a counter shows 6 parses and 2 hits for multi-change base then head.
   - The `deep-limit` fixture runs through `analyze`. The deepest node at 1,000 is analysed, and at 1,001 it is `too-deep` with detail `max_ast_depth`.
7. **A failure on the way, fixed.** The first CI run, 47157835062 at 5225034, failed on ubuntu-latest with Python 3.15 only: 2 failed, 635 passed.
   - Linux CPython 3.15.2 parses 100,000-level `+` and attribute chains, which the C4.2 test assumed the parser would refuse.
   - The verdict there was still `too-deep`, through `max_ast_depth`.
   - The test now asserts the verdict, not the layer (1939404, DEBUG_LOG). Nothing crashed on any leg.
8. **Checks.**
   - Local `python tools/dev.py verify`: OK, 637 passed.
   - `graph-check OK: 661 files, 338 edges, 0 without purpose, 0 stale outputs, 0 forbidden edges (8 rules)`.
   - CI run 47159142841 on PR 4 at 1939404 (git 2.56.1 on Linux, 2.56.1.windows.1 on Windows):

| CI leg | Result |
|---|---|
| ubuntu-latest, Python 3.11 | `637 passed in 26.34s`, `verify OK: 6 steps` |
| ubuntu-latest, Python 3.15 | `637 passed in 29.27s`, `verify OK: 6 steps` |
| windows-latest, Python 3.11 | `637 passed in 120.14s`, `verify OK: 6 steps` |
| windows-latest, Python 3.15 | `637 passed in 122.99s`, `verify OK: 6 steps` |

Scope notes:
- The benchmark's memory figure is the Python heap (tracemalloc), not process RSS.
- Not verified: why Linux parses deeper than Windows; a larger C stack is likely (ADR-0022).
- The tripwire covers import and execution by PRScope's own process. The sandbox run in C8.6 (G6) repeats T2 inside a real workflow.

Verdict: **G2: PASS.**

## G3 evidence (2026-12-04)

The gate checks are in `tests/integration/test_gate_g3.py` and `tests/integration/test_self_graph.py`, plus `tools/bench_graph.py` (commit ac37017). Each item names its proof.

1. **Every worked example is a passing test named after its row.** `test_ir12_worked_example`: 30 cases covering E1–E23. The variants are E8 a, b and c; E14 with and without projects; E20 rename and deletion; and E23 a, b and c (including the PR deleting `backend/core/__init__.py` and a `myapp/logging.py` stem).
   - Each case is built as a git repository, and its **whole** edge set equals IMPORT_RESOLUTION §12: kind, basis, reasons and lines. Edges not listed do not exist.
   - Each case also checks the diagnostics its row names, E20's ghost node, E19's `shadowed-module`, E23's strong candidate `backend/core`, and E17's dynamic-import sites 6 and 7.
   - `test_every_worked_example_has_a_case` asserts that the numbers 1–23 are all present. **No row lacks a test.**
   - The first mapping found E20 (ghosts) and E23 (`possibly-internal`) unimplemented, a gate failure (DEBUG_LOG). It was fixed in 0da7507 and 8484887 and re-run. E23's text now lists the package-init edge that §6 step 4 always gave.
2. **No look-alike gets an edge.** `test_no_import_reaches_a_file_by_any_other_name`, over every catalogue fixture: `253 targets checked, 4 look-alike stdlib or external imports, 0 edges from them`. Every target's dotted names include the import's name, a parent or a named submodule, and no stdlib or external resolution has a target. E11 (`import requests` beside `utils/requests.py`) and E12 (`logging.py`, internal by design with `shadows-stdlib`) are in the worked examples too.
3. **The unsupported list gives a diagnostic or nothing, never an edge.** `test_ir10_unsupported_imports_give_a_diagnostic_or_nothing_never_an_edge`, one git repository holding every item of IMPORT_RESOLUTION §10:

| Item | Result |
|---|---|
| `sys.path` edit, `.pth` file (editable installs and `PYTHONPATH` alike) | external, nothing |
| `sys.modules` edit | external, nothing |
| import hook (`sys.meta_path`) | `unresolved-internal`, no edge |
| `pkgutil.extend_path` package | treated as a regular package: `unresolved-internal`, no edge |
| computed `importlib.import_module(name)` | `dynamic-import`, no edge |
| `getattr(importlib, "import_module")(...)` | nothing |
| `exec` and `eval` of import strings | nothing |
| entry points (code and `pyproject.toml`) | nothing |
| framework string references (`INSTALLED_APPS`, task names) | nothing |
| `.pyi` stub and compiled `.so` | `unresolved-internal`, no edge |
| an import the PR dropped | no edge at head |

   The would-be target `src/app/target.py` has no importer at all.
4. **Shuffles are byte-identical.** `test_200_shuffles_give_byte_identical_graph_json`: `200 passing, 0 failing, and 0 invalid test cases`. The tree has both bases, both kinds, cycles, unresolved imports, ambiguity, shadowing, open namespaces and look-alikes (`test_the_shuffled_tree_exercises_every_kind_of_result`). The Hypothesis permutation property of C5.1 (`Layout`) and C5.4 (`GraphResult`) also pass.
5. **Monorepo.** `test_no_edge_crosses_projects_except_into_shared_roots`: with projects `api` and `worker` and the shared root `libs/common/src`, the edges are exactly each project's own `utils` and the shared module. Each import of the other project's name gives `other-project` and no edge. E14 with projects gives the worker's own `utils`, confirmed.
6. **The differential self-check passes.** `test_prscope_agrees_with_the_repo_graph_on_this_repository` compares the working tree, committed into a temporary repository with alternates, against `docs/repo-graph/graph.json`. The only difference is repo_graph's documented `python-sibling` edges. One repo_graph error was found and fixed in 6a94ee7. With that fix reverted, the test fails on exactly that edge.
7. **5,000 modules** (docs/BENCHMARKS.md, "Graph stage"): 5,250 files, 20,645 edges, 216 cycles.
   - Index: 0.064 s.
   - Resolve and build: 0.407 s.
   - Heap peak: 13.7 MiB (tracemalloc).
   - The whole analysis so far (`pipeline.analyze`) takes **3.767 s**, under the 10 s budget of ARCHITECTURE §9. This was measured on Windows (Ryzen 5 5600X), not `ubuntu-latest`; C13.2 measures there.
8. **Other TEST_STRATEGY G3 conditions.** SPEC §11 cases 1, 5–8, 13 and 14 pass at graph level (table below). The order-independence property passes (item 4).
9. **Checks.**
   - Local `python tools/dev.py verify`: OK, 840 passed.
   - `graph-check OK: 681 files, 508 edges, 0 without purpose, 0 stale outputs, 0 forbidden edges (9 rules)`.
   - CI run 47179820062 on PR 5 at ac37017 (git 2.56.1 on Linux, 2.56.1.windows.1 on Windows):

| CI leg | Result |
|---|---|
| ubuntu-latest, Python 3.11 | `840 passed in 33.10s`, `verify OK: 6 steps` |
| ubuntu-latest, Python 3.15 | `840 passed in 34.57s`, `verify OK: 6 steps` |
| windows-latest, Python 3.11 | `840 passed in 113.80s (0:01:53)`, `verify OK: 6 steps` |
| windows-latest, Python 3.15 | `840 passed in 117.94s (0:01:57)`, `verify OK: 6 steps` |

Scope notes:
- Roots come from the head tree until C7.5 reads `[tool.prscope]`. Configured roots and projects are tested by passing the configuration as a value.
- Not built yet, and recorded in PROGRESS follow-ups: `roots-suspect`; `bad-root` for a root missing from both snapshots; `excluded-target`; the symlink and submodule note. None is a worked example.
- The "no longer resolves" finding for ghosts is C6.3; G3 checks the ghost edges.

Verdict: **G3: PASS.**

## G4 evidence (2026-12-04)

The gate checks are in `tests/integration/test_gate_g4.py` and `tools/bench_blast.py` (commit e532bb9). Each item names its proof.

1. **The traversal equals a separately written oracle.** `test_traversal_equals_the_relaxation_oracle` generates directed graphs of 2–60 nodes: random edges of both kinds and both bases, reasons including type-checking, a long cycle half of the time, 1–5 origins, and both followed sets. The oracle shares no code or method with the breadth-first walk. It runs repeated relaxation over every edge until nothing changes, for distance, the best weakest edge among shortest paths, the best weakest edge over any path, reachability per origin, and reachability without package-init or type-checking-only edges. Checked for every dependent: the affected set, hops, the why-path's basis, the best basis, origins and both only-flags. Each why-path is a real, simple path of exactly `hops` followed edges ending at an origin, and its weakest edge is `why_basis`.
   - Under `CI=1` (`prscope-ci`): `500 passing, 0 failing, and 88 invalid test cases`.
   - The C6.2 simple-path oracle (`tests/property/test_traversal.py`, up to 8 nodes, also checks the lexicographic tie-break and `strongest_why`): `500 passing, 0 failing`.
   - Mutation check: following every edge basis, or dropping the best-path basis, each made the relaxation oracle fail. Both were reverted.
2. **SPEC §5 F3 and DATA_MODEL §11 are reproduced exactly.** `test_spec_f3_example`: direct `admin, payments, users`, transitive `main`, `auth` in neither. `test_data_model_worked_example` and `tests/integration/test_worked_example.py`: every affected record, the finding, the stats, the eight head edges with the ghost, the test dependents and the two merge-base parses. Two statements in DATA_MODEL §11 were wrong and were fixed in C6.5; the code was right.
3. **Cycles terminate.** `test_the_cycle_fixture_terminates` (`b` and `c`, the five-cycle untouched) and `test_a_5000_node_single_cycle_terminates` (4,999 dependents, hops 1 to 4,999). Times are in docs/BENCHMARKS.md, "Blast radius". The first measurement, 8.023 s for the 5,000-node cycle, was quadratic path rebuilding. DEBUG_LOG has the entry; 812718d fixed it, and the time is now 0.420 s.
4. **Findings are exactly the catalogue's.** `test_findings_are_exactly_the_catalogue_prediction`, over the 8 fixtures whose entries predict findings. These include deleted, deleted-to-symlink, deleted-unused, renamed with a stale importer, renamed with every reference updated (no finding), a same-name move (no finding), roots moved (`roots_changed`) and dropped-import. Both `import-no-longer-resolves` and `import-dropped-in-change` are compared.
5. **No changed file is listed.** `test_no_changed_file_is_ever_listed_as_affected`, over all 33 catalogue fixtures: no head or old path of a changed file is in `affected` or `test_dependents`.
6. **5,000 modules with a hub changed.** `pipeline.analyze` takes **4.100 s**, under the 10 s budget of ARCHITECTURE §9, with stage times in docs/BENCHMARKS.md. This was measured on Windows (Ryzen 5 5600X), not `ubuntu-latest`; C13.2 measures there.
7. **Other TEST_STRATEGY G4 conditions.**
   - SPEC §11 cases 2–4 and 9–11 pass (table below).
   - Case 16: two runs of `large_synthetic(2000, 1)`, 1.905 s and 1.874 s, byte-identical. This was a scratch measurement; `test_large.py` is a follow-up.
   - The ghost, type-change and roots-caveat fixtures give their findings (item 4).
   - Two runs give byte-identical `report.json`: `test_analyze_writes_a_deterministic_report`, the goldens, and case 16.
8. **Checks.**
   - Local `python tools/dev.py verify`: OK, 999 passed.
   - `graph-check OK: 710 files, 682 edges, 0 without purpose, 0 stale outputs, 0 forbidden edges (9 rules)`.
   - CI run 47199073546 on PR 6 at e532bb9:

| CI leg | Result |
|---|---|
| ubuntu-latest, Python 3.11 | `999 passed, 1 skipped in 58.36s`, `verify OK: 6 steps` |
| ubuntu-latest, Python 3.15 | `1000 passed in 65.05s (0:01:05)`, `verify OK: 6 steps` |
| windows-latest, Python 3.11 | `999 passed, 1 skipped in 180.79s (0:03:00)`, `verify OK: 6 steps` |
| windows-latest, Python 3.15 | `1000 passed in 174.72s (0:02:54)`, `verify OK: 6 steps` |

Scope notes:
- report.json carries each why-path in full, so its size grows with the square of a chain's depth. A 5,000-module chain would make a very large report. The cap on affected records bounds the count, not the length (PROGRESS follow-up, before C8.1).
- Not built yet, and recorded in PROGRESS follow-ups: the bulk-added-files fixture (ADR-0007), the PEP 810 lazy-import ADR, and `tests/integration/test_large.py`.

Verdict: **G4: PASS.**

## G5 evidence (2026-12-04)

The gate checks are in `tests/property/test_score.py` (4d1aa12) and `tests/integration/test_gate_g5.py` (5c87436); the fix the gate needed is ee55b83 (ADR-0027). Local runs on Windows, Python 3.11.9, git 2.54.0.

1. **Bounded, attributable, monotone (P1, P3–P7) over random raw factors and random valid policies.** Six weights summing to 100, every saturation and flag point varied; population up to 5,000, up to 40 changed modules, any flags and floor conditions. Under `CI=1` (`prscope-ci`) each property reports `500 passing, 0 failing` (14–22 invalid):
   - `0 ≤ points ≤ weight`, `pre_floor = Σ points`, `score = clamp(max(pre_floor, applied floors))`, `0 ≤ score ≤ 100`;
   - more direct dependents, affected modules, hub rank, changed modules or untested modules, or one more flag, never lowers the score;
   - one more tested module never raises it; beyond saturation a factor stays at its weight; no source change gives 0 with no floor applied.
   - Mutations, each reverted: inverting the test-gap fraction failed P3, P4 and P6; inverting the hub fraction failed P3.
2. **End-to-end monotonicity.** `test_adding_an_importer_of_a_changed_module_never_lowers_the_score`: generated repositories of 3–9 modules with random imports, 1–3 changed modules and optional tests, analysed through git and `pipeline.analyze`; `40 passing, 0 failing, and 2 invalid`.
   - **First run: FAIL.** `app/m0`, `m1`, `m2` (m2 imports m0), the PR changing m0 and m1, scored 35; adding `m2 → m1` gave 30. Hub position counted a tie with another changed module as "not below" (DEBUG_LOG 2026-12-04). Fixed by ADR-0027 in ee55b83 (other changed modules count below a hub with fan-in above 0, disclosed as `also_changed`), with a second opinion; no RISK_MODEL §9 or golden score moved. Re-run: pass.
3. **Determinism.** `test_every_fixture_gives_byte_identical_reports_across_runs_and_hash_seeds`: all 37 catalogue fixtures analysed in a subprocess with `PYTHONHASHSEED=0` twice and `PYTHONHASHSEED=2718281828` once (run with `-P`, since `-I` ignores the variable): 37 byte-identical `report.json` files each time. The goldens and `test_analyze_writes_a_deterministic_report` also hold.
4. **RISK_MODEL §9 examples to the point.** `test_worked_examples_to_the_point` (score from raw values: R0, R1, R2, R4, R5, R7, R8, R8b and DATA_MODEL §11's 43), the nine `measure` tests in `tests/unit/analysis/test_risk.py` (R0–R8b from hand-built graphs, R3/R6 at 0) and the `explain-risk` goldens (fan-in R0 33, worked-example 43): every factor's points, the pre-floor sum, floors and level match.
5. **Wording.** `test_no_string_in_src_uses_forbidden_wording` scans every non-docstring string constant in `src/prscope` for "will break", "broken by", "bug(s)", "probab", "safe to merge", "covered by": none. The same scan over each fixture's `report.json`, Markdown comment and `explain-risk` ladder (37 fixtures): none. Every line showing a score `(n/100)` says "Potential change impact". A planted "looks safe to merge" constant made the scan fail (reverted).
6. **A pull request cannot change its own analysis.** `tests/integration/test_config_fixtures.py` on `config-changed`: the PR sets `direct_reach` to 0 and excludes a file, yet the merge-base weights (direct 40) and roots apply, the score matches the catalogue, and the report records `config-changed-in-pr` with keys `exclude`, `risk.weights`.
7. **SPEC F4.** `test_every_test_entry_shows_its_relation_and_basis` (37 fixtures): every `report.json` test entry has a relation and a basis; every Markdown test line ends with its basis (`confirmed`, `conditional`, or `(heuristic)` for name matches and conftest scope); the section carries "Related means connected by imports or naming. It does not mean these tests exercise the changed code." No output says a test covers behaviour (item 5).
8. **Checks.** `CI=1 python tools/dev.py verify` at 5c87436: `1313 passed, 2 skipped in 226.21s`, `verify OK: 6 steps`. The first run had `1 failed, 1312 passed`: another application's file in the system temp directory tripped the builder's hermeticity test (DEBUG_LOG; it passed 3 of 3 reruns). `graph-check OK: 742 files, 839 edges, 0 without purpose, 0 stale outputs, 0 forbidden edges (9 rules)`.

Scope notes:
- CI runs on pull requests and `main` only; this branch has no pull request yet, so the CI matrix (ubuntu and windows × Python 3.11 and 3.15) runs at the C7 close and its run id is added then.
- No catalogue fixture has an ambiguous name match, so its Markdown line ("cannot be told apart, so none is counted") is checked by unit tests only, not by item 7.
- The end-to-end property runs 40 examples in every profile (each builds two repositories); the score properties run 500.
- Still open from G4 and recorded in PROGRESS follow-ups: ADR-0007's bulk-added-files fixture and `tests/integration/test_large.py`.

Verdict: **G5: PASS.**

## C8.6 sandbox evidence (2026-12-04)

`python tools/sandbox.py --sha c6f19ebaaf933e05f69299f73ce938b56e4937eb` created the private repository `asparagusD/prscope-sandbox` (SPEC §2 layout, `main.py`, a `billing` package whose `__init__` re-exports, four test files), committed `examples/fork-safe/` to its `main` with both actions pinned to c6f19eb, set its default workflow token to read-only, opened one pull request per case and waited for both workflows. Evidence: `build/sandbox/evidence.json` (not committed: the sandbox is private), cross-checked through the github MCP server (PR 1: one PRScope comment, id 7399064412, created 02:33:00Z, edited 02:35:44Z, head 29974f0). The pull requests are closed; the repository is kept. The sandbox is private, as the C8.6 brief asks; ADR-0012 and TEST_STRATEGY call for a public one because private-repository fork settings differ, which matters only once a fork run happens (see the fork paragraph).

In every case: the analyze run concluded `success` with the token permissions `Contents: read, Metadata: read` (from the "Set up job" log); the publish run concluded `success` with `Actions: read, Metadata: read, PullRequests: write`, its log shows no checkout (no `actions/checkout`, no fetch) and the decision `report: every check holds`; the pull request has exactly one comment starting with the marker, by `github-actions[bot]` with `type == "Bot"`.

| Case | PR | Expected | Seen | Status |
|---|---|---|---|---|
| a modify the hub `src/auth.py` | 1 | one comment; direct and transitive dependents | 37/100 MEDIUM; direct admin, payments, users; transitive invoice, main, `billing/__init__` (3 hops); 4 tests by import | pass |
| b delete `src/notifications.py`, still imported by `admin.py` | 2 | the finding | finding: `src/admin.py` imports `notifications` (line 2), which reached `src/notifications.py` at the merge-base and no longer resolves; flag `import-no-longer-resolves`; factor total 20, floor note, headline 30/100 MEDIUM | pass |
| c rename `users.py` to `accounts.py`, references updated | 3 | the rename, no false finding | changed: `src/users.py → src/accounts.py · renamed`, `main.py`, `tests/test_users.py`; 0 findings; 15/100 LOW | pass |
| d README only | 4 | no Python source changes | "0/100 · LOW · no Python source module changed"; "No Python source module changed; no impact was scored." | pass |
| e syntax error in `src/auth.py` | 5 | parse failure reported, dependents still listed | finding: `src/auth.py` changed and could not be parsed (`syntax-error`); direct 3 and transitive 3 still listed; flag `parse-failed-in-change`; 42/100 MEDIUM | pass |
| f add ``src/odd name `tick` @asparagusD.py`` | 6 | inert rendering, no mention | GitHub's `body_html`: 0 `user-mention` elements; playwright on that HTML (served from 127.0.0.1): 0 links, the path shown literally in `<code>` 3 times | pass |
| g add `[tool.prscope.risk] weights` (all 0 but structural flags 100) and change `auth.py` | 7 | base weights used, change flagged | weights 25/20/15/10/15/15 (the defaults); finding: "This pull request changes 1 key of `[tool.prscope]`; the merge-base's configuration applies until it is merged."; 41/100 = case a's 37 + 4 for `packaging-changed` | pass |
| h second commit on PR 1 | 1 | the same comment edited, no new one | comment 7399064412 edited (updated 02:35:44Z, head 29974f0, +8 −0); still one PRScope comment | pass |
| i re-run PR 4's analyze run (attempt 2) | 4 | publish uses attempt 2, the same comment edited | analyze run 47252429179 attempt 2 `success`; publish run 47252874947 edited comment 7399071238; still one comment | pass |
| fork pull request | — | the same checks from a fork | **not verified with a real fork** (below) | not verified |

**Fork path not verified with a real fork.** A fork needs a second GitHub owner, which is outside what CLAUDE.md lets this work change; the user decided on 2026-12-04 not to create one. Simulated instead: every analyze run above ran with a token that cannot write (`Contents: read, Metadata: read`, and the repository's default workflow permission set to read), and every comment still arrived through the separate `workflow_run` publish job, which checked out nothing. Not covered: GitHub's own fork handling (no secrets, the approval gate for first-time contributors, `head_repository` being another repository). Those remain covered only by the publisher's fake-API tests.

Facts recorded from the runs: the analyze run's `path` is `.github/workflows/prscope-analyze.yml` (what `analyze-workflow-path` expects); the publish job reads `/pulls` without `contents: read` in a private repository; the comment identity is `github-actions[bot]` (id 41898282, `type` Bot). The brief's `.prscope.toml` is `[tool.prscope]` in pyproject.toml (SPEC §6).

## G6 evidence (2026-12-04)

Read from the real state with `gh api`, `gh run view --log` and the github MCP server, at efaf5ae (the commit the sandbox workflows pin) plus 5377927 and fd2c2fa. Sandbox: private `asparagusD/prscope-sandbox`, PRs 1–12, 31 workflow runs.

1. **The C8.6 pull requests.** `gh api issues/{n}/comments` for PRs 1–7 now: exactly one comment starting with the marker on each, by `github-actions[bot]` (`type` Bot). PR 1 (cases a and h): comment 7399064412, created 02:33:00Z, edited 02:35:44Z, its first line names head 29974f0, the second push. PR 4 (case i, re-run): 7399071238, edited 02:36:32Z. PR 2 reopened in C8.G: the `reopened` run 47258491327 edited 7399067315 (02:33:09Z → 03:21:29Z). The per-case table is in "C8.6 sandbox evidence".
2. **Least privilege.** The analyze run's log (run 47252389097, "Set up job"):
   ```
   ##[group]GITHUB_TOKEN Permissions
   Contents: read
   Metadata: read
   ##[endgroup]
   ```
   All 14 analyze runs show exactly this set, including the three forged workflows. All 16 publish runs show `Actions: read, PullRequests: write` (and Metadata read). None shows `actions/checkout`, "Syncing repository" or a fetch. Their only steps are setup-python and PRScope from the action's own directory (`prscope 0.1.0.dev0`, then `publish-run`). `python tools/dev.py workflows`: "workflow rules OK: 9 files, 0 findings", zizmor "No findings to report" (1 ignored: ADR-0032's), actionlint clean, "workflows OK: zizmor audited 9 files".
3. **Forged artifacts.** Each PR replaced `.github/workflows/prscope-analyze.yml` (same `name:` and path) with a job that uploads its own `prscope-report-1`. Publish verified each one through the API and rendered nothing from it:

   | Case | PR | Artifact | Publish log | Comment |
   |---|---|---|---|---|
   | (i) Markdown in place of the report | 9 | 213 bytes of Markdown with an @mention and a link | `no-analysis-notice: no valid artifact` | ADR-0017's trusted notice "No analysis is available for head `e0d8d2e` (run 47258013229, conclusion `success`)"; nothing from the artifact |
   | (ii) a valid report naming PR 8, with this run's head | 10 | 3,465 bytes | `nothing: the pull request's head is not the run's head (a newer push exists)` | none |
   | (iii) oversized | 11 | 30,000,136 bytes (cap 25,000,000) | `no-analysis-notice: no valid artifact` | the trusted notice, as in (i) |

   For (i) and (iii) the brief expected no comment. ADR-0017 decision 4 (accepted at G0) deliberately posts the trusted "no analysis" notice when an open PR matches the run's head but no artifact is valid, so a stale comment cannot outlive its head. It is built only from validated fields: hex SHA, integer run id, enum conclusion. The security property holds in all three cases: nothing from a forged artifact reached the pull request, and each publish log names its decision. The log does not say which check refused the artifact (invalid or oversized); follow-up.
4. **Marker hijack.** On PR 8, the owner (`type` User) posted a comment that starts with `<!-- PRSCOPE_REPORT -->` before analyze finished. The bot created its own comment, 7399845097, and edited that same comment after the second push (03:14:30Z → 03:15:20Z). The user's comment, 7399835257, is unchanged (updated_at equals created_at, same body). PR 8 also changed `.github/` through a script fault (DEBUG_LOG, fd2c2fa), so its comment is the protected-paths notice; the identity check is the same for both kinds. Fake-API tests: `test_a_comment_that_only_contains_the_marker_is_not_ours`, `test_two_of_ours_edit_the_oldest_and_leave_the_other`.
5. **Injection.** PR 6's comment (path ``src/odd name `tick` @asparagusD.py``), re-read through the API as `body_html`: 0 `<a` elements and 0 user-mention or hovercard attributes. The only tags present are blockquote, code, h3, h4, li, p, strong, sub, table, tbody, td, th, thead, tr, ul and GitHub's table wrapper, all from the renderer's own structure. The path appears literally inside `<code>`. Playwright on the same HTML (C8.6): 0 links.
6. **Token hygiene.** All 31 sandbox run logs (6,032 lines) were searched for `gh[pousr]_[A-Za-z0-9]{20,}` and `github_pat_[A-Za-z0-9_]{20,}`: 0 matches. The token appears only as GitHub's mask (`GITHUB_TOKEN: ***`, 75 masked values). This repository has no workflow runs on `chunk/C8-report-action` (`gh run list --branch`: none). Fake-API tests: `test_the_token_is_only_in_the_authorization_header`, `test_a_redirect_is_refused_and_the_other_host_sees_nothing`, `test_the_token_never_appears_in_logs_errors_or_reprs`.
7. **Determinism.** PR 8's analyze run 47257718804 (head a11e644) was re-run with no change. The artifacts `prscope-report-1` and `prscope-report-2` each hold a report.json with SHA-256 `9889c608d442c5c3dc38cb864e37ebd12140382766757a24f52c544e968316f4`. They are byte-identical. A re-run replaces the run's artifacts: after PR 4's re-run, only `prscope-report-2` was listed, for the run and for the repository, so attempt 1's had to be downloaded before re-running.
8. **One workflow file** (SPEC §14 item 1). PR 12's head held only `examples/simple/prscope.yml` (pinned to efaf5ae). The fork-safe pair was deleted in that head, so it was the only workflow that ran (run 47258424934, `Contents: read, Metadata: read, PullRequests: write`). Its log shows "comment created (id 7399968102)": 37/100 MEDIUM by `github-actions[bot]`.
9. **Level distribution and comment size** (pre-mortem 5) over the 8 report PRs (1–7, 12): LOW 3, MEDIUM 5, HIGH 0, so ADR-0009's revisit trigger does not fire. Comment sizes: 1,623 to 4,440 bytes.
10. **Checks.** `python tools/dev.py verify` at fd2c2fa: 1922 passed, 2 skipped; "verify OK: 7 steps"; graph-check OK, 801 files, 1040 edges.

Added at the C8 close (THREAT_MODEL T2 and actions-security 10):
- **T2, PR files on the import path.** Sandbox PR 13 added `prscope/__init__.py` and `sitecustomize.py` at the root, both `raise SystemExit("T2: PR code was imported")`, plus a change to `src/auth.py`. Analyze run 47260813374 concluded `success` (`Contents: read, Metadata: read`), the planted message is not in its log, and publish posted a report (49/100 MEDIUM, `report: every check holds`).
- **docs.github.com, read verbatim** (events-that-trigger-workflows, via the article-body endpoint): under `workflow_run`, "This event will only trigger a workflow run if the workflow file exists on the default branch." Under `pull_request`, "Workflows in forked repositories": "The `GITHUB_TOKEN` has read-only permissions in pull requests from forked repositories." and "With the exception of `GITHUB_TOKEN`, secrets are not passed to the runner when a workflow is triggered from a forked repository."

Not verified at G6, from TEST_STRATEGY's G6 list (no fork; see "C8.6 sandbox evidence"):
- fork PRs end to end, a fork editing the analyze workflow or a protected local action, and a second fork sharing a victim's head SHA;
- a stale publish refused on GitHub (fake-API tested only);
- a timed-out or cancelled run getting the notice;
- a PR against an unlisted base branch;
- the dogfood: it runs first on the C8 pull request.

The same-repository forged workflows above exercised the protected-path and invalid-artifact paths that the fork cases rely on.

Verdict: **G6: PASS.** Spec MVP complete: all fourteen SPEC §14 criteria are met (table below).

## G7 evidence (2026-12-06, first run)

Brief: C12.G. Branch `chunk/C12-motion-craft`. Fix commits from this run: 28a5009 (size scan), 43ad45a (mark-grammar check), 4fe544b (explorer loading state).

| Check | Result | Evidence |
|---|---|---|
| Fidelity: every screen beside its artboard, both themes, 1440 and 390 | **fail** | `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages. A fresh-context sub-agent then compared every explorer and site artboard in `design/screens/` with its closest shot, and I checked its main finding against the shots myself. It found 17 differences that no document records, and several artboards that no shot shows (both lists below). |
| Tokens only | pass, after the fix | `web/tests/hardcoded-values.test.ts` had no size rule. It now refuses px, rem and em, except in tokens, media and container queries, and the 1px clip. The review film's stage keeps its design pixels (ADR-0050). It found three sizes on the demo page, which are now site tokens (28a5009). Result: 160 passed. |
| States | pass, after the fix | `lab/StateSheet.svelte` shows all six states (default, hover, active, focus-visible, disabled, loading) for every interactive primitive in `src/ui`: Button ×4, SegmentedControl, SearchField, Checkbox, Switch, FilterChip, Tabs, TreeRow and TableRow. Rows mark disabled and loading n/a, as C03 says. The explorer has empty forms (no Python change, nothing affected, tests only) and error forms (missing, damaged, newer). It had no loading form: E10g was drawn but never built. It now paints as static markup while the page and its report are parsed (4fe544b, `web/tests/loading-state.test.ts` 3 passed, Playwright with JS off at 1440 Day and Night and at 390). |
| Mark grammar | pass, after the fix | New `web/tests/mark-grammar.test.ts` (43ad45a), 157 passed. Patterns may appear only in `src/ui/marks/`, `Plot.svelte` and `review.css`. Magenta may appear only in the marks and seven named places, each a changed file's mark, name, wash or count, plus the lab's token sheet. The Key matches the marks exactly: "the Key" in `src/ui/marks/marks.test.ts`. |
| Motion | pass | review-animations: **Approve** (C12.7). MOTION_PLAN gives every one of the 14 rows an interruption path and a reduced-motion path. The shots motion contract passes in both modes (`{"reduce":"pass","no-preference":"pass"}`); its longest frame after the start is 0 ms (sounding at 2,000 modules, course lines, score). Playwright interruption runs: PROGRESS C12.7. Frame budget, from BENCHMARKS "Animation frame times": median frame 13.3 ms and p95 13.5 ms in every scenario. After C12.7c no frame over 50 ms is caused by animation, and forced layout inside long frames is 0 ms. |
| Honesty | pass | `web/tests/honest-words.test.ts` passes over `web/src` and `web/site/src`. The site's docs are `web/site/src/pages/docs/`; there is no `docs/site/`. `check-site` (site-facts.mjs) traces every number in the home page's prose, the captions, the counts by hop and the legs to `web/samples/prscope-3541022.json`, and each demo page to its sample and golden comment: OK, 18 pages. |
| Offline | pass | chrome-devtools, built site under `astro preview`, home page scrolled end to end: 19 requests, all to its own origin, none outside (`performance` resource entries: 18, none off origin). Shots watch all 114 pages for requests outside the harness: 0. chrome-devtools, built explorer (`prscope render` of `large-synthetic-2000.json`, opened as a file): the file and four `data:` fonts, no other request, no `securitypolicyviolation` event, after a selection. Its one console issue is the search field's missing id (C13 a11y follow-up). `python tools/dev.py explorer-browser`: OK. |
| Budgets | pass | check-explorer: file 375,116 B; shell 375,055 of 400,000 B; JS 211,105 of 222,000 B; CSS 69,515 of 72,500 B; fonts 91,484 of 100,000 B (ADR-0045). check-site: home JavaScript 59,332 of 60,000 B gzip; demo pages 78,105 of 80,000 B; other pages up to 1,573 of 20,000 B. The home first screen was last measured in C11.4 (BENCHMARKS: LCP 1,359 ms, slow 4G at 4x). |
| CRITIQUE-2 | pass | All 11 high findings are fixed. Of the 23 medium, 16 are fixed and 7 stand with a reason (#27–#33). None is open. |

Unrecorded differences from the handoff, in order of importance (all from the comparison against `design/shots/`; I confirmed the first one myself):
1. On the home page, the 12 changed files draw as one magenta dot with "12 changed", on the same 3541022 data where S01 draws twelve marks around the numeral. Step 1's text speaks of files at the centre.
2. Rings 2–4 show aggregate bars on the 150-module plot and the 390 plot, where E11 draws every node. They read as the sweep arms that CRITIQUE-2 #8 removed.
3. At 390 (`lab-plot-night-390`) the changed dot has no caption, which #7 had fixed.
4. On the 150-module course line, the label "mod1.py:1" lies on the change caption and its own leg crosses it.
5. The Key block is missing from the explorer's right column at 1440 and from the demo page.
6. The review film's frame is blank in every home shot.
7. The phone layout has no header menu, no hop badges or chevrons on rows, and paths heavily truncated.
8. Ring focus has no ring panel, and its label is underlined instead of boxed.
9. With tests shown, there is no side panel, and the tests are one sector instead of one per subpackage.
10. The caption has no "n not reached" count.
11. The score is a centred dialog, not E06's sheet, and no document records the change.
12. `frames/explorer-chain-selected` shows no selection.
13. Polish: the Key and Filters buttons have no icons; the Key popover is one column, not two; the hero buttons read "Open the demo / Read the docs"; the loading block sits higher and narrower than E10g; the score table has new "Inputs:" rows.

Coverage gaps (no shot to compare): the List view (`lab-list-*` is byte-identical to `lab-explorer-*`); the score dialog; the Key page; an opened sector; E10a–d as explorer pages; E10g in `design/shots/`; E11 at 1024 and in Night; full-explorer selection and ring focus at 1440 and 1024; the 1024 drawer. The system, craft and motion boards are covered by the C9.2 parity test only.

Verdict: **G7: FAIL.** Every automated check passes; fidelity fails on the differences and coverage gaps above.

### Differences from the handoff that stand (recorded at G7, 2026-12-06)

Each is a deliberate change, with its reason. Every other difference from the first run was fixed (commits in "G7 re-run" below).

| Artboard | Difference | Why it stands |
|---|---|---|
| E10g loading | The title bar sits inside the page padding, and a noscript line says the explorer needs JavaScript | The loading markup is static, in the page's padding (base.css `.boot`); without JavaScript the page would otherwise say "Reading the report" forever (4fe544b). Corrected at round 14: the page states it was "drawn like" (E10d/e) became full-bleed in round 5, so the title bar moves 24 px to the page's edge when the explorer replaces the loading page; aligning them is a C13 follow-up |
| E01 caption | "57 not reached" on 3541022 where E01 prints 111 | `stats.modules` counts test files, and the 54 related tests import the change; 111 would call them unreached (honest-impact; fcbe2b2) |
| E06 score | A centred native modal dialog, 576 px, not a 600 px non-modal sheet docked right | The native modal traps and returns focus, closes on Escape and makes the page behind inert (C10.6). E06's `aria-modal="false"` sheet would let focus wander behind it. Same content and about the same width (CRITIQUE-2 #6) |
| E06 score | Each factor row adds the integer inputs it came from ("Inputs: …") | RISK_MODEL's explainability: every point traces to counts (C7.3 raw values, honest-impact 3) |
| E04 tests shown | No "Tests on the plot" or "Heuristic link" panel in the right column | At 1440 the left column already lists the related tests by relation, with counts and the heuristic link's sentence (E07, findings-tests). Re-checked after ADR-0056: the demo pages have 17 B of their 81,000 B cap left, and ADR-0056's stop rule keeps the cap |
| E04 tests shown | A name-matched test is not drawn as a dotted link on the plot | A file-name match is not an edge; it is listed with its sentence (C10.2b) |
| Phone (E10f) | No header menu: the title, Day and Night, and the toolbar show in two rows | At 390 they fit without one (checked at 390). A menu would put search and filters behind a tap |
| Phone (E10f) | The list is the Module, Hops and Basis table, not two-line rows with chevrons | CRITIQUE-2 #10: below 600 px the table drops Via and Origin and keeps one row per module; a row opens the inspector drawer |
| Phone (E10f) | On a touch screen the plot only shows; "Tap a mark" is not offered | ADR-0053 and the handoff's own Gaps rule: 44 px touch areas would overlap at the plot's pitch, so the list is the control |
| S01 home | The hero's buttons are "Open the demo" and "Read the docs", not "Add it to a repository" | PRScope is not released. The README's pre-release notice stands until v0.1.0 (CLAUDE.md), so the hero does not invite an install that does not work yet |
| E01 (3541022), tests shown | `src/prscope/analysis/test_impact.py` forms a "src/prscope" test sector | The 3541022 report, made before `test_patterns = ["tests/**"]` (25cc3e9), calls it a test by the default `test_*.py`; the explorer never reclassifies a report's role (HC3), and its directory is the sector's true name |
| E05 List | Rows are not grouped under collapsible package headers ("prscope/reporting/ 4") | Every row shows its package path, and sorting by Module orders rows by package. Groups are tree rows inside a grid: their own aria-rowindex, keyboard skips, toggle state and a second order under the user's sort. Re-checked after ADR-0056: the demo pages have 17 B of their 81,000 B cap left, far less than that needs, and ADR-0056's stop rule keeps the cap |
| E11 stress, 1024 | Ring bands follow the √ rule (on the 150 sample at 560: ring 1 is 73 px, rings 2–5 are 30, 28, 20 and 18) where E11 draws five equal 36.8 px bands from a 44 px disc; ring 1 is wider than both E11's and the old code's | Every other artboard (E01–E04 at 720 and 560, E09, E10c, E10f) follows HANDOFF_SUMMARY's √ rule; E09's own disc is 40 px where the rule's r0 is 0.105 of the sheet, so its rings are the rule's from a smaller disc (round 9); E11 alone is linear, and a rule fitted to it breaks E09 (ADR-0055). All 150 modules are still drawn at 560 |
| S01 home | The hero and step 3 select reporting/changes.py where S01 selects reporting/graph.py | home.ts picks by a written rule, the first of the deepest modules by path, so the page follows its sample with nothing typed by hand. The three 3-hop modules share the same chain, one importer each and no test; their course lines differ only in the first leg's line (16 against 21) |
| S02 docs note | The statement's lead-in reads "Not a forecast." where S02 prints "Not a probability." | honest-words.test.ts forbids the word in any site string (honest-impact 6), negated or not; the statement under it, verbatim from RISK_MODEL §1, says what the number is not |
| S03 demo | A Note banner above the samples and a "What to look for" line under them, where S03 has one right-aligned sentence in the sample band; the explorer sits inside the sheet's ruled margins, not flush to the window | The banner says how the samples were made (fixture repositories, tool versions normalised), which S03's sentence does not; the ruled margins are the site's neatline on every page (site.css) |
| E08a Key popover | No notch on the popover's top edge pointing at the Key button | Re-checked after ADR-0056: the popover now shares the Key button's right edge (round 4), so a fixed notch would point at it, but the popover scrolls (overflow: auto) so a short window still reaches "Full key", and a notch outside its box would be clipped |
| E08a Key popover | "Test module, set slanted" wraps to two lines | The slant is Plex Mono italic, as every test path, because the sans has no italic (CRITIQUE-2 #21); the mono label is wider than E08a's sans italic at the 168 px column |
| E10f phone (3541022 at 358) | Ring 1 draws 27 marks and one counted bar ("prscope, 1 hop: 2 modules") where E10f draws 29 marks | The ring label sits at north in the middle of its band (E01-E05's north gutter). At 358 the "1 hop 29" label clears about 32° either side of north on the band's middle and outer rows; the "prscope" sector holds 20.6° beside it, and its inner row (r 65) holds one mark at the 12 px pitch (ADR-0053), so its two modules are one bar, named in its tooltip and listed in the List. E10f sets its ring label elsewhere and its marks 13° from north. Moving ring labels changes every size. Re-checked after ADR-0056: the demo pages have 17 B of their cap left |
| S01 hero (1440) | The title block is taller than the chart, with a workflow excerpt and 44 px buttons | The excerpt shows the two workflow files a reader would add (CRITIQUE-2 (x)); 44 px is the touch target the site keeps for every button (a11y) |
| E08b Key page | Kept inside the explorer (its header and toolbar stay), a compact Back button, "Heuristic (not an import)" | The Key page is a view of the explorer, so Back returns to the same state and the toolbar's filters stay in reach; the row's words are E08a's, so the popover and the page say the same |
| S02 docs (1440) | The text column is 510 px where S02 is 720 px; the factor table wraps names | The docs keep the reading measure for running text (CRITIQUE-2 (j)); the table shares the column so the page reads in one measure |
| E02, E03, E05 details | Inspector and ring panel paths middle-elided, not short names; the List's Changed tab counts files ("Changed files 16") where the caption counts changed Python files ("12 changed"); a selected row is a grey fill with an ink rule; install excerpts keep the real file's line numbers | Full paths keep two same-named modules apart; the two counts count different things, and each says which (critique2 findings 18 and 19); the selected-row language is ADR-0042's; a line number that is not the file's would send a reader to the wrong line |
| S03 demo, S01 home | Five other samples, the comment section under the explorer, stacked sample buttons at 390, the home's "What a reviewer sees" and "What it can touch" | Recorded at C11.3 and CRITIQUE-2: the samples are reports the repository can rebuild; the comment is the product's other output; a stacked list keeps every sample one tap away; the two sections answer what the hero does not |
| S01 "What it cannot see" | The sample report's own limits, where S01 lists product-level ones | A report's limits are printed with it, never a general list in their place (honest-impact 3); the product-level limits are the docs' Limitations page, linked from the section |
| E10f phone (390) | No List/Plot control: the tables come first and the plot after under its own heading; the full score scale and "Explain the score" where E10f has one summary sentence; Findings and Tests tabs after the plot | At 390 the page shows both views in one scroll (CRITIQUE-2 #10), so no control is needed; the score reads the same on every width, with its scale and explanation |
| S01 step 1 | All 12 changed files as paths in two columns | CRITIQUE-2 #18: the step names every changed file, since the plot shows only their count |
| Related tests heading | "54 tests" where the rows add to 55 | The heading counts each test file once; a file related in two ways (`tests/unit/analysis/test_context.py`, by import and by name) is on both rows. E01's numbers agree only because its sample has no such file |
| E04, E10c chips | Conditional 0 and Heuristic 0 with tests shown (E04: 2 and 1); Not analysed 0 beside a plot corner reading 1 (E10c: 1 and 1) | A chip counts dependents by basis, the same unit its filter hides; the changed files' own edges and the unparsed changed file are the change, so a chip counting them would offer to hide something it cannot |
| E10d, E10e page states | E10d's action copies the report format, not "the PRScope version", with no "What the formats mean" link or "by PRScope x"; the body says the comment "shows the latest run that finished"; E10e's banner keeps its "Warning:" lead-in | A report in a newer format is not read past its version check, so the page cannot know which PRScope wrote it; the explorer links nowhere (no network, HC6); the comment is the latest finished run, not "always current"; the banner's lead word carries its tone in words, as every banner's does |
| E04 tests shown | No module or test is named; ring labels count the tests drawn ("1 hop 62"); no lines from the changed test's conditional edges; the caption is the counts line | A calm ring is named whole or not at all (round 3), and with tests on no ring can be; E04 names a partial set, as E01 1024 does. A ring label counts what is drawn on its ring. The calm view draws no edges anywhere: a module's edges are drawn when it is selected |
| E09 large, 1440 | The disc is 75 px at the 716 px sheet (0.105, HANDOFF_SUMMARY line 83) where E09 draws 40 at 720; rings 1-6 end 4-22 px further out than E09's, by the same √ rule | ADR-0058: the written rule, which line 255 sends large reports to. A 40/720 disc, measured on seven reports at 720, 600 and 358, draws the same marks per ring on every one; through ADR-0057's ring-1-first band rule it narrows ring 1 to 20 px on this sample |
| E09 large, ring labels | "1 hop 16", "7 hops 24" and "8 hops 6" whole and rings 2 to 6 as numerals, where E09 prints numerals 1 to 7 and "8 hops" | ADR-0057 F: a ring label says its hop and its count wherever nothing is drawn under it, and shows its numeral where a mark or a bar is; ring 1 is never shortened. Hover, focus and a pin show a numeral whole |
| E09 large, marks and bars | 121 modules drawn as their own marks (62 of them groups of one) and 363 bars, where E09 draws a bar for every group outside the open sector | ADR-0053 and ADR-0055: a module is drawn as its own mark wherever the pitch has room, and a group of one is its node, never a bar (CRITIQUE-2 #8); a bar for one module says less than its mark |
| E09 large, sectors | Sectors run in code-point order (pkg0, pkg1, pkg10 …) and the sampled ones are labelled "name n" (pkg0, 18, 27 … 90), where E09 orders them by number and labels pkg0, pkg10 … pkg90 without counts | One order everywhere: the report, the comment and the List sort paths by code point (HC4), and a second, number-aware order on the plot would disagree with the List beside it. "name n" is HANDOFF_SUMMARY's sector label (line 88) |
| E09 large, centre and pin | "1" over "changed" on two lines where E09 prints "1 changed" on one; a pinned ring or a selection hides the sampled sector labels while its names show | The count over the word is the one caption every counted change gets (E10b's counted dot, CRITIQUE-2 #7), 56 px wide so it fits the disc at 390. Sector labels give way to a focus's names (round 6 item 3); an opened sector keeps its own |
| E09 large, open sector | The panel's table has a header row and "Modules by hop" stays in the left column; the caption at rest keeps its counts by hop; the opened sector sits where its package sorts (south-west) and is labelled "pkg7 20 (open)" | A table's columns are named; the guide and its bars are the left column's on every large report, open or not; the counts are the plot's numbers; the place and "name n" follow the two rows above |
| E07 findings and tests | No single screen with Findings, a "Related tests" table (Test, Imports, Subject, Basis; "Showing 14 of 38") and a "No test imports these changed modules" list. The explorer has List > Tests (Test, Hops, Basis, Related by) and List > Findings as tabs, the Findings and Related tests panels in the left column, and the untested modules as one sentence there | The List is one table per tab with one keyboard grid and one sort (C10.4); a second table beside the findings would be a second grid on one screen. Every E07 fact is shown: findings with their evidence, each test with its relation and basis, the untested changed modules by name. Hops is the tests' sort key; "Related by" joins E07's Imports and Subject ("imports model/policy.py") |
| E05, E07, E10f list paths | A path longer than its column is elided in the middle ("tests/integ…tion/test_bulk_added_files.py"), on the phone most are ("src/p…s/blast_radius.py"); E05, E07 and E10f print short names whole | Full paths keep two same-named modules apart (the row above for the inspector); the file name shows whole unless it alone is longer than its column (a 44-character ADR file name at 1024, long test names on a phone), where its two ends show; the root shows wherever the name leaves room; the whole path is one selection away. At 1440 every Module, Direct, Transitive and Changed row of 3541022 is whole, and 49 of 54 tests (round 11). At 1024 (a 576 px list, path and chain 200 px each since round 13) directories are cut in 21 of 29 direct and 7 of 8 transitive rows, no file name is, and the Tests table drops "Related by" so all 54 names are whole (round 12) |
| E09 on a phone (no board) | At 390 "1 hop 16" lies over four one-module nodes (pkg0, pkg1, pkg10, pkg96); with the north sector (pkg0) open at 1440 its rule passes through the "16" | E09 is drawn at 1440 only. A sector beside north is a few degrees wide and its band at 390 has no place clear of the label (the E10f row's reason); ring 1's label is never shortened (ADR-0057 F), and it stands on its halo. An opened sector's rule runs from the disc to the rim, so beside north it meets the label column |
| E09 large, left column | The Findings and Related tests panels (both 0) and the limits follow the guide, so "Limits of this analysis" starts near y 847 of 900 | The left column holds the same panels on every report; a panel that reads 0 says so (never blank), and the limits are always printed |
| E10e damaged data | The error reads "/affected/0/hops: not integer" where E10e prints "affected[12].hops: expected a whole number from 1, found …" | It is the schema check's own line: a JSON pointer and the rule that failed, the text "Copy the error" copies for a bug report; the report's value is not echoed |
| E01 frame and labels | The toolbar starts at y 73 and the plot at y 162 (1440; 178 with a two-line caption), 716 px wide (E01: 64, 142, 720); top and bottom sector labels sit beside the outer ring, at their sector's middle, not at the frame margin | The title bar is 56 px with its rule and the page's 16 px gap; the three columns and their gaps leave 716 px, and the plot is laid out at its own width, never scaled. One rule places every sector label, a fixed gap outside the rim beside its own ticks (anchors.ts) |
| E01, E02, E05, E06, E10a wording | No repository slug and "<normalised>" versions in the samples' header; "Search paths"; the score's "It is not the chance that the change contains a defect."; the inspector's "n files in the report's graph import this one directly."; "Configuration: defaults." in the score dialog; E10a's "No Python module changed." and Key, without "6 factors"; the List's intro "as tables" in the lettering face; the inspector's three facts on two rows | The fixture reports carry no repository and normalised tool versions (S03's note says so); search matches every path, tests and files included; the score sentence is RISK_MODEL §1's (honest-impact); the inspector counts what the report's graph holds; the dialog says which policy scored the change; nothing is scored without a Python change; a sentence is set in the lettering face (CRITIQUE-2 #17) and the List has five tables; three facts do not fit one row of the 336 px column |
| S01 home, plots at 1440 | The hero's plot and the steps' plot are both 600 px at x 775, flush right (S01: hero 640 at x 736, steps 560 at x 648) | ADR-0051: the narrative is one sticky stage, the same drawing under the hero and every step, so it has one size and one place; the server prints it at the site's two drawing sizes (600 and 358, site.css) and it is never scaled |
| S01 home, Install | Whole workflow files from their first step (33, 20 and 26 lines) under "Full file with its comments:", in 768 px blocks, with an h3 at the h2 step (20/26) and a 17/28 lede; action pins read `<v0.1.0-commit-sha>`; a long line scrolls inside its block | A reader copies the files, so they are whole and their line numbers are the real ones; the blocks keep the page's measure; pins are placeholders until v0.1.0 (release switch, C11.4); a code line is never wrapped, and its block is a focusable, named scroll region |
| S01 home, copy and details | The caption "own change 50edf97..3541022" under the plot; step 2's link to the demo; step 3's lead-in sentence and whole paths on the legs; footer "Security" at 14 px; the notice on the page ground; the limits box 720 px; "Not analysed 0" at 14 px medium, swatch after | The caption names both commits the report compares, where the plot is; the lead-in says what the step's selection is; whole paths as everywhere (the list row above); the notice is a Banner as in the explorer; the box keeps the measure; the plot's corner is the explorer's own (one Plot component) |
| S02 docs, details | h2 28/34 (S02: 24/30, off the scale); header "Docs" at 500; "On this page" without a rule or a current item; nav rows 24 px, group labels 13/18; the factor table has "Full at" and "Points" and two sum rows at 13/18; a second lede and Previous/Next links | The type scale's steps (T01); the header's current page is the underline; "On this page" has no script, so it marks no current section (HC6: the site ships no code but its islands); the table is RISK_MODEL's, every column a factor needs to be recomputed by hand; Previous/Next make the docs a path |
| S03 demo, details | At 390 the comment's two tables scroll sideways inside their frame; the embedded explorer has no Day/Night switch; "Search paths" | The comment is shown as GitHub renders it, and GitHub scrolls wide tables in place; the site's header owns the theme for the whole page (DemoExplorer: `themeToggle={false}`); search as in the explorer |
| S04 not found | The pre-release notice and the footer are on the page; the paragraph keeps the docs measure | The notice and the footer are the site layout's, on every page (C11.4) |
| C01 loading button | A loading button shows its spinner alone at its locked width; C01 keeps the label and grows the button (88 to 106 px) | D01: "spinner opacity; width locked". A button that grows moves its neighbours; the accessible name is kept and `aria-busy` is set |
| Lab against C01/C03, D02 | The States sheet shows Tree row and Table row, not C03's plot node, ring label, sector label, text link and finding row; the Overlays popover lists basis codes; the Motion page's course demo draws each leg on its own 90 ms | The plot's stops have their states on the lab's Plot pages (hover, focus, selected, pinned). **Corrected at round 17:** the lab has no sheet for a text link or a finding row (this row said Surfaces had them); finding rows show only inside the lab's Explorer and List pages (issue #17). The lab is a development page: its Motion demo predates ADR-0052, and the shipped explorer follows the plan (measured: one eased stroke split by leg length). Follow-up in PROGRESS |
| E09 open sector, details | "and 15 more in the list" is a ghost button (13 px, medium, ink) where E09 sets a 12 px secondary line; at 1024 and 390 the opened sector's rule passes within 3 px of a neighbouring one-module node | The line is the action that shows the rest in the list, so it is a button with a button's states; the rule is the sector's true bound, and the neighbour's node sits at its own sector's middle, which at 3.5° is that close |
| E10b, E10c panels | E10c's findings are in the left column, with the score leading the right; E10b's "Nothing affected" note is above the score | The columns hold the same panels in the same order on every report (Findings left, score right); a note about the whole result leads its column so it is read before the number it explains |
| E01 to E04 type details | Limits list 13 px (E01: 12), so the page is 926 px tall at 1440 x 900; "6 factors" 13 px; the inspector hint 14 px on three lines; "n changed modules have no importing test:" in ink; ring label counts regular (E01: semibold); "Not analysed 0" at 14 px medium ink with its swatch after; the Key's "Ring: hops from the change" on two lines | 12 px is the smallest text and is kept for data and marks; running sentences use the small step (13) or body (14) of T01's scale, and the limits are always printed whole (honest-impact). A ring label is one string, read whole by its tests and its tooltip. "Not analysed" is a named place, never blank, at the plot's body size |
| E02 inspector details | Course labels and path names on the plot at 500; "Selected module" 14 px; the path 16 px medium, all in ink; facts 13 px ink; the chain's changed file in magenta with a 12 px semibold "changed"; "Copy path" bordered like "Show in list" (E02: a text button) | Names drawn over ring tints are medium for contrast (Q01); the inspector uses the panel title and data steps of T01; magenta is this pull request wherever a changed file is named (the mark grammar), and its word is the List's; the panel's two actions are the same secondary button, so neither reads as the lesser one (corrected at round 13: the row said a text button) |
| E08a, E10f small | "Full key" on its own line under the popover's note; on the phone a sector tick passes behind the "github 1" label | The link is a control with a 24 px target, not a word in a sentence; the label is drawn on its halo over the tick, which marks the sector's bound |
| S01 hero excerpt, notice, S02 content | The hero's workflow excerpt wraps a long line (its `uses:` pin) where the Install blocks scroll; the notice reads "PRScope is not released yet; the install steps work from v0.1.0."; the impact-score page adds "Floors", "What moves the score, and what does not" and "Changing the weights"; the docs nav's current item is a neutral fill with an ink rule | The excerpt is a picture of the file beside the plot, so it wraps to stay whole in view; the blocks are for copying, so they never wrap. The notice says what a reader can and cannot do today (C11.4's release switch). The page documents RISK_MODEL in full. The current item is ADR-0042's selected row |
| E02 course, details | A hop badge may sit on a ring label when its module is next to north (E09 with the north sector open: badge "1" on "1 hop 16"); course labels and path names lie on their halo over dimmed marks; at 390 a course label may meet the centre count under the inspector's drawer | A badge sits beside its importer, at E02's (+12, -12), and is never moved; its label keeps off the ring labels and takes its other side or goes (round 13). Names and labels are drawn after the marks, on a halo (E02; round 3). At 390 a selection opens the drawer over the plot |
| E03 ring panel, E10c banner | The ring panel's "via … to …" lines are whole paths wrapped over two lines, and the pinned label's box is 16 px tall; E10c's banner is an inset box with a "Warning:" lead-in, where E10c draws a full-bleed band | Whole paths, as in the list (a ring panel has the width); the label's box is its hit box (ADR-0057 F). E10c is a report that was read, so its banner is the explorer's Banner in the page's column; only the two pages with no report (E10d, E10e) are full-bleed |
| List on a phone, details | A link to `#view=list&tab=findings` at 390 opens with the selected tab past the strip's edge (x 392 in a 390 px window); sector ticks pass behind sector labels at 1024 on E09 open, as on the phone; on conditional-imports at 390 a ring-1 bar touches "1 hop 152" | The strip scrolls and shades its edge (the S03 row); scrolling it to the selected tab on load is script the demo pages have no room for (16 B of their cap left, ADR-0056's stop rule), a C13 follow-up. Ticks and the bar: the E10f rows' reasons |
| S01 step 3 and limits, lab | Step 3's leg list runs from the change outward, in ink at 13/18 (S01: from the selected module inward, the import in the secondary ink at 12/20); the line under the limits box is 13/18 in the secondary ink and begins "These are this report's own limits."; the lab's States sheet is wider than its window and shows hover, active and focus live, not drawn; a disabled segmented control drops its selected fill; on the demo's "A small pull request" at 390 the changed file's name starts inside the disc | The legs read in the order the import travels, as the explorer's inspector lists them (one order on every surface), at the site's small step; the limits line is a note under a box, so the secondary ink. The lab is a development page: states are real states, checked live (TEST_REPORT "States"). ADR-0042: a disabled control shows no selection it cannot change. One changed file is named beside its mark, on its halo (E10c's row) |
| E09 on a phone, nodes | At 390 one-module nodes of neighbouring sectors touch (about 40 pairs under 8 px apart on the 2,000 sample and 90 on the 2,600 one at rest, none under 3 px; with a sector open on the 2,600 sample a pair may be 1 px apart, round 16) | E09 is drawn at 1440 only. With 100 sectors a ring-1 sector is about 3 px of arc at 358, less than a node; every node keeps its own place and hit circle, and on a phone the plot only shows and the list is the control (ADR-0053). At 1440 and 1024 no two nodes are under 10 px apart, at rest or with any sector open, on the 2,000 sample and on the 2,600 one at 1440; on the 2,600 sample at 1024 with a sector open, 130 sectors of 2.2° leave up to five pairs 8.5 to 9.4 px apart, their outlines touching and their fills apart (round 15, every sector opened in turn) |
| E05, E06, E01 at their windows | At 1024 the List's own scroll box (640 px) cuts the last line of an eighth transitive row until it is scrolled; the score dialog at 1440 x 900 is 866 px tall and scrolls inside, its title scrolling away; with a selection in the List the inspector has "Copy path" only; the 1024 plot ends at y 710, past E01 1024's 700 px board; the dialog's scale prints its 0 / 30 / 60 / 100 ticks | A table taller than its box scrolls inside it so the page keeps its header in reach (C10.4). The dialog's factor rows carry their inputs (the E06 row above), so six rows and the total are taller than E06's; a native dialog scrolls as one sheet. "Show in list" is offered where the list is not already showing. The plot is laid out at the column's width, 576 px, under a 118 px toolbar. The scale is the side panel's, ticks included: one ScoreScale |
| E09 open sector, its label | At 1024 an opened sector's "(open)" label is not drawn for 1 of 100 sectors on the 2,000 sample (3 of 130 on the 2,600 one), and at 390 for 19 of 100 (38 of 130 on the 2,600 one); its two rules, the panel and the caption always say which sector is open | The label is placed first, in the margin beside its sector, and where the sheet has no clear place there (a phone's 20 px margin; a corner at 1024) it would be printed over marks. The rules bound the sector on the plot in every case (round 15) |
| E01, E05, E10f wording and button | The inspector's hint ends "Select a ring number to emphasise that ring." (E01: "to list that ring."); the Transitive intro reads "…sorted by hops, farthest first." with no "Grouped by package."; on the phone "Show all 29 direct dependents" is a text button (E10f: bordered, full width) | Pinning a ring emphasises it and its panel lists it; "emphasise" is what the plot does. The rows are not grouped (the E05 row above), and "farthest" is the word for hops. The button follows a short table and leads to the rest of it; a ghost button, as "and 15 more in the list" |
| Drawer below 1024 (no board) | A selection's inspector is a modal drawer: a native dialog over a scrim, the page behind inert; it closes by its Clear button or Escape, not by a tap on the scrim | No board draws 600 to 1023 px; E10f's phone shows the list as the control. A drawer that covers the page must hold focus and the pointer (round 16: focus went behind it), which a native modal gives without script; a tap on the scrim does nothing, so a stray tap cannot lose the selection |
| E02, E07, E10e small | "Each leg is one import." shows on the first course line a reader draws, not on a selection opened by link; in List > Tests the related file is in the secondary ink, not magenta; the inspector's three sentences are separate lines; E10e's message starts 16 px higher than the board | The hint teaches the gesture once per load, and a link is not a gesture. Magenta marks a changed file's own row and mark; a test's "imports model/policy.py" may name an affected module, so it is not coloured by what it names. One sentence a line reads as three facts. E10e's block is centred in the page under its banner (round 5) |
| E10c parse failure | The one changed file is named at the centre ("src/hub.py · not parsed") with "1 changed, not parsed" in the caption, not a "1 changed" numeral; its sector reads "top level 3", not "src 3"; the findings strip pushes the plot below a 1000 px window | One changed file is named and several are counted, as E10b draws (round 3; E09 counts its one change, "1 changed", and so does the explorer's E09 page at rest: round 10); `src/` is the source root, so its files are top level; the strip is CRITIQUE-2 #37 |
| S03 demo, phone List | Five tabs in a strip that scrolls, with a shaded edge, where S03/E10f show four that fit | The List has five tables (Changed, Direct, Transitive, Tests, Findings); CRITIQUE-2 #10's strip scrolls and shades the edge with tabs beyond it, so none is dropped |
| E10b sector labels | A sector holding part of the change and no dependents reads "top level 0 / 4 changed" | A sector holding part of the change is labelled (CRITIQUE-2 #7), and its dependents' count is said, zero included |
| S02 docs, E02 wording | At 390 "On this page" follows the lede; the breadcrumb names the docs' own section ("Understanding a report"); code blocks have a "shell / Copy" bar; the docs menu shows a chevron; the toolbar says "All 4 bases shown" (E02: "4 bases on"); the inspector adds "Each leg is one import." | The docs' sections and code headers are C11.2's (docs.ts); the bases line says what is shown (critique2 finding 18); the leg sentence says what a leg is, so the course line is read as imports |
| Home film (shots) | The film's frame is blank in full-page shots | Its still loads lazily and a full-page capture never scrolls to it; scrolled into view it shows whole (chrome-devtools, 1440 Night) |

## G7 re-run (2026-12-06)

Fix commits after the first run, in order:
- 58343ac: the home centre draws each changed file around a 34 px count (S01, E01), and an aggregated change keeps its caption at every size;
- 5c218aa: ADR-0053, a 12 px pitch, so every module the sheet can hold is drawn; hit circles never overlap; the plot is view-only on touch; the north gutter is kept;
- ffce9b2: course labels keep off the caption and every leg;
- fcbe2b2: the Key block in the right column and "n not reached";
- 5a6071a: fitted paths grow back (the phone list);
- bc8a223 and 7d5118a: icons and the 380 px two-column Key popover (fcbe2b2's message claimed the two columns too early; bc8a223 corrects it);
- 077ffa6: the pinned-ring panel and boxed label (E03);
- efe33ce: test sectors by two directories (E04);
- b7020e7: the loading state centred at E10g's measure;
- 7771dd9 and 502f2a7: a changed file's name stays during a selection (7771dd9 went in over the demo budget; 502f2a7 brought it back);
- 219cb37: ADR-0054, the demo cap re-derived by ADR-0049's rule, 81,000 B;
- a13ffe4: the Key popover closes for the Key page; no false test line on E10a.

Checks re-run:
- `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}` (before the last three commits).
- Then a fresh-context sub-agent compared every artboard. It used the shots, and checked the screens with no shot live in chrome-devtools on built explorer pages: E05 List, E06 score, E08b Key page, E09 sector, E10a–c, E11 at 1024 in both themes, the 390 phone, and the 1024 drawer. I confirmed its two worst findings myself (the popover over the Key page, the false sentence) and fixed them (a13ffe4).
- Budgets: explorer JS 217,047 of 222,000 B raw; demo pages 80,046 of 81,000 B; home 59,332 of 60,000 B.

Still unrecorded differences, worst first. The first run never compared most of these screens; its own list is fixed or stands in the table above.
1. E10c parse failure: the plot does not name the unparsed changed file in words, and its hatch is hard to read at 1x. **Fixed (round 2):** the mark's label reads "src/hub.py · not parsed" and the caption "1 changed, not parsed", as E10c; the words carry it where the 1x hatch does not.
2. E01: source sectors are top-level packages, so E01's subpackage sectors (analysis, reporting, model, github, git) collapse into "prscope 40"; and a test under src/ forms a "src/prscope" test sector beside it. **Fixed (round 2), source half:** a package holding more than half of the plotted source modules splits into its subpackages, so 3541022 draws E01's prscope 4, analysis 13, git 3, github 5, model 4, reporting 11, tools 5. **Test half stands:** the report of 3541022 calls `src/prscope/analysis/test_impact.py` a test, because it predates `test_patterns = ["tests/**"]` (25cc3e9) and the default `test_*.py` matched; the explorer copies the report's roles and never reclassifies, and the file's directory is its sector's honest name. Seen on the way: the changed tests draw "tests 2" and "tests/publish 2" sector labels while Show tests is off, where E01 draws none (left to item 3, the calm view).
3. E01: "Show tests" starts on, so E01's calm view (49 marks, names drawn) is never the first view. **Fixed (round 2):** Show tests starts off (`#tests=1` turns it on); 3541022 opens on "49 modules plotted" as E01. The List's Tests table lists every test whatever the switch says (E05: Tests 55 with tests off), and with tests off a test sector holding only changed files is not drawn, so the "tests 2" and "tests/publish 2" labels seen at item 2 are gone; those files stay at the centre with the change.
4. E02, E03: a selection and a pinned ring dim the other marks but not their labels. **Fixed (round 2):** a faded mark gives up its name (opacity 0, with the marks' own cross-fade when a pointer moves the focus, at once otherwise): a selection names only its path (E02), a pinned ring only its own modules, with the other ring labels in the secondary ink (E03), a search only its matches. **Still open:** on 3541022 ring 2 names 2 of its 5 modules where E03 names all five; the layout dropped the other three to collisions with ring-1 names that are now hidden. Naming the focused set needs label placement per focus (the ring panel lists all five meanwhile).
5. E09: an opened sector does not dim the rest of the plot (PROGRESS C10.7 says it does). **Corrected and fixed (round 2):** the dimming works as C10.7 says (measured on large-synthetic-2000 with pkg7 open, 1440 Night: 420 of 425 bars and 58 of 60 marks in `--mark-dimmed`, pkg7's in `--mark`). What E09 has and the explorer lacked is the open sector's name: pkg7 was not among the ten sampled labels. It is now always labelled, placed first, "pkg7 20 (open)" in ink and semibold, with its bounding ticks. **Still open:** E09 draws the open sector's 20 modules as separate marks in a widened sector (the explorer keeps its bars and names them in the panel), and E09's caption says "sector pkg7 opened".
6. E02: at 1440 the inspector sits below the score, and there is no "Show in list"; at 1024 the drawer covers the header. **Fixed (round 2):** at 1440 a selection's inspector leads the right column, above the score; "Show in list" (before "Copy path") opens the first table that shows the selected row, still selected, and is not offered in the List; at 1024 the inspector takes the side column in place of the tabs, with the limits under it, as E02 1024 draws, so nothing covers the header. The drawer and its slide (MOTION_PLAN row 6) are for widths below 1024 only.
7. E05 List: no package groups; Via and "Related by" are cut where E05 wraps the whole chain. **Fixed (round 2, 7a):** Direct and Transitive have E05's four columns (Module, Hops, Basis, "Why it is here"); the chain reads in short names to the changed file ("line 16 → model/report.py:21 → model/report_schema.py:23 → model/policy.py", as E05) and wraps whole, as does the Tests table's "Related by"; the Origin column, which repeated the chain's end, is gone from those two tables. A table of up to 200 rows draws every row so a row can wrap; a longer one (the 2,000-module report) stays windowed at one line per row with the whole chain in the title, since the window's arithmetic needs a fixed row height (7a's first version wrapped windowed rows too; fixed before 7b). **Package groups stand (7b):** see the table above.
8. Phone (E10f): the 12 changed files are one counted dot, since the 38 px disc holds no ring of twelve at the 18 px centre pitch where E10f draws them closer; the table scrolls inside a clipped box with no "Show all". **Fixed (round 2):** E10f's disc is 58 px at its 358 px sheet, not 0.105 of it (38 px): a change of several marks now gets at least 58 px, so the phone explorer and the home page at 358 ring the twelve changed files around the 34 px count (the "S01 home, narrow" row that stood for this is withdrawn). A single change keeps 0.105, as E09 and E11 draw smaller discs. Below 1024 each table shows nine rows and "Show all 29 direct dependents" (worded per table), every row when the selection is further down, and the page scrolls instead of a box; a windowed table (over 200 rows) keeps its box. Seen on the way: E09 and E11, with one change, draw discs of 40 and 44 px where the explorer draws 0.105 of the sheet.
9. E11: ring band widths (a wide ring 1, rings 3–5 squeezed, north labels close). **Fixed for the √ artboards, E11 stands (round 2, ADR-0055):** every artboard but E11 follows the handoff's rk = r0 + (rH − r0)·√(k/H) to 0.1 px, and the explorer's population weights matched none (E01's ring 1 ended at 240 against 202.8). The bands now follow the √ rule, widened only where a ring's modules would not fit at the pitch; E01, E01 1024, E10c and E10f are reproduced to the pixel, and no measured report draws fewer marks than before (ADR-0055's table). E11's equal bands stand (table above); the √ rule makes its ring 1 wider, not narrower.
10. Home: the hero shows a different selection with crowded labels; step 1 draws empty rings; at 390 Night the first leg crosses the "changed" caption. **Round 2:** step 1 is the disc alone, as S01 (the ring rules beyond it and the "Not analysed" place are hidden too, and the scroll narrative brings each rule in with its ring and the place with the last); the crowded labels went with item 4 (the hero names only its path: model/report.py and model/report_schema.py at 600); at 358 no leg crosses the caption box (checked for all three legs at both sizes; item 8's 58 px disc moved the changed marks out). The selection stands (table above).
11. E10a/b/c: no caption line, a short frame, no empty score scale, an inspector hint about rings that are not there (E10a); no in-ring sentence (E10b); the banner below the toolbar (E10c). **Fixed (round 2):** E10a has its caption line ("0 modules plotted · 1 other file changed"), a square frame, the empty score scale (under the note that nothing was scored, which stays: a zero that was not scored is not a zero that was) and no inspector hint; E10b writes "No other module imports the changed files." inside the empty first ring, under the change (anchorsFor places it); E10c's banner sits between the title block and the toolbar.
12. Polish: the score dialog's Close at the bottom, smaller numeral, doubled title, ordinals where the side column prints points; Key popover details; the docs note box's ⓘ and lead-in; the demo explorer inset. **Round 2, 12a:** the score dialog is titled "Potential change impact" once, as E06 (the panel's own heading is hidden inside it), its numeral is the 64 px display size, and Close sits at the top, in the title's row. The ordinals stand: E06's dialog scale numbers its segments 1–5 as the explorer's does, and the side column prints points by CRITIQUE-2 #4. **12b (docs note, S02):** every Note and Warning callout hangs S02's 18 px ⓘ (or the warning sign) in its own column, 12 px before the words, in a 1 px ink frame (corrected at round 11: measured 1 px, as S02); the impact-score page's statement leads with a bold "Not a forecast." **12c (demo inset, S03):** the explorer runs out to the sheet's ruled margins, 16 px inside them (at 1440 its content starts at 33 px, S03's at 20), instead of the sheet's 64 px text measure; at 390 it spans the window with no horizontal scroll. **12d (Key popover, E08a):** the popover pads 14 by 16, rules its "Key" title as the Key block does, and ends its note with "Full key" as an inline underlined link (it still opens the Key page and closes the popover). Explorer CSS 72,469/72,500 B; demo pages 80,990/81,000 B after it.

Not checked: E10d newer version as a page (lab only), the not-found pages, Night at 390 in the explorer, Night for List and the score dialog.

Verdict: **G7: FAIL.** Every automated check passes again, and the first run's differences are fixed or stand with reasons. The re-run's wider comparison found the twelve groups above, unrecorded.

## G7 re-run, round 3 (2026-12-06)

After round 2 (item 12 closed by 7433f7f, ecea84e, 7f1ef5a). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent compared every artboard with the shots, the built site and an explorer page rendered from HEAD's template (chrome-devtools, measured). I checked items 1 and 5 myself in the built site at 1440.

Unrecorded differences, worst first:
1. E02, S01 hero: a selection does not name the selected module itself. On the home hero the plot names `model/report.py` and `model/report_schema.py`, not the selected 3-hop module (confirmed). E02 names `reporting/graph.py` and the chain; at 1024 E02 also names `model/policy.py`. The selected mark sits on the "reporting 11" sector label at 1440. Round 2 item 4 dropped the selected module's own label. **Fixed (round 3):** a selection or a pinned ring names its own modules afresh (placeLabels with a focus): the far end first at any of its spots (outward, its inner side, centred a line under or over it, outward a line lower or higher), then the rest; only focused and changed marks and the course's words (badges, file:line labels, the caption) block a name, so a path's names may cross dimmed marks and its own legs on their halo, as E02's do; a changed file on the path that the calm view left unnamed is named. Measured on 3541022 with E02's selection: 1440 (698 px sheet) names reporting/graph.py, model/report.py, model/report_schema.py and model/policy.py, as E02; the home hero names its four too. **Still open:** at 1024 (558 px) model/report_schema.py finds no spot, where E02 1024 names it.
2. E01 Related tests: E01 draws three relation rows with counts, then "1 changed module has no importing test". The explorer lists every test with a chip and "Show all 54", so the left column runs to about 2,300 px on prscope-c8 where E01's ends near 715 px. **Fixed (round 3):** the panel draws E01's three relation rows (solid line for the two import relations, dotted for a file-name match) with test-file counts (33, 21, 1 on 3541022), any ambiguous-name or conftest link in its own words with a dotted line, then "1 changed module has no importing test: reporting/notices.py" (eight named, then "and n more") and the "Related means" line. Each test with its subject and basis stays in the List's Tests tab (E05, E07). The Findings panel and the List share one "no findings" sentence. Demo pages 80,546/81,000 B after it.
3. E01 sector labels count changed modules too ("github 5 / 4 changed"), with the numeral at 400. E01 counts dependents only ("github 1 / 4 changed"), with the numeral at 600 in ink.
4. E01 calm view names 21 modules, 4 of them changed names around the disc. E01 names 9 and none at the centre. **Fixed (round 3):** E01 names 8 modules, exactly its 2- and 3-hop rings. The calm view now names a ring whole or not at all (a partly named ring reads as a selection): the largest ring that cannot be named whole gives its room to the others, one at a time, and a change of several marks is named by its count alone (one changed file keeps its name, E09, E10c). On 3541022 at 720 the layout names rings 2 and 3 (8 names) and none of ring 1's 29, as E01; on the page, reporting/graph.py gives way to the "reporting 11" sector label (CRITIQUE-2 #2), so 7 show. At 558 ring 3 alone is named; E01 1024 names parts of two rings (5 names), which this rule does not.
5. S01 step 1 draws a `publish/test_run.py` label beside the disc (confirmed at 1440 Day). Round 2 item 10 claimed the disc alone. **Fixed (round 3)** by item 4's rule: several changed marks carry no names, so step 1 shows only "12 changed" (checked at 1440).
6. E10f phone: one aggregate bar ("prscope, 1 hop: 2 modules") on ring 1 where E10f draws all 29 marks (ADR-0053). The plot also names three modules where E10f names none. **Round 3:** the names are gone by item 4's rule (on 3541022 at 358 no ring can be named whole). **The bar stands** (table above).
7. S01 hero layout: the title block (662 x 766) stands 166 px taller than the 600 px chart, because of the workflow excerpt and 44 px buttons. S01 has a block at most 600 px wide, centred on the chart, with 32 px buttons. **Stands** (table above).
8. E08a: the Key popover's right edge (1432) overhangs the Key button (1416) by 16 px. E08a aligns both at 1420. **Fixed (round 3):** the wide popover is placed end-aligned (position.ts `place(..., 'end')`) and grows from its right corner; measured on the demo at 1440, popover and button right edges both at 1397.
9. E01 "Explain the score" is a 500-weight button with no underline. E01 draws a 13 px underlined link. **Fixed (round 3):** a 13 px underlined text button, regular weight, that opens the score dialog (measured).
10. E08b Key page keeps the explorer's header and toolbar, uses a smaller title and a compact back button, and says "Heuristic (not an import)" where E08b says "Heuristic link". **Stands** (table above).
11. S02 docs column is 510 px where S02 is 720 px. The factor table wraps every name, which goes beyond CRITIQUE-2 (j), about running text. **Stands** (table above).
12. Smaller: the inspector and ring panel middle-elide full paths where E02/E03 show short names; the List tab reads "Changed files 16" against the caption's "12 changed" (E05: "Changed 12"); the selected row is grey, not E05's blue tint; install excerpts number lines from 10. **Stand** (table above).
13. Documented in PROGRESS (C11.3) or CRITIQUE-2 but not in the stands table: S03's samples replaced, the demo's comment section (its factor table is clipped at 390), stacked sample buttons at 390 instead of a select, the home's two added sections. **Now in the table above.**

Not checked: E09, E10a-e as pages, E11 at 1024, E04, E06 and List in Night, explorer at 390 Night, S02 at 390, S01 at 390 Night, not-found, the 1024 drawer, the system boards (C9.2 parity only).

Verdict: **G7: FAIL** (round 3). Items 1, 5 and 6 undo round-2 claims (items 4, 10 and 8).

## G7 re-run, round 4 (2026-12-07)

After round 3's fixes (cb8f47e, a6a5be7, 11c36a3). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent compared the artboards with the shots, the live site and a 3541022 page rendered from HEAD (Playwright, measured).

Round 3's claims, checked: all six hold (E02's four path names at 1440; the calm view names only 2- and 3-hop modules and no changed file; S01 step 1 shows only "12 changed"; Related tests rows 33, 21, 1; the Key popover and its button share their right edge; "Explain the score" is a 13 px underlined link). One wording is loose: the rows count test files per relation, so a file in two relations counts on both rows (item 7 below).

Unrecorded differences, worst first:
1. Sector labels (E01, E02, S01, E10f; every width and theme): the count includes the changed modules and its numeral is regular weight in the secondary ink ("github 5 / 4 changed"). The handoff counts dependents only, numeral semibold in ink ("github **1** / 4 changed"). This is round 3's item 3, left unfixed and unmarked. **Fixed (round 4):** a sector label counts its dependents (its modules less its changed files, which keep their own "n changed" line), and draws the count in ink, semibold, after the name in the secondary ink, as E01 ("github 1 / 4 changed" on 3541022; test: plot.test.ts).
2. Explorer page frame (E01-E07 at 1440): the title bar is inset (x 24-1416, y 16, its rule stopping 24 px from each edge), so the toolbar sits at y 89 and the plot frame is 708 px at y 178. E01 has a full-bleed 56 px header with its rule across the page, the toolbar at y 64 and a 720 px frame at y 142. The stands table records the inset bar for E10g only. **Fixed (round 4):** the explorer page's gutter is E01's 20 px with no top padding, and its title bar bleeds across it, so the bar's ink rule runs the page's width (measured at 1440: bar at x 0, 1,430 px wide with the scrollbar; title at x 56, as E01). The page states share it. Left: the toolbar is at y 73 (E01 64, the explorer's 16 px gap against E01's 8) and the plot is 706 px (E01 720) beside the scrollbar.
3. S01 "What it cannot see" prints the sample report's seven limits where S01 lists product-level limits. **Stands** (table above).
4. E10f phone (390): no List/Plot control (the tables come first, the plot after under its own heading); the full score scale and "Explain the score" where E10f has one summary sentence; Findings/Tests tabs after the plot. **Stands** (table above).
5. S01 step 1 lists all 12 changed files as paths in two columns where S01 shows six short names and "and 6 more" (CRITIQUE-2 #18 only). **Stands** (table above).
6. E02 at 1440: the selected mark touches the "reporting 11" sector label below it, and its name starts on the mark's halo. **Still open:** sector labels are placed without regard to a selection.
7. Related tests: the heading counts 54 distinct test files while the rows add to 55, since `tests/unit/analysis/test_context.py` is in two relations. E01's heading equals its rows' sum. **Stands** (table above).
8. Minor: the "Not analysed 0" swatch follows its words (E01 puts it first); the select hint wraps to three lines (E01: two). **Still open** (minor).

Not checked: E02/E03 Night, E04, E09, E10a-e as pages, E11, the score dialog and List in Night, S02 and S03 at 390, not-found, the 1024 drawer, the system boards.

Verdict: **G7: FAIL** (round 4). Items 1 and 2 show on every explorer screen, item 1 on every home plot too.

## G7 re-run, round 17, and the gate skipped (2026-12-07)

After round 16's fixes (2a0724a). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. Two fresh-context sub-agents were started, read-only.

**Site and system boards (build/g7-r17/review-site/): FAIL on three items; no regression and no visual failure.** Holding, re-measured: the home page's four plots at 1440 and 390, static and scrubbed, in both themes; names in their own layer; the centre patch; the tooltip in page coordinates; the modal drawer at 800 and 390 (focus in, Tab inside, Escape returning focus); the focus hand-back at 1440; tokens against T01 in both themes and the motion tokens against MOTION_PLAN; reduced motion; X01's hash; 72 loads without sideways scroll, clipped text, text under 12 px or a request off origin; the site's keyboard path at 1440 and 390.
1. C03 "Text link": hover and active states were missing on every text link (the site's hover set a 1 px underline over a 1 px one; the explorer's three links had a focus rule only). **Fixed:** hover is a 2 px underline, active the body ink, on the site's prose, footer, header menu and docs links and on the explorer's "Explain the score", "Full key" and the GitHub link (measured on the footer's "Source": 1 px to 2 px under a real hover). CSS only.
2. Escape does not dismiss a keyboard-focus tooltip, and a resting pointer keeps its tooltip while keys move focus. **Open:** a fix was written and passes the tests, but it puts the demo pages 19 B over their cap (81,019 of 81,000 B), so it is not in this commit: issue #13, with the budget decision in issue #14.
3. A stands row said the lab's Surfaces sheet shows a text link and a finding row; it does not. **Corrected** (table above).
4 to 6. C03's finding row states, S01 step 1's list size, the 390 hero lede's size, two small touch targets: issues #17 and #15.

**Explorer: the review was stopped before it reported.** Round 16's two keyboard fixes (the focus hand-back, the modal drawer) therefore have the measurements in round 16's section and the site reviewer's check of the demo, and no independent explorer review.

**The gate.** After 17 rounds the maintainer decided to stop the review loop, skip G7 and track what is open as issues. G7 is recorded as **not passed**, not as a pass:
- #13 the tooltip's Escape (accessibility);
- #14 the demo pages' JavaScript cap (80,999 of 81,000 B);
- #15 the explorer below 1024 px: focus, touch targets, crowding;
- #16 what a G7 pass still needs (an independent explorer review of one commit, Firefox and WebKit, a real touch device, the sweeps as a repository check);
- #17 round 17's differences without a recorded reason;
- #18 follow-ups recorded during G7.

Verdict: **G7: not passed; skipped by decision.**


After round 15's fixes (05700f6). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. One fresh-context sub-agent, read-only (build/g7-r16/review-explorer/).

Round 15's claims: all true (two rules for every opened sector of both large samples at 1440, 1024 and 390; Back to the view the Key was opened from; nodes 10 px apart). **No unrecorded visual failure on any board**; tokens on E01 match in Day and Night by computed style; 567 loads and 770 selection and open-sector states without sideways scroll, console output, text over text or text outside the sheet.

Unrecorded, worst first (both keyboard):
1. Focus fell to the page body after four controls pressed by key: "Back to the explorer", "Clear the selection", "Show in list" and, below 1024, "Show all n". **Fixed:** a control pressed by key that goes with what it changed hands focus to the plot's stop or the List's tab (to the drawer's Clear button while the drawer is open). Measured by real keys at 1440, 1024, 800 and 390: after each of the four, and after "Close sector", focus is on a visible stop with its ring, never on the body; a pointer click on plain text moves nothing.
2. Below 1024 focus went behind the inspector drawer, and at 390 the drawer covered controls that still took focus. **Fixed:** the drawer is a native modal dialog: focus moves to its Clear button when it opens, the page behind is inert under a scrim, Tab stays inside it, Escape closes it and focus returns to the row or mark that opened it (measured at 800 and 390, by key and by pointer; no sideways scroll). **Stands** as a design (table above).
3 to 9. The leg hint on a link, two stale figures (corrected above), the Filters popover's last Tab at 390, the related file's ink, the inspector's sentences, E10e's block. **Stand** (table above); the Filters popover is a C13 follow-up in PROGRESS.

To fit under the demo pages' cap: the tooltip is placed in page coordinates, so it follows a scroll with no listener; the centre caption's ground patch is drawn only under a course line, in place of a clip path; the drawer's modality is the browser's. Demo pages 80,998/81,000 B.

Verdict: **G7: FAIL** (round 16: no visual failure; two keyboard failures, fixed in the commit that records this). Round 17 confirms.


After round 14's fix (49646e5). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. The scripted sweep (19 samples, seven states, three widths, two themes) found only recorded cases. One fresh-context sub-agent, read-only, compared every explorer board, the home page's plots and the demo's explorer (build/g7-r15/review-explorer/).

Round 14's claims: true (no two nodes overlapping on the 2,000 and 2,600 samples at 1440 and 1024 with every sector opened in turn; the plot unmoved when a sector opens; the Tests table), with the quoted distances corrected above. The keyboard path by real keys, no sideways scroll or console output on 252 loads and 440 selection and pin states, the site's plots and the demo: all hold.

Unrecorded, worst first:
1. E09 at 1024 and 390: an opened sector whose "(open)" label found no room lost its two rules with it (1 of 100 sectors at 1024, 16 of 100 at 390), so nothing on the plot marked it. **Fixed:** the opened sector's rules are always drawn (measured: two rules for every sector of both samples at 1440 and 1024; test at 720, 576 and 358). The missing label **stands** (table above).
2. E08b: "Back to the explorer" always returned to the Plot. **Fixed:** it returns to the view the Key was opened from (measured: `#view=list&tab=transitive` to the Key and back; test).
3. One-module nodes 9.0 to 9.4 px apart touched outline to outline. **Fixed:** the pitch is 10 px, then a pixel less at a time where a band cannot hold two neighbours (measured, every sector opened in turn: nearest pair 10 px on the 2,000 sample at 1440 and 1024 and on the 2,600 one at 1440). The 2,600 sample at 1024 with a sector open **stands** (table above).
4 to 6. Two sentences and the phone's "Show all" button. **Stand** (table above).

Verdict: **G7: FAIL** (round 15: two failures, fixed in the commit that records this). Round 16 confirms.


After round 13's fixes (7a69409). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. Before the review, a second scripted sweep selected every mark in turn on ten samples at 1440, 1024 and 700 (1,300 selections): no text over text and none outside the sheet. One fresh-context sub-agent, read-only, compared every explorer board and the home page's four plots (build/g7-r14/review-explorer/).

Round 13's claims: all true (no course label over a ring label on 706 selections of three samples at two widths, with a positive control; the 1024 chain wrapping at its arrows with no file name cut and 54 whole test names; a finding's title wrapping at 390). The keyboard path, states by link, click and key, no sideways scroll or console output on 252 loads, the home page's plots at 1440 and 390 in both themes, scrubbed and static: all hold.

Unrecorded, worst first:
1. E09: one-module nodes of neighbouring sectors printed on each other (pkg0, pkg1 and pkg10 on ring 1, 5 px apart at 1440; three pairs at 1024; 54 at 390). **Fixed:** a one-module node takes a place in its own sector and band clear of the ring labels and a node's width from every other node; where a sector beside north has no such place, clear of the nodes alone (measured: nearest pair 9.4 px at 1440 and 9.2 px at 1024 on the 2,000 sample at rest; **corrected, round 15:** 9.0 px with a sector open, where two 9.5 px outlines touch; the pitch is now 10 px, below; test). On a phone they still touch: **stands** (table above).
2 to 8. The List's scroll box at 1024, two stale stands rows (corrected: the 1024 counts; E10g's reason), the score dialog's scroll and ticks, "Show in list" in the List, the 1024 plot's last 10 px. **Stand** (table above).

To fit the node placement under the demo pages' cap (it was 74 B over), the opened sector's caption keeps its height by a CSS rule (two lines on a large report) instead of a second, unseen line, and the Tests table is told apart in CSS by its name instead of a class set in script: demo pages 80,966/81,000 B.

Verdict: **G7: FAIL** (round 14: one failure, fixed in the commit that records this). Round 15 confirms.


After round 12's fixes and the sweep (de254f1). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. Two fresh-context sub-agents, read-only, against the committed boards: the explorer in Playwright (build/g7-r13/review-explorer/), the site and system boards in chrome-devtools (build/g7-r13/review-site/).

**Site and system boards: PASS.** All seven round-12 claims true (step 1 with no name, static and scrubbed; the phone menu closing as focus leaves, Escape returning focus to its button; the lab's table row; numerals in ink; two ledes in the body ink; no "Select a mark" on touch). No failure. Tokens against T01 in both themes, the motion tokens against MOTION_PLAN, Q01's sizes and contrast, X01's hash, no sideways scroll on 18 pages at four widths, no request off origin, the keyboard path at 1440 and 390: all hold. Five minor differences, now recorded (table above). Not checked by it: the lab's plot, inspector, list, score, dialog and overlay sheets by eye; D02 frame by frame; pointer hover live; the film playing.

**Explorer: FAIL.** All seven round-12 claims true; the keyboard path on E09 at three widths without a defect; no sideways scroll or console output on 117 loads. Unrecorded, worst first:
1. A selection's course label over a ring label ("bench_snapshot.py:29" across "1 hop 29" at 1440; 2 of 49 selections on 3541022, 9 of 78 on the 150 sample). **Fixed:** a course label keeps off the ring labels as it does off the caption, taking its other side or going (test: every selection in turn on four samples; measured on the three selections named).
2. List > Transitive at 1024: "model/report_schema.py:23" broke inside the word in a 173 px chain column (round 12's 30%). **Fixed:** the path and the chain share the 576 px list evenly again (200 px each; measured: the chain wraps at its arrows, no file name cut in Direct or Transitive), and the Tests table still drops "Related by".
3. List > Findings at 390 cut a finding's title with an ellipsis. **Fixed:** it wraps (measured on prscope-c8: none clipped).
4 to 10. A tab out of view on a phone link; "Copy path" (the stands row was stale, corrected); E10c's banner; labels over dimmed marks; ticks behind labels; a bar at "1 hop 152"; the ring panel's lines. **Stand** (table above).
11. hostile-paths prints "0 modules" in its title block beside "8 modules plotted": the fixture's own `stats.modules` (a hand-made report); a C13 look at the fixture, recorded in PROGRESS.

Verdict: **G7: FAIL** (round 13: the site passes, the explorer fails on three items, fixed in the commit that records this). Round 14 confirms the explorer.


After round 11's fixes (24b5787). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. Two fresh-context sub-agents, read-only, against the committed boards (`design/handoff/prototype/`, served locally) and `design/screens/`: the explorer in Playwright (build/g7-r12/review-explorer/), the site and system boards in chrome-devtools (build/g7-r12/review-site/).

**Site and system boards.** Round 11's claims: all true. Unrecorded, worst first:
1. A regression from round 11's names layer: S01's step 1 showed seven module names on the empty sheet at 1440 (the narrative's ring layers and the static step's rule addressed `.marks` only). **Fixed:** both hide the names with their rings (measured: no name at step 1, static or scrubbed at scrollY 700 to 1000).
2. At 390 keyboard focus went under the open header menu. **Fixed:** the menu closes when focus leaves it (measured on /docs/: after "Night", Tab lands on "Docs menu" with the menu closed and the element on top).
3. Lab, States sheet "Table row": the file name was cut ("…/gr….py"). **Fixed:** the row's path takes the room of its empty "via" ("prs…/graph.py").
4. Step numerals in the body ink (round 11's change caught them). **Fixed:** ink. 5. The not-found paragraph and the docs lede in the secondary ink. **Fixed:** body ink.
6 to 8. The hero excerpt's wrapped line, the notice's words, S02's extra sections and nav item. **Stand** (table above).
9. The phone plot's "Select a mark to see why it is here", which a touch screen cannot do. **Fixed:** the sentence is gone.

**Explorer.** Round 11's claims: true but two. False: "the caption sits inside the disc" (its 56 x 32 px ground patch had corners 9 px outside a 38 px disc, over ring-1 nodes); the list-paths row's "the file name and the root always show" at 1024. Unrecorded, worst first:
1. The score scale stayed empty on a page opened in the List (`#view=list…`): it waited for a sounding no plot played. **Fixed:** a page that opens in another view has nothing to wait for (measured: five fills and the marker drawn).
2. At 390 "Not analysed n" was printed over a module name (syntax-error-hub "src/c.py", chain "src/main.py"). **Fixed:** a name gives way to the place, as to a sector label (measured: none under it on four samples).
3. The centre caption's patch (above). **Fixed:** clipped to the disc (since round 16: drawn only under a course line, so at rest there is no patch at all).
4. List at 1024: 21 of 29 direct and 53 of 54 test names cut, some file names. **Fixed:** the chain takes 30% and the Tests table drops "Related by" under 600 px (measured: no file name cut; tests whole; stands row reworded).
5. A focused stop's tooltip stayed put when the page scrolled. **Fixed:** it follows (measured: stop y 630 to 512, tooltip 622 to 504).
6. E09's panel: the committed board lists five rows and "and 15 more in the list". **Fixed:** five rows (rounds 9 and 10 corrected above). 7 to 12. **Stand** (table above).

Verdict: **G7: FAIL** (round 12): failures on both sides, all fixed in the commit that records this; round 13 confirms.

After round 12, a scripted sweep (19 samples, seven states each, 1440, 1024 and 390, Day and Night at 1440 and 390) looked for text over text, text outside the sheet, an empty score scale, a cut file name, sideways scroll and console output. One more overlap: worked-example at 390, "src/admin.py" over the kept "2 changed" count. **Fixed:** a name gives way to a kept centre count (test). The file names it found cut are longer than their column (stands row reworded).


After round 10's fixes (6bb4164). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. Two fresh-context sub-agents, read-only: one compared every explorer board (E01 to E11, Day and Night, 1440, 1024 and 390) with one-file pages rendered from the working tree in Playwright (screenshots in build/g7-r11/review-explorer/, not committed); one compared the site and the system boards in chrome-devtools (below).

**Site and system boards.** The second reviewer found the boards served for the review (build/cd12, an export of 2026-12-04) differ from the committed handoff, so it compared against `design/handoff/prototype/` and `design/screens/`; the explorer boards differ there by two lines of markup each (E10g and E11 were read from the committed files). Holding, re-measured: every stands row for S01 to S03, the tokens against T01 (colours, type scale, spacing, radii, borders, focus, node sizes, motion), the six states live, motion with and without reduced motion, no text under 12 px or under 4.5:1, no sideways scroll on 18 pages at 1440, 1024, 390 and 360, no request off origin, X01 byte-identical.

Unrecorded differences, worst first, and what became of each:
1. S01 hero and step 3 (all widths): dimmed marks were painted over the changed file's name ("model/○olic○.py" at 358). **Fixed:** names are drawn in their own layer after every mark, so a name may cross a dimmed mark on its halo (E02) and no mark is painted over a name (test on the server render; measured below).
2. S01 at 1440: plot sizes and places. **Stands** (table above, ADR-0051).
3. Lab, C01 "Tree row": the fitted label collapsed to "prs…/" in a 382 px row. **Fixed:** the label is the row's flex child, so it measures the row's free space (measured: "prscope/reporting/ 4 modules · 1 changed" whole).
4. S01 running text in the secondary ink where S01 uses ink2. **Fixed:** the hero lede, the steps' paragraphs, the Install lede and the footer line use `--text-body`.
5. C01 loading buttons; 6 and 7. S01 Install and copy; 8. S02; 9. S03; 10. S04; 11 and 12. the lab. **Stand** (table above).
False claim: round 2 item 12b's "1.5 px ink frame" on the docs' statement callout; it is 1 px, as S02 draws it. Corrected there.

**Explorer.** Round 10's claims: all hold at 1440 and 1024; two were loosely worded and are corrected above (focus at 390; "E09's line"). Only recorded differences on E01 to E04, E06, E08a, E08b, E09 at 1440 and 1024 (rest and open), E10a to E10g, E10f and E11; no sideways scroll and no console error on any page.

Unrecorded differences, worst first, and what became of each:
1. List tables at 1440 cut names in the middle (E05, E07): the Module column was 243 px, so 4 of 8 transitive rows, most tests, the tests' Origin and a changed file were elided. **Fixed:** the path column takes 40% (286 px; 60% in Changed files, 46% in Tests from 600 px), and the Tests table has E07's columns with no Origin (the inspector gives the chain). Measured at 1440 on 3541022: no elided name in Changed files, Direct or Transitive; 5 of 54 tests (stands row).
2. E07 Tests at 1440: "Related by" broke paths inside a word, in rows 69 px tall. **Fixed:** the relation names its subject by a short path, as the dependents' chains do ("imports model/policy.py"), and wraps at spaces only; rows are 36 px at 1440 (E07: 34).
3. E07 has no single matching screen. **Stands** (table above).
4. E09 at 390: the centre caption's ground patch ran 4 px past the disc, over three ring-1 nodes. **Fixed:** the caption sits inside the disc at every size (measured at 390: patch and disc both end at the same y; test at 358 and 720, rest and open).
5. E09 open at 390: "pkg36 20" over two ring-7 nodes. **Fixed:** a one-module group's node is an obstacle to a sector label, as a mark is (measured: no sector label over a node, rest and open; test).
6. E09 at 390: "1 hop 16" over four one-module nodes; 7. the north sector's rule through "1 hop 16". **Stand** (table above).
8. E09's left column panels; 10. E10e's error line; 11 and 12. E01's frame and sector label places; 13. wording. **Stand** (table above).
9. hostile-paths: the untested modules were joined by a comma with no space. **Fixed:** ", " (measured: "--output=x.py, -leading-dash.py, …").
Not a board: a pinned ring is not written to the link (state.ts keeps the view, tab, sort, filters and selection; a ring pin is the plot's own emphasis); recorded in PROGRESS as a follow-up.


After the opened sector (c889bdf) and its link (4b50e9e). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent compared E09 (1440 x 900, Day and Night) with large-synthetic-2000 rendered from HEAD in Playwright; screenshots in build/g7-e09-r10/ (not committed). I re-measured the claims marked below.

Round 9's fixes, checked and holding: no node or bar stroke under a whole ring label; ring 2 "2" and "2 hops 113" on hover; the opened sector 64.4° between ink rules from r 75 to about 304; pkg7's 20 modules as marks; the ring rules unchanged when open; nothing dims (361 of 361 bars in ink); open while a module of it is selected, closed by Escape; eight panel rows, "and 12 more in the list", Close on its own row; "sector pkg7 opened"; the link #sel=a:4:source:pkg7 opens it. Stands rows E09 (disc) and E11 hold.

**False claims found:**
1. Round 9 item 3's stand, "the caption's per-hop counts (two lines at 1440)": with a sector open it is three lines (48 px, re-measured), and the plot runs to y 910 in a 900 px window. Corrected above; open.
2. ADR-0057 "As landed": "focus and a pin on 5 show '5 hops 518'; Escape unpins, a second Escape gives '5'" holds by keyboard only. A pin by pointer gives the numeral back on the first Escape (re-measured: "5 hops 518" pinned, "5" after one Escape), since a pointer pin leaves no keyboard focus showing; and Escape then Enter on a focused ring pins it with its label left as a numeral (pressed, "3"). Corrected in ADR-0057.
3. The E10c stands row said E09 names its one changed file; E09 counts it ("1 changed"). Corrected in the row.

Unrecorded differences, worst first:
1. Keyboard focus is lost when a sector opens: Enter on a group replaces it with marks and focus falls to the page body (re-measured), and again after Escape from a module inside it; the next Tab starts over. Accessibility, on E09's path.
2. With a sector open, the centre shows the changed file's name, "pkg0/mod0.py", where E09 keeps "1 changed" (re-measured); E09 at rest shows "1 changed" on one line, the explorer on two.
3. Two pkg7 modules are named inside the open sector (E09 names none), and the sector's own rule runs through "pkg7/mod207.py".
4. A link written while a module inside the open sector is selected (#sel=m:pkg7/mod1407.py) reloads with the sector closed.
5. Round 9 items 4 to 8 (ring-label text, "8 hops 6" beside "1 changed", marks against bars, sector order and labels, bar stroke and length) unchanged and still without a fix or a stands row.
6. Minor: "pkg7 20 (open)" and a selected name 3.7 px apart on one line; "and 12 more in the list" starts 13 px right of the rows (button padding); pinning a ring hides all ten sector labels; the toolbar's wording (not E09-specific).

**Fixed (after round 10):**
- Item 1: focus follows the sector. Enter on a group moves focus to the first of its modules, now a mark; Escape from a module moves it to the group that holds it again; "Close sector" returns it to the plot's tab stop (Playwright at 1440 and 1024: `a:4:source:pkg7` to `m:pkg7/mod1107.py`, `:focus-visible`, and back; jsdom tests). **Corrected (round 11):** at 390 the 4-hop modules stay one group in the open sector, so focus stays on `a:4:source:pkg7`; it is never lost.
- Item 2 and item 3: an opened sector names no module, so the centre keeps "1 changed" (measured: no `.mark-label`, centre "1 changed"). "1" over "changed" stands (table above).
- Item 4: a selected module that the plot draws only inside a group opens its sector, from the plot, the list or a link (`#sel=m:pkg7/mod1207.py` reloads with "pkg7 20 (open)" and 20 marks).
- False claim 1: with a sector open the caption names the sector in place of the counts by hop, "2,000 modules plotted · 1 changed · sector pkg7 opened · 100 not reached" (**corrected, round 11:** not E09's words, which add "as 100 sectors" and "bars are linear counts"; the guide beside the plot says both); the line at rest stays under it, unseen, so the caption keeps its height and the plot does not move (measured at 1440: caption 32 px and plot y 178 to 894, open and closed; 1024: plot y 134 to 710).
- False claim 2: a pinned ring's label is whole whatever Escape did before (Escape then Enter on ring 3: pressed, "3 hops 424").
- Item 5 (round 9 items 4 to 8): item 5 fixed (a two-line sector label over the north of the sheet stands on its last line: "pkg0 19 / 1 changed" ends at y 234, "8 hops 6" starts at y 241, no longer on one line); item 8 fixed (bars are E09's: a 2 px stroke from 2 px past the band's edge); items 4, 6 and 7 stand (table above).
- Item 6: "and 12 more in the list" (**corrected, round 12:** the committed E09 lists five rows and "and 15 more in the list"; round 9 read eight from a stale export, and the panel now lists five) hangs on the rows' edge; the label spacing and the pin stand (table above).
- Round 6 item 4 (open since then): a pinned ring 2 names all five of its modules at 1024 (a focused name beside the ring labels' column slides clear of it, still over its mark: tools/report_schema.py).

Not checked: 1024 and 390; reduced motion; opening a sector from the List or a sector label; Night at rest pixel by pixel.

Verdict: **G7: FAIL** (round 10, E09). Three false claims (corrected), lost focus, the centre label and caption when a sector opens, and round 9 items 4 to 8 still undecided.

## G7 re-run, round 9: E09 only (2026-12-07)

After ADR-0057's B, D and F landed (70a8685). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent compared E09 (1440 x 900) with large-synthetic-2000 rendered from HEAD in Playwright, Day and Night (Night as tokens: there is no E09 Night board). Screenshots in build/g7-e09/ (not committed). I re-measured the two false claims in a scratch test before recording them.

**False claims found:**
1. ADR-0057 and PROGRESS said the 2,000 sample "draws E09's edges, 153, 186, ...". It draws the pure √ rule round the 0.105 disc: r0 75 and edges 152, 184, 209, 229, 248, 264, 279, 294 at 716. E09 (scaled to 716): 39.8 and 129.8, 167.1, 195.7, 219.8, 241.1, 260.2, 277.9, 294.4. Rings 1 to 7 end 22, 17, 13, 9, 7, 4 and 1 px further out. Corrected in ADR-0057; round 5's item 1 (geometry and disc) stays open.
2. Round 8 item 2 ("no mark lies under a ring label") and ADR-0057 F: single-module aggregates are drawn as marks but tested as neither marks nor bars, so "2 hops 113" stays whole with pkg98's node at (323, 194) and pkg99's at (333, 192) under its box. Open (ADR-0057, "Found at G7 round 9"). **Fixed (after round 9):** every drawn node buries a label, marks and one-module groups alike; ring 2 now shows "2" and "2 hops 113" on hover (Playwright, 1440); a test checks no node lies under a whole label past ring 1 on the 150, 2,000 and 2,600 samples at 716, 720, 600 and 358.

Unrecorded differences, worst first:
1. The disc and ring bands (above): disc 40 vs 75 px. **Stands (ADR-0058):** the written 0.105 rule; a smaller disc measured gains no mark (stands table).
2. E09 with a sector open (pkg7; round 2 item 5's open part): E09 widens the open sector to 64° between two ink rules and draws its 20 modules as marks, leaves the rest of the plot undimmed and labels it "pkg7 (open)" at the right margin. The explorer keeps its 3.5° (three marks, bars of 12 and 4, one mark), dims 361 bars and 117 marks, and labels it "pkg7 20 (open)" at the south-west. **Fixed (after round 9):** an opened sector takes 64° and draws its modules as marks (all 20 of pkg7's from 600 px; at 390 a 64° slice cannot hold twelve 4-hop marks at the pitch, so they group), between two ink rules from the disc; the rings do not move; nothing else dims; it stays open while one of its source modules is selected, and Escape closes it (Playwright at 1440, 1024 and 390, Day and Night; jsdom test). **Stands:** its place (south-west: sectors run in code-point order, item 7) and its label's count (the "name n" rule).
3. The open sector's panel and caption: E09 lists 8 rows, "and 12 more in the list", Close sector on its own row, Modules by hop in the right column, and one caption line ("2,000 modules plotted as 100 sectors · 1 changed · sector pkg7 opened · bars are linear counts"). The explorer lists 5 rows with headers, "15 more in the list" beside Close sector, Modules by hop on the left, and two caption lines without "sector … opened"; the plot starts at y 178 (E09 142) and ends at y 894 of 900. **Fixed in part (after round 9):** eight rows, "and 12 more in the list", Close sector on its own row; the caption says "sector pkg7 opened". **Stand:** the table's header row (a table's columns are named), Modules by hop in the left column, and the caption's per-hop counts (the counts are the plot's numbers). **Corrected (round 10):** two lines at rest, three with a sector open (48 px), which pushes the plot to y 194-910, past a 900 px window; open, not standing.
4. Ring labels: E09 shows 1 to 7 as numerals and "8 hops"; the explorer shows "1 hop 16", "2 hops 113", 3, 4, 5, 6, "7 hops 24", "8 hops 6" (ADR-0057 F: ring 1 never a numeral; 2 rests on false claim 2).
5. "8 hops 6" and pkg0's magenta "1 changed" share a line 16 px apart (reads "8 hops 6 1 changed"); "1 changed" dips into ring 8's band. E09 sets "pkg0" at the top margin, 52 px above "8 hops", with no count or "1 changed". Improved since round 8, not settled.
6. Which modules are marks: E09 aggregates every ring outside the open sector (478 bars, 14 on ring 1); the explorer draws 121 marks (62 single-module aggregates) and 363 bars, ring 1 as 15 marks and 1 bar (ADR-0053, ADR-0055; not in the stands table).
7. Sector order and names: E09 orders pkg0, pkg1 ... pkg99 numerically and names pkg0, pkg10 ... pkg90 without counts; the explorer orders by code point (pkg0, pkg1, pkg10 ...) and names pkg0, 18, 27 ... 90 with counts (HANDOFF's "name n").
8. Bars: E09 2 px stroke from 2 px past the band's edge, longest 20.6 px; the explorer 3 px from 4 px, longest 14 px.
9. Minor: 22 sector ticks the board does not draw; the board's 1° neatline ticks are retired (CD1.4, ADR-0036: the board is stale there); toolbar and empty right column differ from E09's open-sector state (not E09-specific).

Checked and holding: F's behaviour (hover reveal after the tooltip delay, Escape, focus, pin, a second Escape) as ADR-0057 "As landed"; Day and Night tokens; the E10c stands row. A buried label's hit box is about 15 x 22 px, under the 24 px target.

Not checked: opening a sector from the List or a sector label; large reports at 1024 and 390; reduced motion.

Verdict: **G7: FAIL** (round 9, E09). Two false claims (corrected above), the disc and the open-sector view are fidelity failures; items 4 to 8 need a fix or a stands row each.

## G7 re-run, round 5 (2026-12-07)

After round 4's fixes (f7f735d). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent compared the artboards with the shots, the live site and one-file pages rendered from HEAD for several samples (Playwright, measured), including screens no earlier round reached.

Round 4's claims, checked: all hold (sector labels "github 1" with the count semibold in ink; the title bar spans the page with the title at x 56; round 3's claims still hold; a pinned ring 2 now names all five of its modules, which settles round 2's open item 4).

**False claim found:** round 2 item 9 and the E11 row of the stands table say E09 follows the handoff's √ ring rule. Measured on large-synthetic-2000 at 1440 it does not: E09's ring edges are 130.5, 168, 196.8, 221, 242.4, 261.7, 279.5 and 296 px round a 40 px disc; the explorer's are 89, 113, 153, 208, 247, 266, 280 and 294 round a 75 px disc. ADR-0055's capacity floor widens the outer rings and squeezes rings 1 and 2.

Unrecorded differences, worst first:
1. E09 (large-synthetic-2000, 1440): the ring geometry above, and a 75 px disc where E09 draws 40 px (seen at round 2 item 8, never decided). **Still open:** turning ADR-0055's floor off past the mark cap would draw fewer marks on the deep-heavy case (290 today), which ADR-0055 forbids; E09 needs its own measured revision of ADR-0055.
2. E04 tests shown (3541022, 1440): no module or test is named (no ring can be named whole with tests on); the changed test's two conditional edges are not drawn; the basis chips read Conditional 0 and Heuristic 0 where E04 shows 2 and 1; the ring labels count tests ("1 hop 62"); the caption is the ordinary counts line, not E04's "plotted with tests · conditional dashed, the name match dotted". **Stands** (table above), except the chips (round 5 check).
3. E10d and E10e (1440): the block sits high (centre near y 360-417 of 1000 against E10's 478 of 900) and is 408 px wide against about 512; E10d's action is the secondary "Copy the report format" where E10d has the primary "Copy the PRScope version", without "What the formats mean" or "by PRScope x"; E10e's banner is inset with a "Warning:" lead-in where E10e draws a full-bleed band. **Fixed (round 5, ADR-0056):** the state page is a full-height column: the banner runs the page's width under the title bar and the message is centred in the rest, at most 520 px wide (measured at 1440: E10d's block centred at y 478, as E10d; E10e's banner x 0 to 1440; no scroll at 1440 or 390); E10d's copy action is primary. **Stand** (table above): the action and the copy, and E10e's "Warning:" lead-in.
4. E02 (Day and Night): hop badges sit at each leg's middle; E02 sets each beside the leg's outer node, offset (+12, -12). **Fixed (round 5):** each badge sits at its leg's importer plus (12, -12), as E02 (measured: graph.py:21's badge 3 beside the selected mark; the four path names still drawn).
5. E10c (1440): no "1 changed" numeral at the centre, only the named mark (E10c draws the numeral, the ringed mark and "hub.py, drawn at the centre"); the Not analysed chip reads 0 while the plot's corner reads 1; the sector reads "top level 3" where E10c reads "src 3"; the findings strip pushes the plot below a 1000 px window (CRITIQUE-2 #37 only). **Stands** (table above).
6. E06 Night: a 16 px title where E06 has 20 px; a Close text button where E06 has a close icon; a longer intro. **Fixed (round 5, ADR-0056):** the reading dialog's title at the h2 size (20/26 px, measured) and Close as an icon button named "Close". The intro stands (it is the score's honest-impact statement).
7. Minor: E11 1024's "1 changed" breaks over two lines and a caption sits above the plot; E09 with a sector open puts "15 more in the list" beside Close sector and Modules by hop in the left column; S02 at 390 adds "Full at" and "Points" columns so names wrap; the not-found paragraph wraps at the docs measure, and the page logged one console error (not inspected).

Not checked: the 1024 drawer, the explorer at 390 Night, E10b (no sample), S01's narrative at 390 Night, the system, craft and motion boards.

Verdict: **G7: FAIL** (round 5). Items 1-3 are fidelity failures; item 2's chip counts and the not-found console error need a look beyond fidelity. **Checked (round 5), neither is a bug:** the basis chips count dependents by their basis, the filter's own unit: with tests on, 3541022 has no test related by name alone (its name-matched file also imports the change, so its basis is confirmed) and no conditional dependent (the conditional edges leave a changed test, which is the change, not a dependent). E10c's chip reads 0 because its one unparsed file is the change; the plot's corner counts every file not analysed, 1. The not-found page's console line is the 404 response for the page itself. Both chip differences stand (table above).

## G7 re-run, round 6 (2026-12-07)

After round 5's fixes (a71e3fb, 8779c98; ADR-0056). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent measured the live site and pages rendered from HEAD (3541022, plus newer-format and damaged copies for E10d/E10e) in Playwright, including screens no round had checked.

Round 5's claims, checked: none false (E02's badges at each importer plus (12, -12); E10d's 520 px block centred at y 478 with a primary action; E10e's banner across the page; no scroll at 1440 or 390; E06's 20/26 px title and icon Close; sector counts; the title bar; the Key popover's edge). One qualification: a pinned ring 2 names all five of its modules at 1440 only (item 4).

Unrecorded differences, worst first:
1. S01 hero and step 3 at 390 (Day and Night): the course label "changes.py:16" starts at x -6, past the plot frame and off the screen ("nges.py:16"); the selected reporting/changes.py is not named; the leg to the centre crosses "model/policy.py". S01 390 names model/report.py and report.py:21, all inside the frame. **Fixed (round 6):** a leg label never leaves the sheet's inner neatline (courseOf takes the sheet's size; a label that would leave takes its other side, or is dropped and stays in the inspector and the list). Measured at 390: every label within the frame (x 34 to 341 inside 16 to 374), no sideways scroll; the hero names model/policy.py and model/report.py, with report_schema.py:23 and report.py:21.
2. List at 1024: "Why it is here" is hidden, so Direct and Transitive show Module, Hops and Basis only; at 1280 it is back. E05 and round 2 item 7a define four columns; only the drop below 600 px is recorded. **Fixed (round 6):** the phone rule applies under 480 px of the List's own width; the 1024 column (about 576 px) keeps all four columns (measured: Module, Hops, Basis, Why it is here).
3. E02 at 1440 (selection reporting/graph.py): the selected name is printed over the "reporting 10 / 1 changed" sector label, so the sector's name disappears and "1 changed" reads as graph.py's. E02 keeps the name clear of the sector label. **Fixed (round 6):** while a selection or a pinned ring is named, the sector labels give way (an opened sector keeps its name, E09); they return when the focus ends. Measured at 1440: the four path names, no sector label under them. **Stands:** E02 keeps its sector labels during a selection; fading only the label a name lands on costs 28 B the demo cap does not have (ADR-0056's stop rule).
4. E03 at 1024: pinned ring 2 names 4 of its 5 modules (tools/report_schema.py has no name). **Still open:** a focus names what has room; at the 566 px sheet that module finds no spot.
5. Explorer at 390 Night, S01 hero and step 2 at 390: the recorded ring-1 bar crosses the "29" of "1 hop 29". **Stands** with E10f's bar (table above).
6. E10e at 1440: "Copy the error" is primary; E10e draws it outlined. Round 5 made both state actions primary; only E10d's is. **Stands:** one action per state page is primary; an outlined E10e action costs 18 B the demo cap does not have (ADR-0056's stop rule).
7. S01 at 390: step numerals 64 px (S01 390: 44 px) and step headings 28 px (24 px): the 1440 sizes at every width. **Fixed in part (round 6):** below 768 px the numerals take display-s (40 px), the type scale's step nearest S01's 44. The headings keep the h1 step (28 px): S01's 24 px is off the scale.
8. Page states (E10a-g) at 1440: the title bar's icon and title sit at its top, not centred in its 56 px. **Fixed (round 6):** centred (measured: title at y 17, height 22, in the 56 px bar).
Smaller: E02's inspector line "Confirmed / Source module / 3 hops" wraps to two rows; the selected path is in the secondary ink where E02 uses ink.

Newly checked: the drawer below 1024 (no artboard; it covers the title bar and the theme switch, with no scrim; not counted); the explorer at 390 Night; S01's narrative at 390 Night; E03 at 1024; the List at 1024.

Not checked: E02 and E03 Night at 1440 and 1024; E09 and E11 again; E10b; S02 and S03 at 390 Night; the system, craft and motion boards; the drawer's motion against MOTION_PLAN row 6.

Verdict: **G7: FAIL** (round 6). Items 1-3 are fidelity failures (text off the screen, a dropped column, labels printed over each other); item 4 breaks the ring-naming rule at 1024.

## G7 re-run, round 7 (2026-12-07)

After round 6's fixes (e61662c). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent measured the live site and pages rendered from HEAD (3541022, fifty-findings, hostile-paths, pair, and newer-format and damaged copies) in Playwright.

Round 6's claims, checked: none false (the 390 home's labels inside the frame, no sideways scroll, 40 px numerals; E02's four path names with no sector label under them, the labels back when the selection ends; the List's four columns at 1024; the state pages' bar centred; the earlier claims). Round 3's open item "model/report_schema.py has no name at 1024" is now settled: all four path names show at 1024.

Unrecorded differences, worst first:
1. E10b with an aggregated change (fifty-findings, 1440): the empty first ring is drawn ("1 hop 0") but "No other module imports the changed files." is not: anchors.ts places the sentence only when the layout has marks, and a change of many files is one counted dot. With the change drawn as marks (hostile-paths) the sentence shows. Ring 1 also ends near r 295 in a 716 px sheet where E10b's ends near r 210, and the findings strip pushes the plot to y 216. **Fixed (round 7):** the sentence is placed when the change is drawn at all, as marks or as one counted dot (anchors.ts; test on fifty-findings); measured at 1440, clear of the "50 changed" caption. **Stands:** ring 1's width follows the √ rule for one ring (ADR-0055), and the strip is CRITIQUE-2 #37.
2. E01, E02, E03 at 1024: the counts caption wraps to two lines above the plot, so the frame starts at y 178 (E01/E02 1024: no caption, the frame at about y 117) and the plot's bottom, y 754, is past E02 1024's 700 px artboard. **Fixed (round 7):** at 1024 the counts line goes under the plot, so the plot starts under the toolbar (measured: toolbar to y 118, plot y 134 to 700 in a 768 px window, the line under it); 1440 keeps it above, as E01.
3. S03 demo at 390 (Day and Night): the List's tab row overflows its scroller (427 against 366 px), showing a sliver of a fifth tab; a second Findings/Tests tab row follows the plot. E10f/S03 390 show four tabs that fit. **Stands** (table above).
4. E10b sector labels: a sector with no dependents is labelled "top level 0 / 4 changed"; E10b draws no sector label. **Stands** (table above).
5. Minor: S02 at 390 puts "On this page" after the lede (S02: before the breadcrumb), its breadcrumb says "Understanding a report" (S02: "Reading a report"), the command block has a "shell / Copy" bar, the docs menu button a chevron (S02: three lines); E02 1024's toolbar says "All 4 bases shown" (E02: "4 bases on") and the inspector adds "Each leg is one import." **Stand** (table above).

Newly checked: E02 and E03 Night at 1440 and 1024 (only recorded differences); E10b on fifty-findings and hostile-paths; S02 and S03 at 390 Night (no sideways scroll); focus rings at 1440 (plot: a 2 px ink ring at r 11, as C01's focused node; List: rows outlined 2 px ink inset 2 px, headers 2 px offset 2 px).

Not checked: E04, E09, E11 again; E10b in Night or at 390; the system, craft and motion boards; the drawer's motion.

Verdict: **G7: FAIL** (round 7). Item 1 drops a sentence that says what the plot means; item 2 pushes the 1024 plot past the window.

## G7 re-run, round 8 (2026-12-07)

After round 7's fixes (aef7599). `python tools/dev.py shots`: OK, 270 shots, smoke on 19 samples over 114 pages, contract `{"reduce":"pass","no-preference":"pass"}`. A fresh-context sub-agent measured the live site and pages rendered from HEAD (3541022, fifty-findings, large-synthetic-2000 and -150, newer-format and damaged copies) in Playwright.

Round 7's claims, checked: none false (E10b's sentence with a counted change, clear of its caption at 1440 and 390 Night; at 1024 the counts line under the plot and the plot inside a 768 px window; 1440 keeps the line above; every earlier claim). One correction: round 7 said the 1024 plot ends at y 700; it ends at y 710, still inside the window.

Unrecorded differences, worst first:
1. E04 tests shown (3541022, 1440): ring 1 is laid out in nine rows (r 82 to 194) whose inner rows hold one mark per sector, so each sector's marks line up radially (7 source marks on a diagonal, 4 tests in a column): the "sweep arms" CRITIQUE-2 #8 removed. E04 lays ring 1 out in three arcs (r 116, 139, 162; 21, 24 and 17 marks). **Fixed (round 8):** a segment takes the fewest of its band's rows that hold it, a run of neighbouring rows round the band's middle, before all of them; ring 1 with tests on now draws arcs (measured on 3541022 at 720: rows r 139 and 153 with 34 and 22 marks). No measured report draws fewer marks (3541022 with and without tests at 720, 558, 358; the 150 and 2,000 samples; chain), and the pinned radii are unchanged.
2. E09 (large-synthetic-2000, 1440): the ring labels are printed over marks and bars ("1 hop 16" over 7 marks, "2 hops 113" over 6, "3 hops 424" over 5 including a bar, "4 hops 761" over 2), and "8 hops 6" crowds the "pkg0 19 / 1 changed" sector label. E09 keeps every ring label in a clear north gutter. **Diagnosed, still open:** no mark lies under a ring label; the aggregate bars of the sectors next to north (pkg0, pkg1, pkg10, pkg97-99 on the 2,000-module report) run under them, since the north gutter clears marks only. Moving those bars off north within their sectors needs bytes the demo cap does not have (10 B left, ADR-0056), and belongs with E09's open ring geometry.
3. E10b with a counted change (fifty-findings): the sentence is 12 px regular in the secondary ink (E10b: 14 px, 500, ink); the change's count is "50 changed" at 12 px where E10b draws a 28 px magenta numeral (3541022's several marks do get the large count); the right column shows the "Select a module" hint though nothing can be selected (E10a lost its hint in round 2). **Fixed in part (round 8):** the sentence at body size, medium, in ink (measured 14 px, 500, ink). **Stand:** the counted change's 12 px caption (a large numeral is for several marks; a counted dot's caption sits under it, CRITIQUE-2 #7) and the hint (bytes, ADR-0056).
Also: E10e's checker pointer ("/affected/0/hops: not integer") is in PROGRESS but not in the stands table.

Not checked: E03 pinned at 1024 after the caption move, E09 with a sector open, E10b with its change drawn as marks, S02 and S03 again, the system, craft and motion boards, the drawer's motion.

Verdict: **G7: FAIL** (round 8). Items 1 and 2 are layout failures in the plot (rows and the north gutter), not styling.

## C13.1 accessibility audit (2026-12-07)

Target: WCAG 2.2 AA (PRODUCT.md "Accessibility & Inclusion"). Built from 1eee005 plus the C13.1 fixes: explorer pages written by `prscope render --html` for eight samples (prscope-3541022, large-synthetic-2000, hostile-paths, worked-example, chain, no-python-change, conditional-imports, syntax-error-hub), the site's production build under `astro preview`, and the comment Markdown rendered from the same reports. Tools: the playwright MCP server (keyboard-only runs, accessibility snapshots, scripted DOM checks, emulated media) and the chrome-devtools MCP server (Lighthouse accessibility), both on headless Chrome. No real screen reader was run (see the last table).

### Keyboard-only tasks in the explorer (1440, then 390)

| Task | Plot view | List view |
|---|---|---|
| Find the changed files | Tab reaches the plot as one stop; Home is the change; the centre's marks are named "…, changed in this pull request" | Left arrow from the default Direct tab to "Changed files 16"; rows sorted A to Z |
| Read the direct dependents | Up arrow to ring 1 ("Ring 1 hop: 29 modules"), Left and Right along it; each mark named with its hops and basis in words | Direct tab: a grid with `th scope=col` headers and `aria-sort`; one roving row stop, Up, Down, Home, End |
| Learn why a 3-hop module is listed | Up arrow three times, Right, Enter: the inspector lists each leg with its line, import and basis word; Tab goes on to Clear, Show in list, Copy path | Transitive tab, Enter on a row: the same inspector |
| Read the score's factors | "Explain the score" opens a modal dialog with focus on its heading; a table with a caption, column and row headers; Escape returns focus to the button | the same button, in the same place |
| Open the key | "Key" opens the popover; Tab reaches "Full key"; Escape closes it | the same |

Focus is visible on every stop: a 2 px solid ink ring (inset inside segmented controls), and the plot's own focus ring and tooltip on marks. Focus order follows the page: theme, view, search, filters, Show tests, Key, plot or list, side column. Escape closes what it opened. Below 1024 the inspector is a native modal drawer (G7 round 16).

### Checks

| Check | Result | Evidence |
|---|---|---|
| Accessible names on marks and controls | pass | every `role=button` mark and ring label has an `aria-label` with its path, role, hops and basis in words; icon buttons are named ("Clear the selection"); the plot is a group named by its `<title>` and described by a text summary ("…37 potentially affected modules sit on 3 rings by hops…") |
| Tables with real headers | pass | List tables: `role=grid` on a native table, `th scope=col`, `aria-sort`; the score dialog's table: caption, column and row headers |
| Status messages (4.1.3) | **fail, fixed** | the page had no live region: a search or filter changed the counts silently. Fix: one polite `role=status` region, "N modules shown", 500 ms after the last change; silent on load and on selection, whose `aria-pressed` and `aria-selected` already announce it. Playwright: empty on load and while typing "reporting", "10 modules shown" after the pause |
| Focus not obscured (2.4.11) | **fail, fixed** | at 1440, with a module selected, Tab past the Key popover's "Full key" landed on "Clear the selection", which the open popover covered entirely; at 390, Tab past the Filters popover landed on "Show tests" and "Key", both covered. Fix: a popover closes when focus leaves it for a control outside it (not for its own trigger, nor when the window loses focus). Playwright: the popover is closed when focus reaches each of those controls |
| Content on focus dismissible (1.4.13) | **fail, fixed (issue #13)** | Escape left a keyboard-focus tooltip open, and a resting pointer kept its mark's tooltip while keys moved focus. Fix: Escape dismisses it and focus stays; a key that moves focus takes the tooltip with it |
| Names read once | **fail, fixed** | the inspector read "3 hops hops from the change" (the badge's hidden unit, then the visible word); the visible word is now `aria-hidden` |
| Text contrast, both themes | pass | every visible text node of 4 samples × Day and Night × Plot and List, measured against its composited ground: lowest 6.11:1 (Night secondary ink) and 6.23:1 (Day); none under 4.5:1 |
| Contrast of the marks (1.4.11) | pass | against the darkest ring tint: Day ink 13.17, secondary ink 5.31, magenta 5.53; Night ink 8.56, secondary ink 4.98, magenta 4.90; ring rules (neutral guides) at least 3.30:1 |
| 200% zoom (a 720 px viewport) | pass | no horizontal scroll and no clipped text, on 3 samples in both views |
| Reflow at 320 px (1.4.10) | pass | no horizontal scroll; every section present (score, the List first, the Plot after it, findings, tests, limits); the List's tab strip scrolls inside itself with an edge cue; paths elide visibly and keep the full path as their name |
| Reduced motion | pass | with `prefers-reduced-motion: reduce`, no animation at load or on a pointer selection, and popovers fade only (100 ms opacity); with no preference the sounding and course line run (120 ms steps) |
| Forced colours (both schemes) | pass | the four bases keep their patterns and words (solid, dashed, dotted, hatched) in the filter chips, the Key, the List's basis chips and the plot (dashed conditional marks); the change keeps its fill, place and "changed" label; focus outlines are drawn in system colours |
| Target size (2.5.8) | pass with one item open | controls are at least 24 px or spaced; plot marks (14 to 20 px) pass by the equivalent-control exception, because each List row (36 px) selects the same module. **Open:** at 390 a ring label is 17 px tall and closer than 12 px to marks, and its emphasis has no exact equivalent control (the List's Hops column gives the same modules); recorded in issue #15 |
| Lighthouse accessibility | pass, 100 | explorer (prscope-3541022, desktop), home (mobile), docs/quick-start, demo/prscope-pr11 (desktop), 404 (snapshot mode, because a 404 status stops a navigation audit); reports in `build/a11y/lh-*/` (not committed) |

### The site

| Check | Result | Evidence |
|---|---|---|
| Headings in order | pass | 15 pages: one `h1` each, no skipped level among visible headings |
| Landmarks | pass | header, main, footer and named navs ("Site", "Docs", "Previous and next", "On this page", "Footer"); the two "Docs" navs are the desktop and phone forms, and only one is rendered at a time |
| Skip link | pass | "Skip to content" is the first focusable element on every page and points at `#main`, which exists |
| Alt text | pass | every `img` has `alt`; SVG images are named; no unnamed SVG outside a named control |
| Code blocks by keyboard | pass | every overflowing `pre` has `tabindex=0`, scrolls with the arrow keys and shows the focus ring; copy buttons are named per file ("Copy prscope-analyze.yml") |

### The comment (Markdown)

| Check | Result | Evidence |
|---|---|---|
| Reads as plain text | pass | the first line is the level and score in words ("Potential change impact: 68/100 · HIGH"), then the definition quote and a summary table; lists say "imports", "via" and "(2 hops)"; collapsed lists say how many more ("Show 19 more modules") |
| Through its headings | pass | Findings, Changed files, Directly affected, Transitively affected, Test impact (By import, By heuristic, Changed modules no test imports), Potential change impact, Import graph, Limitations; the headline is a bold line above them, not a heading |
| Basis in words | pass | every list row ends with its basis word ("confirmed", "conditional (type-checking)", "heuristic (naming)"); the Mermaid graph's dotted arrows are explained in words below it, and every edge is also listed in words |

### Not verified here

| What | Why | What would verify it |
|---|---|---|
| A real screen reader (NVDA, JAWS, VoiceOver, TalkBack) on the explorer, the site and the comment | none is installed or scriptable in this environment; the evidence is the browser's accessibility tree | a session with NVDA on Windows and VoiceOver on macOS |
| Windows High Contrast itself | only emulated (`forced-colors: active` in Chromium) | a Windows machine with a contrast theme |
| How GitHub exposes the comment's Mermaid diagram to assistive technology, and the raw Markdown in plain-text notification e-mails (escaped names such as `cli&#46;py`) | GitHub's renderer and mailer cannot be run here | a sandbox comment read with a screen reader, and a notification e-mail |
| Touch gestures on a phone | emulated viewports only; the plot is display-only on touch (ADR-0053) | a physical phone |

## C13.2 performance and reliability (2026-12-07)

### Benchmarks against the budgets

| Budget (ARCHITECTURE §9, TEST_STRATEGY §6) | Measured | Verdict | Evidence |
|---|---|---|---|
| 5,000 modules analysed in < 10 s on `ubuntu-latest` | 4.273 s end to end (analysis 3.498 s, then report, comment and explorer), median of 5; 135.0 MiB peak | pass | CI job `bench` (run 47792533565, `bench.json`); it now fails any push or pull request over 10 s; BENCHMARKS "End to end by repository size" |
| SPEC §11.16: 2,000 modules < 20 s, two byte-identical runs | | pass | `tests/integration/test_large.py` in `verify` (C8.G) |
| Install plus analysis < 30 s | about 1.8 s (install 1.5 s, analysis 0.3 s) in a 10 s analyze job; comment 29 s after the PR event | pass | sandbox PR 14, run 47803223642 (BENCHMARKS) |
| Comment ≤ 60,000 UTF-8 bytes | 59,960 B on the largest sample, lists cut with "… and N more" | pass | BENCHMARKS "Comment size"; drill below |
| Explorer usable < 1 s after load at 4× CPU | 1,384 ms on the 2,000-module cap; 417 ms (150 modules); 354 ms (PRScope's own report) | **missed on the cap**, decided in ADR-0061; issue #22 | BENCHMARKS "Explorer" |
| Memory | 102.5 MiB (Windows) and 135.0 MiB (`ubuntu-latest`) at 5,000 modules; the explorer's live heap 16.5 to 20.8 MiB over a 17.5-minute session, no detached nodes | recorded (no budget) | BENCHMARKS "Peak memory", "Explorer" |

### Reliability drills

| Drill | What happened | Result | Evidence |
|---|---|---|---|
| git missing | `prscope analyze` said "a commit id given is not a commit in --repo" (exit 2) | **fail, fixed** (e89145b): "git is not installed or not on PATH", exit 1; `analyze` still writes its incomplete report | `tests/test_cli_drills.py::test_git_missing_is_named_as_git_missing` |
| A shallow checkout | no merge-base: an incomplete report with `shallow-history`, exit 0 | pass | `tests/test_cli_changes.py::test_no_merge_base_gives_an_incomplete_report_with_a_reason` |
| A repository with no Python files | complete, "no Python source module changed", score 0 | pass | `test_cli_drills.py::test_a_repository_with_no_python_files` |
| An empty diff (base equal to head) | complete, nothing changed, score 0 | pass | `test_cli_drills.py::test_an_empty_diff_base_equal_to_head` |
| A base that is not an ancestor | unrelated histories: the report said "No merge-base was found in this clone" and the CLI advised a full fetch, which cannot help; a head that is an ancestor of the base: a complete report with no change (the merge-base is the head) | **fail, fixed** (698382b): the words name both causes (a shallow clone, or no shared history) | `test_cli_drills.py::test_unrelated_histories_name_both_causes` |
| 50,000 files | 50,000 `.py` files: 20,000 analysed, `too-many-files`, the score marked a lower bound (30, the truncation floor), analysis 18.6 s; but the limitation read "…: 1" (a count of diagnostics). 50,000 non-Python files: listed, not capped, a normal report | **fail, fixed** (3acd438): "…: 50,001 Python files found, 20,000 analysed." in the comment and the explorer | scratch drill (80 s to build, not committed); `test_markdown.py::test_the_file_cap_says_how_many_files_were_found_and_how_many_analysed`, `words.test.ts` "the file cap" |
| The API returns 500 three times | the first call and both retries fail: `publish-run` exits 1 with "publish failed: GitHub API 500", posts nothing, never prints the token | pass | `tests/publish/test_run.py::test_the_api_answering_500_three_times_fails_the_job_and_posts_nothing`; `test_publisher.py::test_persistent_5xx_gives_up_after_two_retries` |
| A comment body at the size limit | exactly 60,000 UTF-8 bytes of two-byte characters is posted; one byte more is refused before any request | pass | `test_publisher.py::test_a_body_at_the_byte_budget_is_posted_and_one_byte_more_is_not`. GitHub's own limit (65,536 characters, not in its docs) is still not verified: no sandbox comment reached it |
| Two pushes within seconds | rule decided (ADR-0060): the head is read again before every write attempt and a moved head writes nothing; no write waits over 10 s. Before: an older run past its checks could overwrite the newer comment | **fail, fixed** (c56619e); sandbox: two pushes 3 s apart on PR 16, the first analyze cancelled by the concurrency group, one comment naming the newest head `d54f10b` | `test_run.py::test_a_push_during_the_publish_run_means_no_write`, `test_publisher.py::test_the_head_is_checked_again_before_a_retried_write`; `build/sandbox-c13/drills.json` (not committed) |
| The analyze job cancelled midway | sandbox PR 16: the cancel landed after both uploads (the analysis takes 0.3 s), so the run was `cancelled` with a valid report; publish posted nothing. No partial artifact was published, but an older head's comment would have stayed on show | **fail, fixed** (8b7c3ca): such a run gets the trusted "No analysis is available for head" notice, never its report. A cancel before the upload leaves no artifact and already got the notice | analyze run 47803878856, publish run 47803932182 (gh api); `test_run.py::test_the_conclusion_rule` |

### Not verified here

| What | Why | What would verify it |
|---|---|---|
| The explorer on a mid-range laptop | only 4× throttling on a desktop processor was measured (ADR-0061) | a laptop measurement |
| A cancel landing during an artifact upload | the analysis took 0.3 s; the drill's cancel landed after both uploads. GitHub finalises an artifact only when its upload completes (not checked in GitHub's docs) | a sandbox run with a slower analysis, cancelled mid-upload |
| git's own peak memory | Linux reports a forked child's peak from the parent's pages (C13.2c) | sampling git's RSS from /proc while it runs |
| GitHub's comment size limit (65,536) | not documented; no comment reached it | a sandbox comment at and above it |

## SPEC §11 test cases

Checked clause by clause in C13.4 (2026-12-08). Fixtures are Python data in `tests/support/catalogue.py`, built as git objects (A33); goldens are compared byte for byte by `tests/test_goldens.py`. "As amended" names the amendment that changed the clause. Every test named passes in `python tools/dev.py verify` (2102 passed, 2 skipped).

| # | Case | Fixture | Tests | Status |
|---|---|---|---|---|
| 1 | One file importing another | `pair` | `tests/integration/test_blast_fixtures.py` (`pair`), golden `pair` | pass |
| 2 | Multiple direct dependents, sorted by path | `chain`, `fan-in` | `test_blast_fixtures.py` (`chain`), `tests/integration/test_gate_g4.py::test_spec_f3_example`, goldens `chain`, `fan-in` | pass |
| 3 | Multi-level chain d → c → b → a with shortest paths | built in the test | `tests/unit/analysis/test_blast_radius.py::test_spec_case_3_four_level_chain_with_its_shortest_paths` (C13.4), `::test_long_chain_does_not_recurse`, `test_gate_g4.py::test_traversal_equals_the_relaxation_oracle` | pass |
| 4 | Circular imports: terminates, reports b and c, excludes a | `cycle` | `test_gate_g4.py::test_the_cycle_fixture_terminates`, `::test_no_changed_file_is_ever_listed_as_affected`, `test_blast_radius.py::test_cycle_through_the_origin_terminates_and_never_lists_the_origin`, golden `cycle` | pass |
| 5 | Relative imports; beyond the top-level package unresolved, no crash | `relative` | `tests/integration/test_resolution_fixtures.py` (`relative`), `tests/integration/test_gate_g3.py` (e05, e06, e09), `tests/test_cli_graph.py::test_explain_relative_and_unresolved_imports` | pass |
| 6 | Absolute imports, submodule, attribute, aliases, parent `__init__` edges | `absolute` | `test_resolution_fixtures.py` (`absolute`), `test_gate_g3.py` (e01–e04) | pass |
| 7 | External and stdlib imports: no edge, classified | `external-lookalike` | `test_resolution_fixtures.py` (`external-lookalike`), `test_gate_g3.py` (e11) | pass |
| 8 | Missing module: unresolved internal, no edge, listed under limitations | `missing-module` | `test_resolution_fixtures.py` (`missing-module`), `test_gate_g3.py` (e13), `tests/unit/reporting/test_markdown.py::test_unresolved_internal_imports_are_listed_under_limitations` (C13.4) | pass |
| 9 | Deleted module: importer direct through a ghost, counted in the score | `deleted-module` | `tests/integration/test_removed_modules.py`, `test_gate_g3.py` (e20), `tests/integration/test_changeset_fixtures.py::test_the_score_from_git`, golden `deleted-module` | pass, as amended: A31 replaces `deleted_or_renamed` with change breadth, the `import-no-longer-resolves` flag and its floor |
| 10 | Renamed module: `renamed` with old and new paths, both importers | `renamed-module`, `renamed-module-updated` | `test_removed_modules.py`, `tests/integration/test_gate_g1.py::test_every_fixture_matches_an_independent_computation`, golden `renamed-module` | pass, as amended (A35): the updated importer is a changed file, so it is listed under changed files, never as affected |
| 11 | Multiple changed files: union, minimum distances, changed files not affected | `multi-change` | `test_blast_radius.py::test_two_origins_union_without_duplicates_and_the_nearest_origin_wins`, `test_gate_g4.py::test_no_changed_file_is_ever_listed_as_affected`, golden `multi-change` | pass |
| 12 | Syntax error and NUL bytes listed; the rest completes | `syntax-error` | `tests/unit/analysis/test_parser.py`, `tests/integration/test_parse_stage.py::test_one_syntax_error_leaves_every_other_outcome_intact`, `test_markdown.py::test_unparsable_files_are_listed_under_limitations` (C13.4) | pass, as amended (A35): the comment gives a count per diagnostic; the paths are in report.json and the explorer |
| 13 | Package `__init__.py`: package edges, init change, relative base | `init-packages` and variants, `relative` | `test_gate_g3.py` (e04, e07, e18, e19), `test_changeset_fixtures.py::test_raw_factors_of_an_init_change_from_git`, `tests/unit/analysis/test_risk.py` (R7, R8) | pass, as amended: A5/ADR-0016 replace `package_init_changed` with the `init-changed` finding and two flags |
| 14 | Namespace packages | `namespace-packages` | `test_gate_g3.py` (e10), `tests/integration/test_index_fixtures.py` | pass |
| 15 | Tests importing changed modules; labels; never "covers" or "exercises" | `tests-importing`, `fan-in` | `test_changeset_fixtures.py::test_import_confirmed_test_impact_from_git`, `test_markdown.py::test_test_relations_render_their_labels` (C13.4), `tests/integration/test_gate_g5.py::test_rendered_outputs_never_say_covers_or_exercises` (C13.4) | pass, as amended (A35): the labels read "imports …" and "its file name matches …; no import found" |
| 16 | 2,000 modules within budget, byte-identical | `large_synthetic(2000)` | `tests/integration/test_large.py::test_two_thousand_modules_in_budget_and_byte_identical` | pass (under 20 s on every CI leg) |
| — | Risk algorithm in isolation | hand-built inputs | `tests/unit/analysis/test_score.py` (band edges 29/30, 59/60, custom weights, clamping, `test_structural_flags_at_zero_below_at_and_above_the_cap`, `test_transitive_reach_at_zero_below_at_and_above_its_saturation`, C13.4), `tests/property/test_score.py`, `test_risk.py` (R0–R8b), `tests/unit/test_config.py` (invalid values fall back per key, ADR-0010) | pass, as amended: A31 recomputes the §2 example to 33 (R0); 43 is the DATA_MODEL §11 cross-check |
| — | No affected modules | `hostile-paths` (eight changed leaves) | golden `hostile-paths` ("None found." for both lists), `test_markdown.py::test_every_fixture_renders_with_its_limitations_and_statement`, `::test_zero_affected_and_zero_tests_read_plainly` | pass |
| — | No Python changes | `no-python-change` | `test_markdown.py::test_no_python_change_skips_the_impact_lists`, golden `no-python-change` | pass |
| — | Escaping of ``we`ird\|<b>@user.py`` | `hostile-paths` | `test_markdown.py::test_hostile_paths_cannot_form_markup`, `tests/unit/reporting/test_escape.py`, golden `hostile-paths` | pass |
| — | Publishing against a fake HTTP layer | fake API | `tests/publish/test_publisher.py` (create, edit, pagination, other authors, 403), `tests/test_cli_publish.py` | pass, as amended (A9): the job summary is always written by analyze, not a 403 fallback |
| — | Security regression scan | this repository | `tests/tools/test_check_static_only.py` | pass |

## SPEC §5 and §9 coverage

Checked bullet by bullet in C13.4 (2026-12-08) against the code and SPEC_AMENDMENTS. "Changed" names the amendment or ADR that replaced the bullet. Module paths are under `src/prscope/`; tests under `tests/`.

| Bullet | Implemented | Tested | Status |
|---|---|---|---|
| **F1** merge-base diff, `-z`, renames at 50%, argument lists | `git/changes.py` (`changed_files`, `parse_raw`, `_diff_args`), `git/runner.py` | `unit/git/test_changes.py`, `integration/test_gate_g1.py` | done; changed by A1/ADR-0003 (explicit merge-base) |
| F1 status map, type changes, other statuses | `git/changes.py` (`_KIND`), `model/changes.py` | `test_changes.py::test_every_change_kind_maps_exactly`, `::test_a_py_file_turned_symlink_is_type_changed_and_skipped` | changed by A30 (own kind) and ADR-0002 (`ignored-status` diagnostic) |
| F1 Python filter; `.py`→`.txt` deleted, `.txt`→`.py` added | `model/changes.py::is_python_change`, `analysis/changeset.py::origins` | `test_changes_and_diagnostics.py::test_python_filter_follows_spec_f1`, `unit/analysis/test_changeset.py::test_origins_by_change_kind`, `::test_a_text_file_renamed_to_python_is_an_added_origin` (C13.4) | done |
| F1 changed files matching `exclude` dropped | not implemented: excluded files leave the index and the graph, but a changed excluded file is still listed and counted | none | **gap**, issue #20 |
| F1 binary counts; no-Python report | `git/changes.py` (`numstat-unknown`), `reporting/markdown.py` | `test_changes.py`, `unit/reporting/test_markdown.py::test_no_python_change_skips_the_impact_lists` | changed by ADR-0002 (unknown, not 0) and A31 (score 0 with its statement) |
| **F2** bytes, PEP 263, `ast.parse`; every import form; relative anchors | `analysis/parser.py`, `analysis/imports.py` (iterative walk), `analysis/resolver.py` | `unit/analysis/test_parser.py`, `test_imports.py::test_spec_f2_forms`, `test_resolver.py` (IR rows) | done; conditional imports changed by A4/ADR-0006 (basis) |
| F2 nodes, internal edges, stdlib, external, unresolved internal, `shadows-stdlib` | `analysis/graph.py`, `analysis/resolver.py` | `unit/analysis/test_graph.py`, `test_resolver.py`, `integration/test_gate_g3.py` | done (A28 for open namespaces) |
| F2 exclusions, symlinks, size cap | `analysis/roots.py`, `git/snapshot.py`, `analysis/parser.py` | `test_roots.py`, `unit/git/test_snapshot.py`, `integration/test_parse_stage.py` | done (A18, A24) |
| **F3** reverse multi-source BFS, ghosts, cycles, changed files never affected, distances, one path | `analysis/blast_radius.py`, `analysis/changeset.py` | `unit/analysis/test_blast_radius.py`, `integration/test_gate_g4.py`, `property/test_traversal.py` | done; ties changed by ADR-0006 (stronger basis first); package-init and type-only dependents by A5 |
| **F4** test patterns and `conftest.py`; import relations | `analysis/classify.py`, `analysis/test_impact.py` | `test_classify.py`, `test_test_impact.py`, `integration/test_changeset_fixtures.py` | done; `tests.py` added by A34 |
| F4 name matches, the untested list, conftest scope, wording | `analysis/test_impact.py`, `reporting/markdown.py` (`RELATED_MEANS`) | `test_related_tests.py`, `integration/test_gate_g5.py` | changed by ADR-0008, A12 and A35 (changed modules only; labels) |
| **F5** deterministic additive score, configurable weights, statement, levels | `analysis/risk.py`, `config.py`, `reporting/risk.py` | `unit/analysis/test_score.py`, `test_risk.py`, `unit/test_config.py`, `unit/reporting/test_risk_text.py` | changed by A31/ADR-0009/ADR-0016 (structural factors; the §2 example is 33) and A15 (statement) |
| **F6** marker, sections, escaping, `<details>`, byte budget, footer, goldens | `reporting/markdown.py`, `reporting/escape.py` | `test_markdown.py`, `test_escape.py`, `test_goldens.py` | done; budget in bytes by A14; Limitations give counts per diagnostic (A35) |
| **§9** module index, roots, longest-root own name, absolute and relative resolution | `analysis/roots.py`, `analysis/resolver.py` | `test_roots.py`, `test_resolver.py`, `test_gate_g3.py` (E1–E23) | done; ambiguity changed by A26, default roots by A32, projects by A29 |
| §9 the report states the unsupported forms | `reporting/limitations.py` (C13.4) | `tools/test_limitations.py`, goldens | done (C13.4a) |
| §9 cycles, deleted and renamed modules, dropped imports | `analysis/blast_radius.py`, `analysis/findings.py` | `test_blast_radius.py`, `integration/test_removed_modules.py` | done; changed by A6/ADR-0007 (`import-no-longer-resolves`, `import-dropped-in-change`) |
| §9 monorepos: 5,000 files under 60 s | `tools/bench.py`, CI `bench` | `integration/test_large.py`; BENCHMARKS (4.273 s) | done |
| §9 monorepos: README says explicit `source_roots` are needed | — | — | **open**: README rewrite is C13.5 |
| §9 dynamic imports: detected, literal ones resolved conditionally, named in Limitations | `analysis/dynamic.py`, `analysis/imports.py` | `test_dynamic.py`, `test_changeset.py::test_dynamic_imports_in_a_changed_file` | changed by A27 (literal targets get conditional edges) and A35 (counts) |

**Repo graph, C13.4.** Purposes re-read; four stale ones rewritten (`pipeline.py`, `model/report.py`, `README.md`, the parked Impeccable hooks). `graph-check` OK, 1,364 files. 203 files have no modelled incoming reference, and each is accounted for:
- entry points: `__main__.py`, `py.typed`, `tools/*.py` run by `dev.py` or by hand, Vite, Astro and Svelte configs, Astro pages, the lab;
- data read by glob or convention: `web/samples/*.json` through `lab/main.ts` and `layout.test.ts`, fonts through `fonts.css` and `tools/subset_fonts.py`, the site's content pages and demo films, snapshot files;
- design and decision records: `design/`, `docs/design/`, `PREMORTEM.md`, `DESIGN.md`, `PRODUCT.md`;
- type stubs (`web/scripts/jsdom.d.ts`, through `tsconfig.json`'s `scripts` include).

None was deleted. The differential self-check (`tests/integration/test_self_graph.py`) passes.

## G8 evidence: final acceptance (2026-12-08)

Release candidate: **a743b73** (`chunk/C13-release`, PR 21). Every check below was re-run today; none is quoted from an earlier gate.

| # | Check | Evidence (today) | Result |
|---|---|---|---|
| 1 | `verify` on a fresh clone | A fresh `git clone` of the public repository into the system temp directory, then `uv sync --locked`, `npm ci --prefix web --ignore-scripts` and `python tools/dev.py verify` on Windows: "verify OK: 9 steps" (pytest 2122 passed, 2 skipped; web 2333 tests passed; explorer-browser OK). CI run 47920525199 at a743b73: verify on ubuntu-latest and windows-latest, each with Python 3.11 and 3.15, pass; web, bench and the dogfood analyze pass | pass |
| 2 | Gates G0–G7 PASS in this report | G0 to G6: PASS. **G7: not passed; skipped by the maintainer's decision** (2026-12-07, "G7 re-run, round 17, and the gate skipped"); issue #16 lists what a pass needs | **fail** |
| 2a | Their key checks today | Tripwire: `test_gate_g2.py::test_tripwire_code_is_never_imported_or_run`, 1 passed. Differential self-check: `test_self_graph.py::test_prscope_agrees_with_the_repo_graph_on_this_repository`, 1 passed. Traversal oracles: `test_gate_g4.py::test_traversal_equals_the_relaxation_oracle` and `tests/property/test_traversal.py`, both pass. Score properties: `tests/property/test_score.py`, 6 passed. Reports byte-identical across runs and hash seeds: `test_gate_g5.py::test_every_fixture_gives_byte_identical_reports_across_runs_and_hash_seeds`, 1 passed. All of `test_gate_g1`–`g5`, `test_self_graph`, both property files and `test_large`: 334 passed. Forged-artifact drill: sandbox PR 34 (below). Byte-identical re-run: sandbox PR 27 (below). Design fidelity: `python tools/dev.py shots`, "shots OK: 270 shots, smoke 19 samples on 114 pages, contract {"reduce":"pass","no-preference":"pass"}"; the visual review itself is G7's, not passed | pass (G7's review: not passed) |
| 3 | SPEC §14, all fourteen | Table "SPEC §14 at G8" below | pass |
| 4 | The four invariants | Below | pass |
| 5 | Final sandbox run at a743b73 | `tools/sandbox.py --cases abcdefghi`: cases a–i on PRs 27–33 (h is a second push to 27, i a re-run of 30), every publish decision "report: every check holds". Read back through the API: exactly one comment by `github-actions[bot]` on each PR, naming the PR's current head; its score and summary row equal the run's report.json; the explorer artifact embeds that same report.json, opens in Chrome with 0 console errors and 0 requests off the file, and shows the same score and head. Per PR (head, score, direct, transitive, related tests): 27 7c33f34 37 3 3 4; 28 653d099 30 1 0 0; 29 ec5c9cc 15 0 0 0; 30 5cb3a2e 0 0 0 0; 31 1c6e6b8 42 3 3 4; 32 4db92b9 7 0 0 0; 33 e9ffd22 41 3 3 4 | pass |
| 5a | Forged artifact | PR 34 replaced the analyze workflow (same name and path) with a job uploading Markdown with a mention, a link and a heading as `prscope-report-1`. Publish run 47926256585: `Actions: read`, `PullRequests: write`, no checkout, "no-analysis-notice: no valid artifact", "comment created". The comment is the trusted "No analysis is available for head `278e922`" notice; none of the forged text is in it | pass |
| 5b | Byte-identical re-run | PR 27's analyze run 47925376697 re-run (attempt 2): `prscope-report-1` and `prscope-report-2` both SHA-256 `89431f78…695225`; publish run 47926235468 edited the same comment | pass |
| 5c | One workflow file | PR 35's head holds only `examples/simple/prscope.yml`, its analyze action pinned to a743b73; the fork-safe pair is deleted in that head. Only the workflow `PRScope` ran (run 47930712966, `Contents: read, Metadata: read, PullRequests: write`), and it logged "comment created (id 7497665012)": 37/100 Medium for head 07ce0f2, by `github-actions[bot]` | pass |
| 6 | PRScope's comment on PR 21 | Comment 7477988513 by `github-actions[bot]` is the protected-paths notice for head a743b73: the PR changes `.github/` (release.yml, the issue template), which is always protected (ADR-0062), so that notice is the correct output. The dogfood run 47920525289's report.json for 1eee005..a743b73 equals a local `prscope analyze` of the same commits in every count (35 changed Python and 95 other files, 35 direct, 0 transitive, 56 related tests, 167 modules), score 77 High, and the same affected and test paths | pass |
| 7 | No open high or medium finding | Security review: no high or medium finding open; four residuals (#23–#26) carry no severity and are mitigated as SECURITY_REVIEW §2 says. Accessibility: one AA item open, target size 2.5.8 for ring labels at 390 (issue #15). CRITIQUE-2: mediums #27 (docs disclosures at 390), #28 ("Reading the report" without the plot or comment), #29 (home without the real score) and #32 (the film's generic browser mock) were deferred "for C13" and are not done; #30 and #31 stand on the handoff's own design (HANDOFF §7 item 8 keeps the codes) | **fail** |
| 8 | "Not verified" complete and honest | The table "Not verified" was completed today with the C13.1, C13.2, C13.3, C13.5, C13.6 and G7 items; the real-fork test is in it | pass |
| 9 | No secret or personal detail | 363 commits (`git rev-list --all`), every patch, searched for GitHub, OpenAI and AWS tokens, private keys and Slack tokens: 0 matches; for Windows, macOS and Linux home paths, the local user name and the user's private e-mail domain: 0 matches. Authors: only the owner's GitHub noreply address and GitHub's. `secret_scanning` and push protection enabled; `GET /secret-scanning/alerts`: 0 | pass |
| 10 | Others' issues and pull requests | `GET /issues?state=all` and every issue comment: no issue, pull request or comment by anyone but the owner and `github-actions[bot]`, ever. Issue #13 was fixed in 260f7c8 (C13.1) and closed today with that reference | pass |

### SPEC §14 at G8

| # | Criterion | Evidence (today) |
|---|---|---|
| 1 | Installable with one workflow file and a pinned version | `uv tool install git+https://github.com/asparagusD/PRScope@17f49f9…` then analyze in a fresh clone (C13.5b, run today); the 0.1.0 wheel installed with `pip --no-index` into a clean venv runs --version, analyze and validate (`python tools/dev.py package`); one workflow file: row 5c |
| 2 | Runs on opened, synchronize, reopened | all four examples carry `types: [opened, synchronize, reopened]`; sandbox opened (PRs 27–35), synchronize (case h on PR 27) |
| 3 | Detects changed Python files | cases a (modified), b (deleted), c (renamed), d (docs only: 0 changed Python, score 0), f (added); `test_gate_g1.py` in the 334 |
| 4 | Parses internal imports with `ast` | `test_gate_g2.py`, `test_gate_g3.py` in the 334; static-only scan "64 files, 0 offenders" in verify |
| 5 | Builds the directed graph | `test_self_graph.py` and `test_gate_g3.py`, pass |
| 6 | Direct and transitive dependents, the auth.py example exactly | `test_gate_g4.py` (`test_spec_f3_example`, the relaxation oracle), pass; case a: 3 direct, 3 transitive, matching the fixture |
| 7 | Related tests by documented heuristics, never "covers" | `test_gate_g5.py` (including `test_rendered_outputs_never_say_covers_or_exercises`), pass; every sandbox comment carries "It does not mean these tests exercise the changed code" |
| 8 | Deterministic, explainable, configurable score | `tests/property/test_score.py` 6 passed; byte-identical reports (row 2a, row 5b); case g changes `[tool.prscope]` weights; each comment's factor table and "Why each factor scored" list |
| 9 | Readable Markdown report | the golden comments in `tests/test_goldens.py` (verify); collapsed `<details>` in the large-synthetic golden; the sandbox comments' sections |
| 10 | One comment, updated | rows 5 and 5b: one bot comment per PR, edited on case h's push and on the re-run |
| 11 | Edge cases without crashing | case b (deleted, still imported), c (renamed), e (syntax error), f (hostile path); the SPEC §11 tests in verify |
| 12 | Never executes repository code | tripwire (row 2a); static-only scan; publish logs show no checkout; analyze runs `python -I` from `$RUNNER_TEMP` |
| 13 | Tests cover the main analysis, all sixteen SPEC §11 cases | 2122 tests pass; "SPEC §11 test cases" table (C13.4) |
| 14 | No paid service or backend | `dependencies = []` and no Requires-Dist in the wheel (`tools/wheel_check.py`); the network only in `github/` (graph-check rules); the sandbox ran on GitHub-hosted runners with the workflow token |

### The four invariants

- **Static only.** The tripwire fixture's code was never imported or run, the AST scan finds no forbidden call in `src/` (64 files, 0 offenders), and the forged-artifact and sandbox runs show analyze reading git objects with `python -I` from `$RUNNER_TEMP`.
- **Honest impact.** Every test entry in every fixture's comment ends with its basis and the untested list follows the "related" sentence (`test_every_test_entry_shows_its_relation_and_basis`, now live since C13.5a), no output says "covers" or "exercises", and every sandbox comment prints its limitations.
- **Determinism.** Byte-identical reports across runs and hash seeds on every fixture, and across two GitHub runs of the same commits (PR 27, `89431f78…`).
- **Least privilege.** Every analyze run today logged `Contents: read, Metadata: read`, every publish run `Actions: read, PullRequests: write` with no checkout, and the forged artifact reached the pull request only as the trusted notice.

Verdict: **G8: FAIL**:
- **G7 is not passed.** The maintainer skipped it on 2026-12-07. A pass needs an independent explorer review of one commit, Firefox and WebKit, a real touch device and the sweeps as a repository check (issue #16).
- **Medium design findings are still open:**
  - CRITIQUE-2 #27, #28, #29 and #32, deferred to C13 and not done;
  - the 2.5.8 target-size item at 390 (issue #15).

Everything else holds.

**The gate (2026-12-08).** After the FAIL above, the maintainer decided to skip G8 and track what is open as issues, as for G7. G8 is recorded as **not passed**, not as a pass:
- #16 what a G7 pass still needs;
- #15 the explorer below 1024 px, including the 2.5.8 target-size item at 390;
- #27 docs at 390: three disclosures before the first sentence (CRITIQUE-2 #27);
- #28 "Reading the report" without the plot or the comment (CRITIQUE-2 #28);
- #29 the home page without the real score (CRITIQUE-2 #29);
- #30 the film's generic browser mock (CRITIQUE-2 #32).

Verdict: **G8: not passed; skipped by decision.**

## SPEC §14 acceptance criteria

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Installable in a Python repository | A13/ADR-0012: composite actions pinned by full SHA from this Git repository, PRScope installed from the action's own source. One workflow file: sandbox PR 12 (`examples/simple/prscope.yml`, the only workflow run, comment 7399968102). Fork-safe pair: PRs 1–11 | pass |
| 2 | Runs automatically on pull requests | `types: [opened, synchronize, reopened]` in both examples. opened: PRs 1–12; synchronize: PR 1 (case h) and PR 8; reopened: PR 2 (run 47258491327) | pass |
| 3 | Detects changed Python files | G1 (`tests/integration/test_gate_g1.py`); sandbox: modified (PR 1), deleted (2), renamed (3), added (6), no Python change (4: "no Python source module changed"); golden `no-python-change` | pass |
| 4 | Parses internal imports | G2 and G3 (`test_gate_g2.py`, `test_gate_g3.py` E1–E23): `ast` only; absolute and relative; internal, standard library and external | pass |
| 5 | Builds the graph | G3; `tests/integration/test_self_graph.py` agrees with the independent repo graph | pass |
| 6 | Finds direct and transitive dependents | G4: `test_gate_g4.py::test_spec_f3_example` (the auth.py example exactly), the 5,000-node cycle; changed files never listed; sandbox PR 1 | pass |
| 7 | Finds related tests by documented heuristics | G5 (`test_gate_g5.py`, `test_test_impact.py`, `test_related_tests.py`); every comment says "It does not mean these tests exercise the changed code" | pass |
| 8 | Deterministic, explainable score | G5 items 1–4, `explain-risk` goldens; configurable weights (`test_config_fixtures.py`); every comment's factor table; byte-identical artifacts on re-run (G6 item 7), `test_large.py` | pass |
| 9 | Readable Markdown report | goldens for every fixture (`tests/test_goldens.py`): summary, changed files, directly and transitively affected, test impact, impact factors, limitations; `<details>` for large lists (`tests/golden/large-synthetic/comment.md`) | pass |
| 10 | Publishes or updates one comment | sandbox: one marker comment per PR, edits on synchronize, re-run and reopen, user marker comment untouched (G6 items 1, 4); `tests/publish/test_publisher.py` | pass |
| 11 | Handles deleted files and basic resolution edge cases | SPEC §11 cases 5, 8–10, 12–14 (table above); sandbox PRs 2, 3, 5 (syntax error reported, dependents still listed) | pass |
| 12 | Never executes repository code | G2 tripwire (`test_gate_g2.py`), static-only scan (62 files, 0 offenders); in the workflows PRScope runs as `python -I` from `$RUNNER_TEMP`, and no publish run checks anything out (G6 item 2) | pass |
| 13 | Automated tests cover the main analysis | all sixteen SPEC §11 cases (table above, case 16 by `test_large.py` since 5377927); 1922 tests pass | pass |
| 14 | Works without paid services or an external backend | `dependencies = []` (`tests/test_package.py`); network only in `github/` (repo-graph forbidden-edge rules, the no-network test guard in `tests/conftest.py`); the sandbox ran on GitHub-hosted runners with the workflow token only | pass |

## Not verified

| What | Why it could not be verified | What would verify it |
|---|---|---|
| Whether `python -I` processes a venv `.pth` file | not run yet | done (C8.5): `tests/test_install.py::test_isolated_mode_imports_prscope_through_a_venv_pth`, run in every verify |
| Whether `GET /pulls/{n}` and `/pulls/{n}/files` need Contents read | the REST pages do not state it | done (C8.6): not needed; publish ran with `actions: read, pull-requests: write` only and published in all 9 sandbox cases (private repository; a public one not run) |
| GitHub's comment body limit (65,536) and its unit | not in GitHub's docs; the C8.6 sandbox comments were all under 5 KB | a sandbox case with a report at and above the budget |
| The exact `workflow_run.path` format | not documented in the pages read | done (C8.6): the runs API gives `.github/workflows/prscope-analyze.yml` |
| Whether a run's artifact list mixes attempts | not documented | done (C8.G): a re-run replaces the run's artifacts; only `prscope-report-2` was listed after PR 4's re-run, and publish used it |
| Fork pull requests end to end (G6) | no second GitHub owner; the user declined one (2026-12-04) | a fork of prscope-sandbox under another account, PR a from it |
| Whether Vite builds are byte-reproducible across operating systems | not tested | C10.8, a two-OS build comparison |
| Whether GSAP's licence permits redistribution | the licence text is silent | not needed while GSAP stays in the site only (ADR-0013) |
| Django's default `tests.py` layout | checked in C7.0 (context7 `/django/django`: startapp creates `tests.py`; discovery pattern `test*.py`) | done: ADR-0025 |
| Whether `actions/checkout` needs `fetch-depth: 0` for the merge-base | asserted by SPEC §4 only; not measured in C8.6 (the sandbox history is 1–3 commits) | a sandbox run with `fetch-depth: 1` on a longer history (pre-mortem 6) |
| The runner's `safe.directory` retry after "dubious ownership" | cannot be reproduced on the development machine | a container job, or a repository owned by another user (ADR-0018) |
| Whether killing Git for Windows' `cmd\git.exe` launcher leaves the real git running | the development machine resolves `mingw64\bin\git.exe` first | a run with only `cmd` on PATH (ADR-0019) |
| A real screen reader, Windows High Contrast itself, touch on a phone, GitHub's Mermaid to assistive technology | listed with reasons under "C13.1 accessibility audit", "Not verified here" | as listed there |
| The explorer on a mid-range laptop, a cancel during an upload, git's peak memory, GitHub's comment size limit | listed with reasons under "C13.2 performance and reliability", "Not verified here" | as listed there |
| The compare API's permission, concurrency-group limits, `escape.plain`'s mention claim, the job summary on the run page, the 100,000-entry tree | listed in docs/SECURITY_REVIEW.md §1 (T15) and §5 | as listed there |
| The G7 visual review's remaining evidence: an independent explorer review of one commit, Firefox and WebKit, a real touch device, the sweeps as a repository check | no second browser engine or touch device here; the gate was skipped by the maintainer (2026-12-07) | issue #16 |
| The comment page as a signed-in reader sees it: GitHub drawing the Mermaid graph inside `<details open>` | the sandbox is private and no browser here is signed in to GitHub; `body_html` only marks the block (C13.5) | the sandbox PR opened in a signed-in browser |
| `release.yml` end to end: a release from a tag, its assets, and the major tag moved | no tag exists before C13.7; that `contents: write` covers creating a release and a ref is from a summary of GitHub's permissions table, not a verbatim read (ADR-0066) | the v0.1.0 tag (C13.7) |
| `actions/download-artifact` v8 reading an artifact written by `upload-artifact` v7 | not run before the first release | the v0.1.0 release run |
