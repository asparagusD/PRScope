---
name: debug-protocol
description: "Use whenever a build, test, lint, check, CI run, workflow run or manual check fails in the prscope repo."
---

# Debug protocol

1. **Reproduce.** Record the exact command, the full output, and what was expected versus what happened. If it does not reproduce, say so and find out why before going further.
2. **Isolate the layer.** Go in this order and stop at the first layer that is wrong:
   1. fixture repository;
   2. git layer: `prscope changes`;
   3. parser: `prscope imports`;
   4. resolver and graph: `prscope graph --explain`;
   5. blast radius: `prscope why`;
   6. tests and risk: `prscope explain-risk`;
   7. report renderers;
   8. publisher;
   9. workflow;
   10. web.

   Then:
   - Run `python tools/dev.py graph-query <failing file>` to see its neighbours and dependents.
   - Gather evidence with the mcp-usage skill: context7 when a library behaves unexpectedly (say the version), github for run logs, playwright and chrome-devtools when the failure is in a page.
3. **Hypothesise.** Write up to three ranked hypotheses. For each, name the evidence that would confirm it and the evidence that would refute it.
4. **Instrument.** Start with a focused failing test that captures the bug. Temporary logging is allowed but must never print a token, a secret or an absolute path.
5. **Fix:** the smallest change that makes the focused test pass.
6. **Verify.**
   - Rerun the original failing command.
   - Run the standard checks (`python tools/dev.py verify`).
   - Remove all temporary logging.
7. **Record** in `docs/DEBUG_LOG.md`: the symptom, each hypothesis with its result, the cause, the fix and the commit.

**Stop rule.** Stop and report to the user, with the evidence gathered so far, when:
- three hypotheses have been refuted, or
- the same error comes back twice after a "fix".

**Never, to make a failure go away:**
- skip, delete or weaken a test;
- add `noqa`, `type: ignore`, `eslint-disable` or `@ts-ignore` to hide a problem;
- loosen a policy value, a limit or a rule in `tools/repo_graph/rules.json`;
- regenerate a golden file without first proving the new output is correct.

**Commits.** A fix is its own commit (`fix(<scope>): …`, made with the atomic-commit skill). It is never folded into an unrelated feature commit.
