# ADR-0019 Read blobs through one long-lived cat-file process per snapshot

Status: accepted · Date: 2026-12-03 · Chunk: C3.4 · Supersedes ADR-0002's rule that "the batch is driven through `subprocess.run(input=…)`"; the rest of ADR-0002 stands.

## Context
How does a snapshot read blobs? The owner's C3.4 brief asks for `read(entry)` on demand, through ONE long-lived `cat-file --batch` per snapshot, asked by blob id, with strict framing and a deterministic close; and for a test that one hundred reads use one process. ADR-0002 chose a single `subprocess.run(input=…)` because it cannot deadlock. HC2, HC4, static-only 3 and 5, and ADR-0018 apply.

## Options and tradeoffs
- **(a) A long-lived `Popen` reader in runner.py.** Gain: reads on demand, so memory holds one blob at a time, and the brief's API. Pay: pipes, a watchdog and process cleanup to get right. Checked by test: the stream stays in step across header-shaped content, empty blobs and blobs without a final newline. Not checked verbatim: git-cat-file's statement that batch output is flushed after each object unless `--buffer` is given; the one-at-a-time tests depend on it and pass.
- **(b) One `subprocess.run(input=…)` per snapshot.** Gain: no deadlock by construction. Pay: up to `max_total_parse_bytes` (200 MB) plus copies in memory, one timeout for everything, and a prefetch API instead of `read(entry)`.
- **(c) Chunked `subprocess.run` batches of about 32 MB.** Gain: ADR-0002's argument and bounded memory. Pay: a prefetch API that the brief does not ask for. Reversing (a) to (c) touches runner.py and snapshot.py only.

## Decision
(a), with one request in flight, strict framing, a reader that dies on any fault, and a whole-reader time budget.

## Because
1. Robustness to hostile input: one blob in memory at a time, sizes checked before any read and again against the reply header.
2. Determinism: replies are matched to requests by echoed id; an out-of-step stream is never reused.
3. Simplicity for the caller: `read(entry)` on demand, as the brief asks.

## Second opinion
Agree with changes; all adopted:
- the trust decision from a dubious-ownership retry is reused, because stderr goes to `DEVNULL`;
- a lock and a token stop a late timer from killing a healthy process;
- `git_batch_seconds` (600) bounds the whole reader, and each read gets at most `git_timeout_seconds`;
- after a framing error, broken pipe or timeout the reader is dead;
- the header must end in a newline within 256 bytes, name a known type, and carry a size no larger than the caller's cap;
- close shuts both pipes before waiting, then kills; `weakref.finalize` covers a reader that is never closed.

Also adopted: a read whose deadline passed counts as a timeout even if git's reply was already in the pipe. Not verified: whether killing Git for Windows' `cmd\git.exe` launcher leaves the real git running; the runner finds `mingw64\bin\git.exe` first on this machine.

## Consequences
- `subprocess.Popen` appears in runner.py, still the only module that imports `subprocess`.
- Snapshots must be closed; they are context managers.

## Revisit when
A profile shows per-read timer threads matter, or a platform shows the launcher problem.
