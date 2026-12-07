# PRScope 0.1.0: final report

The state of PRScope at v0.1.0 (2026-12-08). This page has:
- what was built against the specification;
- whether each design decision held;
- planned and actual time, and what was cut;
- the numbers a user would care about;
- what is not verified;
- what should come next.

The evidence behind every line is in [TEST_REPORT.md](TEST_REPORT.md), [PROGRESS.md](PROGRESS.md), [BENCHMARKS.md](BENCHMARKS.md), [SECURITY_REVIEW.md](SECURITY_REVIEW.md) and the ADRs.

**Release gates.** G0 to G6 passed. **G7 (fidelity to the design handoff) and G8 (final acceptance) did not pass.** The maintainer decided to skip both and track what is open as issues:
- #15: the explorer below 1024 px, including the 2.5.8 target-size item at 390;
- #16: what a G7 pass still needs;
- #27 to #30: four medium findings from the second design critique.

G8's other checks all held on the release candidate (TEST_REPORT, "G8 evidence: final acceptance"). v0.1.0 is released with these issues named.

## 1. What was built, against the specification

The specification is [SPEC.md](SPEC.md) §1–§7 and §9–§14, as amended by [SPEC_AMENDMENTS.md](SPEC_AMENDMENTS.md) (A1 to A36).

| SPEC part | Built | Changed by amendment |
|---|---|---|
| F1 change detection | merge-base…head from git objects, renames at 50 %, type changes, symlinks and submodules skipped, NUL-separated parsing | A3, A18, A30 |
| F2 import parsing | `ast` only, with size, depth and import limits; context basis (try, TYPE_CHECKING, function, lazy) | A4–A6, ADR-0021, ADR-0024 |
| F3 graph and blast radius | path nodes under source roots and projects; reverse traversal with a basis per path; deleted and renamed modules keep their importers | A7, A32, ADR-0004–0007 |
| F4 test impact | import relations through re-exports; name matches as heuristic only; conftest scopes; untested lists | A12, A34, A35 |
| F5 score | six structural factors and two floors (RISK_MODEL), called "potential change impact" everywhere | A15, A31 |
| F6 report | one comment, report.json with a generated schema, the job summary, the one-file HTML explorer | A14, A36, ADR-0011, ADR-0064 |
| §10 security | the fork-safe pair (`pull_request`, then `workflow_run`), artifact validation, protected paths, trusted notices | ADR-0012, ADR-0017, ADR-0060–0063 |
| §14 acceptance | all fourteen criteria, re-checked at G8 with that day's evidence | — |

Beyond the specification, and in scope by CLAUDE.md:
- a static explorer and site (`web/`) with a fixed mark grammar;
- the release workflow and a checked wheel (ADR-0066).

## 2. The fourteen design decisions (C1) and whether each held

| ID | Decision | Held? |
|---|---|---|
| D1 | No runtime dependencies; Python ≥ 3.11 | **Held.** The 0.1.0 wheel declares no requirement (`tools/wheel_check.py`) |
| D2 | Read code from git objects only | **Held.** The batch mechanism changed to one long-lived `cat-file --batch` (ADR-0019) |
| D3 | Compare merge-base with head | **Held** |
| D4 | Path nodes and source roots | **Held.** `roots-suspect` (ADR-0015) and namespace handling (ADR-0026) were added |
| D5 | Edge semantics | **Held.** Decision 2 refined (ADR-0023) |
| D6 | Four bases, and a path's basis is its weakest edge | **Held.** Nothing upgrades a basis (G4) |
| D7 | Deleted and renamed modules | **Held** |
| D8 | Test mapping | **Held.** Amended for lazy edges (ADR-0024) and Django's `tests.py` (ADR-0025) |
| D9 | Impact model | **Held in shape.** Amended for active `__init__` changes (ADR-0016). The weights are still uncalibrated |
| D10 | Configuration from the merge-base, never fatal | **Held** |
| D11 | One report contract with a byte budget | **Held.** Size bounds were added (ADR-0028, ADR-0029), and the comment's layout changed (ADR-0064, ADR-0065) |
| D12 | Two workflows, two composite actions, pip-less install, public sandbox | **Held, except the sandbox.** It stayed private. The install path was re-decided and kept (ADR-0066), and the publish checks grew (ADR-0017, ADR-0060–0063) |
| D13 | Svelte 5 + Vite + Astro; GSAP on the site only | **Held.** Budgets re-measured (ADR-0045, ADR-0049, ADR-0059), drift check replaced (ADR-0046), sequencer amended (ADR-0040) |
| D14 | Deterministic radial layout with aggregation | **Held.** Ring radius rule replaced (ADR-0055) and mark pitch from the handoff (ADR-0053) |

## 3. Planned against actual hours

Hours are measured from git, as each chunk's PROGRESS entry records. C12 and C13 are elapsed wall clock, not working time.

| Chunk | Planned (close brief) | Actual |
|---|---:|---:|
| C0 foundation | 1.5 | 1.0 |
| C1 system design | 8 (2.25) | 1.6 |
| C2 scaffold | 5 (1.5) | 0.6 |
| C3 git layer | 6 (1.5) | 1.0 |
| C4 parsing | 6 (1.5) | 2.1 |
| C5 resolution and graph | 8 (2.0) | 1.9 |
| C6 blast radius | 6 (1.5) | 1.7 |
| C7 tests and risk | 6 (1.75) | 2.7 |
| C8 report and action | 10 (2.25) | 4.7 |
| CD1 Claude Design | 6 | not totalled (per subchunk in PROGRESS) |
| C9 design system | 8 (2.5) | 7.3 |
| C10 explorer | 12 (3.0) | 4.7 |
| C11 site | 6 | 2.6 |
| C12 motion and craft | 10 (2.5) | 37.8 elapsed (17 G7 review rounds) |
| C13 release | 8 | 15.1 elapsed (2026-12-07 13:52 to 2026-12-08 05:00, +0600) |

## 4. What was cut, and why

These were cut from CLAUDE.md's safe-to-cut list, in its order, when a chunk ran more than 50 % over its close brief:

| Cut | Chunk | Why |
|---|---|---|
| The README animation | C7 (54 % over) | The README shows a static image instead |
| The site's scroll narrative, at first | C8 (105 % over) | C12.5 later built it |
| A third colour theme | C9 (190 % over) | Day and Night only |
| The animated sector opening | C10 (58 % over) | The static opened-sector panel is built |

No invariant, gate, the two-workflow publisher, output escaping, the limitations section or reduced motion was cut.

## 5. Numbers a user would care about

From [BENCHMARKS.md](BENCHMARKS.md). Machine B is GitHub's `ubuntu-latest`.

| What | Number |
|---|---|
| 5,000-module repository, end to end (analysis, report, comment, explorer) | **4.273 s** on ubuntu-latest, under the 10 s budget the CI job enforces; 4.897 s on a desktop Windows machine |
| 1,000 / 100 modules, end to end | 0.922 s / 0.112 s on ubuntu-latest |
| Peak memory at 5,000 modules | 135.0 MiB (ubuntu-latest), 102.5 MiB (Windows) |
| Sandbox, small PR: analyze job / publish job / PR event to comment | 9.5 s / 10.5 s / 27 s (medians of 8). The PRScope install takes 1.5 s inside the job |
| Comment size | 3,975 B for the SPEC's worked example; capped at 60,000 B, with lists ending "… and N more (see the full report)" |
| Explorer, 2,000 modules (the cap), 4× CPU throttling | free for input at 1,384 ms, which misses the 1 s target (ADR-0061, issue #22); 290 ms without throttling |
| Explorer, PRScope's own change, 4× CPU | free for input at 354 ms |
| Site home page, slow 4G and 4× CPU | LCP 1,359 ms, 23,949 B of JavaScript (gzip), CLS 0.07 |
| Same commits twice | byte-identical report.json (G5 test; the G8 sandbox re-run, SHA-256 `89431f78…`) |

## 6. What is not verified

The full table is "Not verified" in [TEST_REPORT.md](TEST_REPORT.md), with the reason for each and what would verify it. The ones that matter most:
- **Forks.** Fork pull requests were never run end to end: there is no second GitHub owner.
- **G7 evidence:**
  - an independent explorer review of one commit;
  - Firefox and WebKit;
  - a real touch device.
- **Accessibility:** a real screen reader and Windows High Contrast.
- **The signed-in comment page.** GitHub drawing the Mermaid graph inside `<details open>`: the sandbox is private, and no browser here was signed in.
- **GitHub limits:**
  - the comment size limit;
  - a cancel during an artifact upload;
  - the compare API's permission (#23).
- **Release workflow assumptions,** each until its first run proves it:
  - `contents: write` being enough to create a release and a ref;
  - `download-artifact` v8 reading an artifact from `upload-artifact` v7.
- **Hardware:** the explorer on a mid-range laptop, and the 100,000-entry tree.

## 7. Follow-ups, in priority order

1. **Publish to PyPI.** Today the CLI installs from git at a SHA or from the release wheel. A PyPI release with trusted publishing would make `uv tool install prscope` work, and gives SPEC §14 item 1's other path.
2. **Run a real fork test.** A pull request from another account's fork would close the largest security gap in "not verified". It covers T8 and T10 with a fork's read-only token, a fork editing the analyze workflow, and two forks sharing a head SHA.
3. **More languages.** The pipeline is language-neutral above parsing and resolution. TypeScript and JavaScript imports are the next most asked-for, behind the same basis and limitation rules.
4. **Change-aware analysis.** Today a module that imports a changed file is affected however small the change. Narrowing to the names a dependent uses (SPEC §15's first weakness) would cut false positives. It must keep the weaker claim when unsure.
5. **GitHub Checks.** A check run with the level and a summary, next to the comment. It needs `checks: write` and its own least-privilege review.

Also open, and tracked as issues:
- the G7 and G8 items (#15, #16, #27 to #30);
- the publish residuals (#23 to #26);
- the explorer's load time at the cap (#22);
- excluded changed files counted as tested (#20).
