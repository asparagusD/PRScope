---
name: atomic-commit
description: "Use before every git commit in the prscope repo."
---

# Atomic commit

One logical change per commit: a feature and an unrelated fix are two commits. Never use a "wip", "misc", "updates" or "fix stuff" message.

1. **Standard checks green.** Run `python tools/dev.py verify`. Until verify exists, run `python tools/dev.py graph-check`. Copy the real output; you will quote it in step 9.
2. **Graph regenerated** if files were added, removed or renamed or their imports changed. Use the repo-graph skill: update `docs/repo-graph/purposes.json`, run `python tools/dev.py graph`, then `graph-check`.
3. **Tick `docs/PROGRESS.md`** for the subchunk, in this same commit.
4. **Stage explicit paths:** `git add <path> <path> …`. Never use `git add -A`, `git add .` or `git commit -a`.
5. **Review what is staged:**
   - `git diff --staged --stat`: are only the intended files there?
   - `git diff --staged`: read every line.
6. **Search the staged diff for anything that must not be published.** The repository is public, so a push publishes it for good. Look for:
   - tokens and secrets (`gh[pousr]_`, `github_pat_`, `sk-`, `AKIA`, `-----BEGIN`, `Bearer <value>`, passwords);
   - absolute paths, and usernames inside paths (`C:\Users\…`, `/home/…`, `/Users/…`);
   - internal hostnames and personal details (names, private email addresses).

   For example: `git diff --staged | grep -nEi 'gh[pousr]_|github_pat_|bearer [a-z0-9]|-----begin|/users/|/home/|\\users\\'`.

   If something is found, unstage it and fix it. **If one was ever pushed, stop and tell the user at once.** Never quietly remove it: the published copy stays published and may need revoking.
7. **Size check.** If the change is over ~200 changed lines, split it into commits a and b, each with its own message. Vendored and generated files don't count.
8. **Write the message in the exact format from CLAUDE.md:**
   - `<type>(<scope>): <imperative summary, ≤72 chars>`
   - `Chunk: C<n>.<m>`
   - What, Why, Alternatives, How verified, Notes.
9. **Content rules for the message:**
   - **Alternatives** has a real entry whenever a choice was made: what else was considered and why it lost.
   - **How verified** lists the commands with their real output (summary lines), plus the MCP evidence (server and what it showed) or `MCP: n/a`.
   - **Notes** carries versions, follow-ups and anything not verified, said plainly.
10. **Commit** with `git commit -F -` using a heredoc, so the format survives. End with the attribution line the session requires.
11. **Push.** Then confirm with `git status -sb` and `git ls-remote origin <branch>` that the remote matches.
