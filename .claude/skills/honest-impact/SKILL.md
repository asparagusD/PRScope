---
name: honest-impact
description: "Use for any code in src/prscope/analysis or src/prscope/reporting, any scoring change and any user-facing copy in the prscope repo."
---

# Honest impact

PRScope reports **potential** impact. It never claims breakage, bugs or probabilities.

1. **Every edge, affected module and test mapping carries a basis:**
   - **confirmed**: a statically resolved, unconditional import;
   - **conditional**: resolved, but inside `try`, `if TYPE_CHECKING` or a function, or the target is ambiguous;
   - **heuristic**: inferred from naming or convention, not from an import;
   - **not analysed**: the file could not be parsed, was skipped, or was beyond a limit.
2. **No basis, no render.** A renderer that receives an item without a basis fails loudly; it never shows the item with a default basis.
3. **A path's basis is its weakest edge.** confirmed > conditional > heuristic > not analysed. Nothing ever upgrades a basis.
4. **Heuristic links are reported, never traversed.** A naming match can relate a test to a module. It can never extend the blast radius further.
5. **When two readings are possible, choose the weaker claim.**
6. **Words.**
   - **Allowed:** "potentially affected", "depends on", "imports".
   - **Never used,** in code strings, reports, docs, the site or commit messages describing behaviour: "will break", "broken by", "bug", "probability", "safe to merge", "covered by".
7. **The score is "potential change impact".** Show every factor with its raw value, weight, cap and points, including factors that scored 0. The score is never called risk of failure or likelihood.
8. **Print the limitations section in every report:** static analysis only, dynamic imports not traced, and every diagnostic. This includes reports with no affected modules and reports for PRs with no Python changes.
9. **Every value comes from policy:** weights, caps, thresholds, limits and list lengths. No magic numbers in analysis or reporting code.
10. **Outputs are deterministic.**
    - Sort every collection before output.
    - No clock, randomness, hash or dict-order dependence, and no absolute paths.
    - The same inputs give byte-identical outputs.
11. **Tests ask only what the fixture contains.** A test that needs the engine to know something that isn't in the fixture is a wrong test: fix the test, never make the engine guess.
12. **UI and animation show real results only.** No invented data, placeholder impact or decorative counts presented as findings. Demo content is labelled as a demo and built from a real report.

**Before committing,** grep the diff for the forbidden words in point 6, and check that every new output path has a basis and a limitations line.
