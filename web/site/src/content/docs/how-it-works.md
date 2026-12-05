---
title: How it works
order: 40
summary: The pipeline from two commits to one comment, in one diagram, and the four rules every stage keeps.
section: Understanding a report
---

PRScope compares a pull request's head commit with its merge-base, the commit the branch started from. Everything it reads comes from git objects, never from files on disk, and every stage after the first reads only what the stage before it produced.

[[figure:pipeline]]

## A stage never stops the analysis

One unreadable file must not hide the rest of the change. When a stage meets something it cannot handle (a syntax error, a file over the size limit, an import it cannot resolve), it records a diagnostic and carries on. Every diagnostic is printed in the report's limitations, so a gap is always visible. Only a fault in PRScope itself stops a run, and the report then says the analysis is incomplete.

## Four rules every stage keeps

- **Static only.** Analysed code is text handed to Python's parser. It is never run, imported or installed, so a hostile pull request cannot run code in your workflow.
- **Honest impact.** The report shows potential impact. Every import it follows and every test it relates carries how sure it is, and nothing makes a weak link look stronger than it is. The limitations are always printed.
- **Deterministic.** The same commits and configuration give byte-identical reports, with the same PRScope, Python minor and git versions. A re-run never changes the comment.
- **Least privilege.** Reading a pull request needs only `contents: read`. Only the job that never touches pull-request code can write, and it renders the comment from a validated report.

## Reading one stage on its own

Each stage can be printed by itself when a result needs explaining:

- `prscope changes` lists the changed files;
- `prscope imports` prints one file's import records;
- `prscope graph` prints one commit's import graph, and `--explain` shows how one file's imports resolved;
- `prscope why` explains why one file is, or is not, affected;
- `prscope explain-risk` shows how the score was computed.

The [command-line reference](../cli/) has every option.
