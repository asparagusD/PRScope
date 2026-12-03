---
name: static-only
description: "Use for any code in the prscope repo that reads git, reads analysed file contents or paths, or parses Python."
---

# Static only

Analysed code is data, and it is hostile. Anything in a pull request may be written to break, mislead or exploit the analyser.

1. **Parse with `ast.parse` on bytes, and nothing else.** Bytes let Python handle a BOM and PEP 263 coding lines. Never import, `exec`, `eval`, `compile` in exec mode, `runpy` or install analysed code. Never call `importlib` or `__import__` with anything derived from it.
2. **Guard every parse.** Catch `SyntaxError`, `ValueError` (null bytes), `RecursionError`, `MemoryError` and `UnicodeDecodeError`. Each one becomes a diagnostic naming the file and the error type, and the analysis continues with the next file. Never let a single file abort the run.
3. **Check the size cap before parsing.** Read the blob size first (from `git cat-file --batch` headers). Skip oversize files with a diagnostic; never read them into memory first.
4. **Traverse iteratively,** with an explicit stack or queue, never recursion. A hostile file or graph must not hit the recursion limit. The same goes for directory walks and graph walks.
5. **Call git only through `src/prscope/git/runner.py`:**
   - an argument list, never a shell or a joined string;
   - a timeout on every call;
   - a scrubbed environment: no inherited `GIT_*`, no pager, no prompt, no external diff or textconv, no global or system config;
   - `--end-of-options` before any ref or path argument.
6. **Parse git output NUL-separated** (`-z`), never by splitting on lines. File names may contain newlines, tabs and quotes.
7. **Verify refs are commits before use** (`rev-parse --verify <sha>^{commit}`). Reject anything that is not a full hexadecimal object id after resolution.
8. **Skip symlinks and submodules; never follow them.** Tree entries with mode 120000 or 160000 get a diagnostic and nothing else.
9. **Never print an analysed file's content to a log,** not even a line of it in an error message. Diagnostics carry the path, line number and error type only.
10. **A path is a value, never a format string, a shell fragment or markup.**
    - No `%` or `.format` with a path as the template.
    - No path inside a shell command.
    - In every output (Markdown, HTML, JSON inside HTML, logs) a path goes through that output's escaping function.
11. **Tests:** for any new reader or parser, add a hostile fixture (null bytes, deep nesting, newline in a file name, symlink, oversize file) in the same commit.

The `static-only` scan in `python tools/dev.py verify` enforces points 1 and 5 mechanically once the scaffold exists. The scan is a backstop, not a substitute for following these rules.
