# Benchmarks

Measured with `python tools/dev.py bench` (arrives in a later chunk) on generated repositories, unless a row says otherwise. Record the machine, OS, Python version and PRScope commit with every run. Never enter a number that was not measured.

## Analysis time by repository size (seconds)

| Modules | Snapshot | Parse | Resolve | Graph | Traverse | Total | Commit | Machine |
|---|---|---|---|---|---|---|---|---|
| 100 | | | | | | | | |
| 1,000 | | | | | | | | |
| 5,000 | | | | | | | | |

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
