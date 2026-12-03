# Test report

Status values: `pass`, `fail`, `not run`, `not verified`. Evidence is a command with its real output, a CI run link, a screenshot path or MCP evidence; never an assertion without one.

## Gates

| Gate | Chunk | Verdict | Evidence |
|---|---|---|---|
| G0 | C1.G | **pass** | see "G0 evidence" below |
| G1 | C3.G | not run | |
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
