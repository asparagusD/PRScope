# Benchmarks

Measured with `python tools/dev.py bench` (C13.2) on generated repositories, unless a row says otherwise. Record the machine, OS, Python version and PRScope commit with every run. Never enter a number that was not measured.

## End to end by repository size (C13.2)

`python tools/dev.py bench --repeat 5 --budget-seconds 10` builds `large_synthetic(n, seed=1)` for each size; its head change is to `pkg0/mod0.py`, a hub that every other module reaches (n − 1 affected). Each size runs in its own process: one warm-up, then the **median of 5** runs of what `prscope analyze --json --markdown --html` does: `pipeline.analyze`, the report writer and validator, and both renderers. Stages are timed by wrapping the pipeline's stage functions in the benchmark process only; a stage called inside another counts once. The CI job `bench` runs the same command on every push and pull request and fails over the ARCHITECTURE §9 budget.

Machine A: AMD Ryzen 5 5600X (12 logical CPUs), 32 GB RAM, Windows 11 Pro (build 26300), Python 3.11.9, git 2.54.0.windows.1, commit d2cc6a9 plus `tools/bench.py`, 2026-12-07.
Machine B: GitHub-hosted `ubuntu-latest` (image ubuntu26 20261129.15.1, 4 CPUs), Python 3.15.2, git 2.56.1: the CI job `bench` on pull request #21 (run 47792533565, `bench.json` artifact), merge commit cba0efd of a75d57b into main, 2026-12-07.

| Stage (median of 5, s) | 100 A | 100 B | 1,000 A | 1,000 B | 5,000 A | 5,000 B |
|---|---:|---:|---:|---:|---:|---:|
| Changes (commits, merge-base, changed files, behind-base) | 0.088 | 0.013 | 0.087 | 0.013 | 0.089 | 0.013 |
| Snapshots and parse (both trees listed, head parsed, merge-base's changed files) | 0.107 | 0.053 | 0.686 | 0.477 | 3.226 | 2.358 |
| Index and graph (layouts, every record resolved) | 0.010 | 0.015 | 0.104 | 0.143 | 0.586 | 0.743 |
| Blast radius | 0.002 | 0.003 | 0.027 | 0.038 | 0.170 | 0.208 |
| Findings | 0.000 | 0.000 | 0.001 | 0.001 | 0.005 | 0.009 |
| Test impact | 0.000 | 0.000 | 0.003 | 0.003 | 0.015 | 0.020 |
| Score | 0.000 | 0.001 | 0.003 | 0.004 | 0.018 | 0.022 |
| Report graph (capped subgraph) | 0.001 | 0.001 | 0.011 | 0.014 | 0.022 | 0.027 |
| **`pipeline.analyze`** | **0.211** | **0.088** | **0.936** | **0.710** | **4.179** | **3.498** |
| Write and validate `report.json` | 0.017 | 0.018 | 0.175 | 0.190 | 0.651 | 0.692 |
| Markdown comment | 0.001 | 0.001 | 0.010 | 0.012 | 0.044 | 0.057 |
| HTML explorer | 0.003 | 0.005 | 0.008 | 0.008 | 0.019 | 0.035 |
| **End to end** | **0.233** | **0.112** | **1.128** | **0.922** | **4.897** | **4.273** |

Both machines: 105 / 1,050 / 5,250 Python files, 99 / 999 / 4,999 affected; `report.json`, comment (UTF-8) and explorer bytes are 110,792 / 14,507 / 497,711, then 1,113,530 / 59,902 / 1,500,449, then 3,910,030 / 59,929 / 4,296,949 on A (B's are 10 B smaller: its git version string, `2.56.1` against `2.54.0.windows.1`, is shorter). Git's per-call start-up is most of "changes" on Windows (about 0.09 s against 0.013 s).

Against the budgets (ARCHITECTURE §9): 5,000 modules end to end in **4.273 s on `ubuntu-latest`** (B), under the 10 s budget, which the CI job enforces on every push and pull request; 4.897 s on A. Parsing is the largest stage (2.4 of 4.3 s on B, 3.2 of 4.9 s on A) and was profiled in C4.G (`tools/bench_parse.py`): reading 5,250 blobs and `ast.parse` dominate. No budget is missed, so no stage was changed. The comment stays under its 60,000 B budget at every size (59,929 B at 5,000 modules, its lists cut with "… and N more (see the full report)").

## Git layer (C3.G, gate G1)

Measured with `uv run --locked python tools/bench_snapshot.py --modules 5000 --repeat 3`, on `large_synthetic(5000, seed=1)` (5,250 Python files including package `__init__.py`, 216,044 bytes). Each number is the best of 3 runs. Machine: AMD Ryzen 5 5600X, 32 GB RAM, Windows 11 Pro (build 26300), Python 3.11.9, git 2.54.0.windows.1. Commit d4af6b3.

| Modules | Changed files (merge-base, diff, numstat) | Tree listing and Python file list | Read every Python file (one `cat-file --batch`, 5,250 reads) |
|---|---|---|---|
| 5,000 | 0.036 s | 0.481 s | 1.789 s |

## Parse stage (C4.G, gate G2)

Measured with `uv run --locked python tools/bench_parse.py --modules 5000 --repeat 3`, on `large_synthetic(5000, seed=1)`: 5,250 Python files, 4,629 distinct blobs, 10,337 import records. Machine: AMD Ryzen 5 5600X, 32 GB RAM, Windows 11 Pro (build 26300), Python 3.11.9, git 2.54.0.windows.1. Commit eabdc31 plus the C4.G benchmark tool.

| Modules | Parse the head snapshot (open, read every file, parse, extract; best of 3) | Python heap peak (tracemalloc, one run) | Second snapshot of the same commit, same cache |
|---|---|---|---|
| 5,000 | 2.615 s | 5.6 MiB | 0 files parsed; 2.146 s, all of it listing and reading blobs |

The heap peak is Python allocations only (tracemalloc), not process RSS. Trees are dropped after each file, and the cache holds outcomes only.

## Graph stage (C5.G, gate G3)

Measured with `uv run --locked python tools/bench_graph.py --modules 5000 --repeat 3`, on `large_synthetic(5000, seed=1)`: 5,250 Python files and nodes, 20,645 edges (import and package-init), 216 cycles, 0 unresolved imports. Default roots (`.` only). Machine: AMD Ryzen 5 5600X, 32 GB RAM, Windows 11 Pro (build 26300), Python 3.11.9, git 2.54.0.windows.1. Commit 8484887 plus the C5.G benchmark tool.

| Modules | Index (roots and module indexes; best of 3) | Resolve every record and build the graph (best of 3) | Python heap peak, index and build (tracemalloc, one run) | Analysis so far: `pipeline.analyze` end to end (best of 3) |
|---|---|---|---|---|
| 5,000 | 0.064 s | 0.407 s | 13.7 MiB | 3.767 s |

The ARCHITECTURE §9 budget is under 10 s for 5,000 modules on `ubuntu-latest`. The 3.767 s here includes resolving both commits, the changed files, listing both snapshots, reading and parsing every head file, the index and the graph; blast radius, tests and the score are not built yet. It was measured on the machine above, not on `ubuntu-latest`; C13.2 measures the full analysis there.

## Blast radius (C6.G, gate G4)

Measured with `uv run --locked python tools/bench_blast.py --modules 5000 --repeat 3`, on `large_synthetic(5000, seed=1)`: 5,250 Python files, 20,645 edges. The change is to `pkg0/mod0.py`, which every later module may import: fan-in 20, and 4,999 modules depend on it (20 direct, at most 9 hops). Each number is the best of 3 runs. Machine: AMD Ryzen 5 5600X, 32 GB RAM, Windows 11 Pro (build 26300), Python 3.11.9, git 2.54.0.windows.1. Commit e532bb9.

| Stage | Time |
|---|---|
| Changes (commits, merge-base, changed files) | 0.099 s |
| Snapshots and parse (both trees listed, head parsed, the merge-base's changed files parsed) | 3.216 s |
| Index and graph (roots, module indexes with ghosts, every record resolved) | 0.479 s |
| Blast radius (origins, traversal, split, changed dependencies) | 0.139 s |
| Findings (no longer resolves, dropped, structural) | 0.004 s |
| Report graph (capped subgraph) | 0.020 s |
| **`pipeline.analyze` end to end** | **4.100 s** |

The ARCHITECTURE §9 budget is under 10 s for 5,000 modules on `ubuntu-latest`. The 4.100 s is within it on this machine; the stages above overlap with it but are timed separately, so they do not sum to it exactly. Test impact and the score are not built yet; C13.2 measures the full analysis on `ubuntu-latest`.

Deep graphs (same command and machine):

| Case | Before 812718d | After |
|---|---|---|
| Traversal of a 5,000-node single cycle (`dependents`) | 8.023 s | 0.420 s |
| `blast_at` on the `cycle` fixture | | 0.185 s |

SPEC §11 case 16 (2,000 modules, two runs): `large_synthetic(2000, 1)` through `pipeline.analyze` took 1.905 s and 1.874 s, and the two `report.json` outputs were byte-identical (1,862,317 bytes). Same machine, commit e532bb9; a scratch script, since `tests/integration/test_large.py` is not written yet (PROGRESS follow-up).

## Peak memory (MiB)

The PRScope process's peak resident memory through one warm-up and five runs of the end-to-end benchmark above (`tools/bench.py`: Windows, the peak working set from `GetProcessMemoryInfo`; Linux, `getrusage` `ru_maxrss`, which is in KiB there, checked against CPython's `resource` source with context7). Git's own peak is not measured: the first CI run also read `RUSAGE_CHILDREN`, and it equalled the parent's peak at every size (35.7/36.6, 56.7/56.7, 135.0/135.0 MiB), because on Linux a forked child's `ru_maxrss` starts from the parent's pages; that figure was dropped rather than recorded.

| Modules | A (Windows, Python 3.11) | B (`ubuntu-latest`, Python 3.15) |
|---|---:|---:|
| 100 | 31.1 MiB | 36.6 MiB |
| 1,000 | 52.3 MiB | 56.7 MiB |
| 5,000 | 102.5 MiB | 135.0 MiB |

## End-to-end workflow duration in the sandbox (seconds)

| Scenario | Analyze job | Publish job | PR event to comment updated | Run link | Commit |
|---|---|---|---|---|---|
| Small PR (sandbox cases a–h, 8 runs; median and range) | 9.5 (8–12) | 10.5 (9–12) | 27 (25–29) | private sandbox; analyze run 47252389097 (case a) | c6f19eb |
| Re-run (case i, attempt 2) | 14 | 14 | not comparable (measured from the first attempt) | private sandbox; analyze run 47252429179 | c6f19eb |
| Small PR, release candidate (case a, a hub modified) | 10 | 11 | 29 | private sandbox; PR 14, analyze run 47803223642 | c56619e |
| Docs only, release candidate (case d) | 12 | 12 | 37 | private sandbox; PR 15, analyze run 47803246635 | c56619e |
| Second push to PR 14, release candidate (case h) | 13 | 12 | 34 | private sandbox; analyze run 47803423532 | c56619e |
| Large PR | not run | | | | |

Job times are the jobs API's `started_at` to `completed_at` (whole seconds); "PR event to comment updated" is the analyze run's `created_at` to the comment's `updated_at`. GitHub-hosted ubuntu-latest, Python 3.15, 2026-12-04. Source: `python tools/sandbox.py` (`build/sandbox/evidence.json`).

**Release candidate (C13.2, 2026-12-07):** `python tools/sandbox.py --cases adh` with both actions pinned to c56619e. Inside case a's analyze job (the composite action's log timestamps): checkout 1.2 s, `setup-python` 0.2 s, **install 1.5 s** (the pip-less venv and its `.pth`), **analysis 0.3 s** (12 modules), the two artifact uploads 0.9 s each; so install plus analysis is about 1.8 s of a 10 s job, the rest being job set-up and uploads. Artifacts: `prscope-report-1` 1,989 B and `prscope-explorer-1` 162,116 B (zipped, the runs API's `size_in_bytes`). The comment updated 29 s after the analyze run was created, most of it the two jobs' start-up and the `workflow_run` hand-off.

## Comment size

| Scenario | Characters | Bytes | Truncated? | Commit |
|---|---:|---:|---|---|
| Section 2 example (`web/samples/worked-example.json`) | 3,954 | 3,975 | no | d2cc6a9 |
| Largest sample (`web/samples/large-synthetic-2600.json`) | 59,061 | 59,960 | yes: lists end "… and 2147 more (see the full report)" | d2cc6a9 |
| `large_synthetic(5000, 1)` (bench) | not counted | 59,929 | yes | d2cc6a9 + bench |

Rendered with `prscope render --markdown`; the budget is 60,000 UTF-8 bytes (ADR-0011).

## Explorer

`prscope render --html` pages served on 127.0.0.1, measured with the chrome-devtools MCP server (headless Chrome, 1440×900, AMD Ryzen 5 5600X, a desktop processor), from a clean URL each time. "Free for input" is the end of the startup long task (ADR-0061's "usable"); "first plot stop" is when the plot's focusable stop is in the DOM; "select to paint" is Enter on a plot mark until it is pressed and two frames have drawn. Target: usable < 1 s at 4× CPU (TEST_STRATEGY §6).

| Sample (modules plotted) | File | CPU | Runs | First plot stop | Free for input | Select to paint | Commit |
|---|---:|---|---|---:|---:|---:|---|
| large-synthetic-2000 (the cap) | 2,628,471 B | 4× | median of 5 | 1,051 ms | 1,453 ms | 162 ms | 3acd438 |
| large-synthetic-2000, after 25c0da3 | 2,628,471 B | 4× | median of 5 | 1,010 ms | **1,384 ms (target missed, ADR-0061)** | 116 ms | 25c0da3 |
| large-synthetic-2000 | | 1× | median of 5 | 207 ms | 290 ms | 28 ms | 25c0da3 |
| large-synthetic-150 | | 4× | median of 3 | 326 ms | 417 ms | 77 ms | 25c0da3 |
| prscope-3541022 (PRScope's own change) | 472,365 B | 4× | median of 3 | 282 ms | 354 ms | 64 ms | 25c0da3 |
| spike: the plot one frame after the shell (not committed) | | 4× | median of 3 | 1,153 ms | about 900 ms, then the plot's task | 104 ms | spike |

Where the cap's startup task goes (trace CPU samples, 4×): about 180 ms reading, validating and building the view; about 820 ms mounting the explorer, about 300 ms of it the plot layout (ADR-0057's double layout); about 175 ms of style and layout. The two speed-ups in 25c0da3 removed a per-string array copy in the length check (55 ms) and a formatter built per call in `plural` (75 ms).

**Memory after use.** The 2,000-module page at 1× ran a scripted loop for 17.5 minutes (5,391 actions every 200 ms: plot selections, a basis filter off and on, a search typed and cleared, Plot · List, a row, a tab, Escape, the theme both ways, Show tests): no page error; the heap sampled every 30 s stayed between 13 and 74 MiB with no upward trend, and the DOM between 356 and 2,336 elements as the views changed. Heap snapshots (each forces a collection): 16.5 MiB live at the start, 20.8 MiB at the end, 0 detached DOM nodes; the end state is not the start state (a selection and another view), so the 4.3 MiB is not shown to be a leak, nor shown not to be one.

## Site home page

| Scenario | Requests | Transferred (B) | Decoded (B) | JavaScript, gzip (B) | FCP (ms) | LCP (ms) | CLS | Load (ms) | Commit |
|---|---|---|---|---|---|---|---|---|---|
| Slow 4G, 4x CPU, 390 x 844 at 3x, cold cache | 12 | 108,540 | 371,421 | 23,949 | 1,360 | 1,359 | 0.07 | 2,185 | C11.4 (parent ade8f2a) |

The production build (`npm --prefix web run build:site`) served by `astro preview` at /PRScope/, measured with chrome-devtools (performance trace with network and CPU throttling; resource and paint timing entries), Chrome 158, 2026-12-05. `astro preview` does not compress, so "Transferred" is uncompressed: HTML 25,237, CSS 9,072, fonts 51,268 (four woff2 faces), scripts 22,663, favicon 300. GitHub Pages serves gzip, so the live page transfers less. "JavaScript, gzip" is check-site's per-page measure. Every request is to the site's own origin. LCP breakdown: TTFB 564 ms, render delay 795 ms (render-blocking CSS). CLS 0.07 (under 0.1) is the webfonts replacing the fallback (two shifts at about 2.2 s); see PROGRESS C11.4 follow-ups.

## Animation frame times

| Scenario | Frames | Median frame (ms) | p95 frame (ms) | Frames over 50 ms | Caused by animation | Forced layout in long frames (ms) | CPU | Commit |
|---|---|---|---|---|---|---|---|---|
| Sounding, 2,000 modules (first paint) | 125 | 13.3 | 13.5 | 1 (210 ms) | no: the mount, before the sounding's first frame | 0 | 1x | 3d9b122 |
| Sounding, 2,000 modules | 222 | 13.3 | 13.5 | 1 (960 ms) | no: the mount, before the sounding's first frame | 0 | 4x | 3d9b122 |
| Opening a sector, 2,000 | 52 | 13.3 | 13.4 | 0 | | 0 | 1x | 3d9b122 |
| Opening a sector, 2,000 | 63 | 13.3 | 13.5 | 1 (83 ms) | no: the static sector panel (nothing animates) | 22 | 4x | 3d9b122 |
| Each filter toggled off and on, 2,000 (5 chips) | 87–90 each | 13.3 | 13.5 | 1 (79 ms, Confirmed back on) | no: the plot laid out again for 1,999 modules | 0 | 1x | 3d9b122 |
| Each filter toggled off and on, 2,000 (5 chips) | 117–120 each | 13.3 | 13.5 | 1–2 per chip (120–250 ms) | no: the same re-layout | 0 | 4x | 3d9b122 |
| Ten selections in a row, 2,000 (List rows; the plot draws every module as a sector) | 226 | 13.3 | 13.5 | 0 | | 0 | 1x | 3d9b122 |
| Ten selections in a row, 2,000 | 271 | 13.3 | 13.5 | 0 | | 0 | 4x | 3d9b122 |
| Ten course lines in a row, 150-module sample (67 module marks; each interrupts the last at 300 ms) | 278 | 13.3 | 13.5 | 0 | | 0 | 1x | 3d9b122 |
| A scroll through the list, 2,000 | 32 | 13.4 | 13.5 | 0 | | 0 | 1x and 4x | 3d9b122 |
| Full scroll of the home page, down then up | 205 + 106 | 13.3 | 13.5 | 1 (83 ms, down) | the review film's first decode: one 94 ms GPU-process task, cold cache only; not seen again warm | 0 | 1x | 3d9b122 |
| Full scroll of the home page, before C12.7c | 228 | 13.3 | 13.5 | 1 (96 ms) | yes: the narrative's idle build (78 ms script) in the first scroll frame | 24 | 4x | 3d9b122 |
| Full scroll of the home page, after C12.7c | 205 + 106 | 13.3 | 13.5 | 0 | | 0 | 4x | a0801f3 |

Built explorer pages written by `prscope render` (web/samples/large-synthetic-2000.json, large-synthetic-150.json) and the built site under `astro preview`, HeadlessChrome 158, 1440 x 900 at 1x, 75 Hz vsync (13.3 ms a frame), 2026-12-06, through the chrome-devtools MCP server: one performance trace per row group (not committed) plus, in the same run, a recorder injected before the page's scripts that logs every requestAnimationFrame time and every Long Animation Frame entry with its scripts and their forced style and layout time. "Frames" counts animation frames in the scenario's window; the frame columns are the intervals between them. Input was dispatched pointer events (a `pointerdown` before each click, so every animation that answers a pointer ran). This machine's Chrome reports `prefers-reduced-motion: reduce` by default, so every motion row emulates `no-preference`; the first trace, taken without it, measured the reduced-motion path instead (all end states at once). The trace's own frame events are sparse for main-thread SVG opacity in headless Chrome, so frames are counted from requestAnimationFrame; sampled ring opacities confirmed the sounding plays each 120 ms ring in full after the mount task. After C12.7c the narrative's idle work is 9 ms (copies) and 53 ms (timeline) at 4x, each in its own idle callback before any input (a 68 ms long frame while the page is idle; PROGRESS C12.7 follow-up).
