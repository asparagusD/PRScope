---
name: repo-graph
description: "Use when files are added, removed or renamed or their imports change in the prscope repo, at the start of every chunk, and before risky edits."
---

# Repo graph

The repo graph (`docs/repo-graph/`) is dev tooling that maps this repository. It is not the product. Its tools are in `tools/repo_graph/` and run through `python tools/dev.py`.

1. **Read new or changed files in full.** Never guess a purpose from a file name.
2. **Update `docs/repo-graph/purposes.json`:**
   - one line per new file, saying its real purpose;
   - rename keys for renamed files and remove keys for deleted ones;
   - folder keys ending in `/**` are allowed only for vendored skill folders under `.claude/skills/`.
3. **Regenerate:** run `python tools/dev.py graph`.
4. **Check:** run `python tools/dev.py graph-check`. It must print `graph-check OK`. It fails on:
   - stale `graph.json` or `REPO_MAP.md`;
   - a file without a purpose, or with an empty one;
   - a first-party `.py` file that ast cannot parse;
   - a forbidden edge;
   - a rule that matches no file.

   Untracked files are included, so remove stray scratch files first.
5. **Before a risky edit** (a shared module, a renderer, the publisher, anything in `src/prscope/model/`):
   - run `python tools/dev.py graph-query <file>`;
   - list its direct and transitive dependents and the workflows that reach it;
   - plan the tests for those dependents before you change anything.
6. **At chunk start:** run `graph-check` and note the file, node and edge counts in your status report.
7. **A forbidden edge is a design problem to raise, never a rule to relax quietly.**
   - Change the code so the layer holds.
   - If the rule itself is wrong, record a decision (decision-record skill plus a second opinion) before touching `tools/repo_graph/rules.json`, and change the rule in its own commit.
8. **Commit the graph** in the same commit as the structural change (atomic-commit skill).
