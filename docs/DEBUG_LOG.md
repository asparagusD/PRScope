# Debug log

One entry per failure that needed the debug-protocol skill, newest first. Copy the template, fill every line, and keep entries short.

## Template

```markdown
## YYYY-MM-DD · C<n>.<m> · <symptom in one line>
- Reproduce: <command + error>
- Layer: <fixture | git | parser | resolver | graph | blast | tests | risk | report | publisher | workflow | web>
- Root cause: <what was actually wrong>
- Fix: <what changed, commit hash>
- Recognize it next time: <the tell-tale sign>
```

## Entries

## 2026-12-03 · C2.1 · graph-check failed on the web rules as soon as src/prscope existed
- Reproduce: after `uv init` added `src/prscope/`, `python tools/dev.py graph-check` printed "rule matches no file" for "plot is independent of the explorer and the site" and "web/src never imports the site", then `graph-check FAIL`.
- Layer: tooling (tools/repo_graph/check.py).
- Hypotheses: (1) `dead_rules` switches on for every rule once `src/prscope/` exists, including rules for layers that arrive later: confirmed by `tests/tools/test_repo_graph_check.py`, which failed before the fix. (2) The glob matcher mishandles `web/src/plot/**`: refuted, since no `web/` file exists at all.
- Root cause: the activation condition was global (src/prscope exists), not per rule. The two web rules are written ahead of C9.
- Fix: a rule is checked for deadness once the literal top-level directory of one of its `from` globs has files (a wildcard top, as in `**`, is always live). No rule in rules.json changed. Commit: `fix(repograph): check a rule for deadness only once its layer exists`.
- Recognize it next time: "rule matches no file" for a directory that does not exist yet.

## 2026-12-03 · C1.6b · a commit went through although the forbidden-word scan matched
- Reproduce: `git diff --staged | grep … ; echo "scan exit $?" ; git commit …`, which printed "scan exit 0" (a match) and then committed 6a330c1.
- Layer: tooling.
- Root cause: the scan and the commit were joined with `;`, so a match did not stop the commit. The match was a word from the honest-impact rule 6 list, in ADR-0006.
- Fix: reworded the ADR and amended the unpushed commit (now 88a6b1e). No pushed history changed. From C1.6c on, the scan output is checked before `git commit` runs, in a separate step.
- Recognize it next time: any "scan exit 0" line printed in the same command as a commit.

## 2026-12-03 · C1.4b · DATA_MODEL.md grew to 260,666 lines after a scripted edit
- Reproduce: a Python script did `s.replace(s[s.index(A):s.index(B)], new)`, and `git diff --stat` showed +261,060 lines.
- Layer: tooling.
- Root cause: the end anchor `"limitations"` first occurs *before* the start anchor (in the §8 schema), so the slice was empty, and `str.replace("", x)` inserts `x` between every character.
- Fix: restored the file from HEAD before staging, and redid the edit with `s.index(end, start)` and an assertion that each replaced text occurs exactly once (83fc5e0). Nothing bad was committed.
- Recognize it next time: a diff stat orders of magnitude larger than the edit. Always assert `count == 1` and a non-empty slice.

## 2026-12-03 · C1.2b, C1.3 · Bash heredocs failed with "unexpected EOF while looking for matching `''"
- Reproduce: long `<<'EOF'` heredocs with mixed quotes, passed to the Bash tool.
- Layer: tooling.
- Root cause: not isolated. The tool's command parsing rejected the quoted heredoc. Each attempt failed before running, so no file changed (checked with `git status` and `wc -l`).
- Fix: long scripts are written to the scratchpad with the Write tool and run as `python -I <script> <file>`.
- Recognize it next time: that exact error, with no output from earlier commands in the same call.
