# ADR-0065 The footer links its commits from the publishing job's own repository

Status: accepted · Date: 2026-12-08 · Chunk: C13.5 · Supersedes ADR-0064 decision 6

## Context
ADR-0064 printed the full base and head ids bare, relying on GitHub to autolink them, because docs.github.com ("Autolinked references and URLs") says a commit SHA in a comment becomes a link to the commit in that repository. Checked on the sandbox, 2026-12-08: in PR 23, the comment's `body_html` from the issue-comments API (`application/vnd.github.full+json`) has no link on either id. The Markdown API (`POST /markdown`, `mode=gfm`, `context` set to the sandbox) does link the same body. So the comment GitHub stores does not autolink what PRScope posts. The second opinion's other point still stands: a link must never be built from a report field (HC2), and a `github.com` link is wrong on GitHub Enterprise Server.

## Options and tradeoffs
- **(a) Keep bare ids.** Pay: the 80 characters buy no link (checked). Rejected.
- **(b) Build links from the publishing job's context.** `Context.repository` is checked against `REPOSITORY` from `GITHUB_REPOSITORY`. Links are built only when `GITHUB_API_URL` is github.com's, as ADR-0047 does for the explorer line, and the renderer checks the slug again (no dot segments). Gain: a working link where it can be right. Pay: local `analyze --markdown` and the job summary print short ids without links. Reverse: one argument.
- **(c) Build links from `report.json`'s `repository`.** Rejected: an artifact field (ADR-0064, HC2).

## Decision
Option (b). `markdown.render(..., repository=...)` links the short ids `[<code>abc1234</code>](https://github.com/<slug>/commit/<full id>)`. `publish` and `publish-run` pass the job's repository on github.com, and pass nothing anywhere else.

## Because
1. Security: the slug comes from the job and is checked twice. The id must be 40 or 64 lowercase hex characters, so it is never report text.
2. Honest results: the link opens the commit the report was made from.

## Second opinion
Not asked again. This is the second opinion's own fallback for ADR-0064 decision 6 ("take the repository from the publish context, as ExplorerLink does … only on github.com"), adopted after the check above failed.

## Consequences
- The goldens and the job summary keep short ids without links.
- `tests/publish/test_run.py` covers the link on github.com and its absence on another API host.

## Revisit when
- GitHub autolinks bare ids in an API-posted comment (re-check `body_html`).
- PRScope supports GitHub Enterprise Server links.
