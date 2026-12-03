---
name: decision-record
description: "Use when a choice in the prscope repo is architectural: hard to reverse, spans more than one module, touches security or permissions, changes what a report claims, changes a policy value or weight, or adds a dependency."
---

# Decision record

You decide. Never ask the user to choose and never wait for them.

1. **State the decision** in one sentence, as a question with one answer. For example: "How does the writing job get the PR number?"
2. **List 2–4 real options** that someone competent would actually pick. Never use a straw man to make the favourite look good.
3. **Write each option's tradeoff plainly:**
   - what we gain;
   - what we pay;
   - what it would cost to reverse later (code, data, users, published releases).
4. **Check the facts each option depends on** with the mcp-usage skill:
   - context7 for library behaviour, with the version;
   - docs.github.com for Actions and REST, quoting the sentence;
   - claude-code-docs for Claude Code features.

   Mark each fact **checked** (with its source) or **not checked**. An option that rests on an unchecked fact says so.
5. **Get a second opinion.** Pick your preferred option, then ask the `second-opinion` subagent to argue against it and name the strongest alternative. Give it the options, the facts and the files, not your reasoning.
6. **Decide, by this order of priorities:**
   1. security of the user's repository and token;
   2. honest results;
   3. determinism;
   4. robustness to bad input;
   5. simplicity for one maintainer;
   6. speed;
   7. polish.

   Between near-equals, prefer the option that is easiest to reverse. If the second opinion changed your mind, say so.
7. **Write `docs/adr/ADR-<nnnn>-<slug>.md`.** Use the next free four-digit number and a kebab-case slug. Keep it under 50 lines, with these sections in order:
   - `## Context`: the forces and constraints; cite SPEC sections and CLAUDE.md constraints.
   - `## Options and tradeoffs`: one short paragraph per option (gain / pay / reverse), with facts marked checked or not checked.
   - `## Decision`: one sentence.
   - `## Because`: the deciding reasons, in priority order.
   - `## Second opinion`: what it argued and how you answered each point (adopted, rejected with reason, or deferred).
   - `## Consequences`: what becomes easier, harder or forbidden; follow-up work.
   - `## Revisit when`: the concrete signal that would reopen this.

   Put a status line under the title: `Status: accepted · Date: YYYY-MM-DD · Chunk: C<n>.<m>`. To change an accepted ADR, write a new ADR that supersedes it and mark the old one `Status: superseded by ADR-<nnnn>`. Never edit its decision in place.
8. **Add the ADR's purpose** to `docs/repo-graph/purposes.json` and regenerate the graph (repo-graph skill).
9. **Report the decision in two lines:** the decision, and the main reason. Then continue the work.

**Small reversible choices need no ADR** (a helper name, an internal file layout inside one module, a test fixture's shape). Decide, then put the reason in the commit's `Alternatives:` line.
