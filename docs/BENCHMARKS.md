# Benchmarks

Measured with `python tools/dev.py bench` (arrives in a later chunk) on generated repositories, unless a row says otherwise. Record the machine, OS, Python version and PRScope commit with every run. Never enter a number that was not measured.

## Analysis time by repository size (seconds)

| Modules | Snapshot | Parse | Resolve | Graph | Traverse | Total | Commit | Machine |
|---|---|---|---|---|---|---|---|---|
| 100 | | | | | | | | |
| 1,000 | | | | | | | | |
| 5,000 | | | | | | | | |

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

## Peak memory (MiB)

| Modules | Peak RSS | Commit | Machine |
|---|---|---|---|
| 100 | | | |
| 1,000 | | | |
| 5,000 | | | |

## End-to-end workflow duration in the sandbox (seconds)

| Scenario | Analyze job | Publish job | PR event to comment updated | Run link | Commit |
|---|---|---|---|---|---|
| Small PR | | | | | |
| Large PR | | | | | |

## Comment size

| Scenario | Characters | Bytes | Truncated? | Commit |
|---|---|---|---|---|
| Section 2 example | | | | |
| Largest fixture | | | | |

## Explorer

| Scenario | File size (KiB) | First render (ms) | Browser | Commit |
|---|---|---|---|---|
| Section 2 example | | | | |
| 5,000-module repository | | | | |

## Animation frame times

| Animation | Median frame (ms) | p95 frame (ms) | Long frames | Device / throttling | Commit |
|---|---|---|---|---|---|
| | | | | | |
