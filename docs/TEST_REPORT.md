# Test report

Status values: `pass`, `fail`, `not run`, `not verified`. Evidence is a command with its real output, a CI run link, a screenshot path or MCP evidence; never an assertion without one.

## Gates

| Gate | Chunk | Verdict | Evidence |
|---|---|---|---|
| G0 | C1.G | **pass** | see "G0 evidence" below |
| G1 | C3.G | **pass** | see "G1 evidence" below; CI run 47134061841 |
| G2 | C4.G | not run | |
| G3 | C5.G | not run | |
| G4 | C6.G | not run | |
| G5 | C7.G | not run | |
| G6 | C8.G | not run | |
| G7 | C12.G | not run | |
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

## SPEC §11 test cases

| # | Case | Test file | Status |
|---|---|---|---|
| 1 | One file importing another | | not run |
| 2 | Multiple direct dependents | | not run |
| 3 | Multi-level chains | | not run |
| 4 | Circular imports | | not run |
| 5 | Relative imports | | not run |
| 6 | Absolute imports | | not run |
| 7 | External package imports | | not run |
| 8 | Missing modules | | not run |
| 9 | Deleted modules | | not run |
| 10 | Renamed modules | | not run |
| 11 | Multiple changed files | | not run |
| 12 | Files with syntax errors | | not run |
| 13 | Packages containing `__init__.py` | | not run |
| 14 | Namespace packages | | not run |
| 15 | Test files importing modified modules | | not run |
| 16 | Large dependency graphs | | not run |
| — | Risk algorithm in isolation | | not run |
| — | Report with no affected modules | | not run |

## SPEC §14 acceptance criteria

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Installable in a Python repository | | not run |
| 2 | Runs automatically on pull requests | | not run |
| 3 | Detects changed Python files | | not run |
| 4 | Parses internal imports | | not run |
| 5 | Builds the graph | | not run |
| 6 | Finds direct and transitive dependents | | not run |
| 7 | Finds related tests by documented heuristics | | not run |
| 8 | Deterministic, explainable score | | not run |
| 9 | Readable Markdown report | | not run |
| 10 | Publishes or updates one comment | | not run |
| 11 | Handles deleted files and basic resolution edge cases | | not run |
| 12 | Never executes repository code | | not run |
| 13 | Automated tests cover the main analysis | | not run |
| 14 | Works without paid services or an external backend | | not run |

## Not verified

| What | Why it could not be verified | What would verify it |
|---|---|---|
| Whether `python -I` processes a venv `.pth` file | not run yet | C8.5 spike: create the venv, run `python -I -c "import prscope"` (ADR-0012) |
| Whether `GET /pulls/{n}` and `/pulls/{n}/files` need Contents read | the REST pages do not state it | C8.6, a public sandbox run with the ADR-0012 permissions |
| GitHub's comment body limit (65,536) and its unit | not in GitHub's docs | C8.6: post at and above the budget in the sandbox |
| The exact `workflow_run.path` format | not documented in the pages read | C8.6: record the real payload values (ADR-0017) |
| Whether a run's artifact list mixes attempts | not documented | C8.6, a re-run case |
| Whether Vite builds are byte-reproducible across operating systems | not tested | C10.8, a two-OS build comparison |
| Whether GSAP's licence permits redistribution | the licence text is silent | not needed while GSAP stays in the site only (ADR-0013) |
| Django's default `tests.py` layout | not read | Django docs before C7.1 (ADR-0008) |
| Whether `actions/checkout` needs `fetch-depth: 0` for the merge-base | asserted by SPEC §4 only | C8.6 fetch measurement (pre-mortem 6) |
| The runner's `safe.directory` retry after "dubious ownership" | cannot be reproduced on the development machine | a container job, or a repository owned by another user (ADR-0018) |
| Whether killing Git for Windows' `cmd\git.exe` launcher leaves the real git running | the development machine resolves `mingw64\bin\git.exe` first | a run with only `cmd` on PATH (ADR-0019) |
