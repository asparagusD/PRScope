---
name: actions-security
description: "Use for any workflow, composite action or publishing code in the prscope repo."
---

# Actions security

PRScope runs on other people's pull requests. Its workflows must stay safe when the pull request is hostile.

1. **Never use `pull_request_target`,** in any workflow, example or documentation snippet.
2. **The analyze job (on `pull_request`):**
   - `permissions: contents: read` and nothing else;
   - `actions/checkout` with `persist-credentials: false`;
   - it never needs a secret.
3. **The publish job:**
   - runs on `workflow_run`, with only `pull-requests: write` and `actions: read`;
   - never checks out or executes pull-request code. A checkout there may only be the default branch, for PRScope's own code;
   - treats the downloaded artifact as hostile: it checks the size and file names before unzipping, then validates strictly against the report schema (types, lengths, enums, no unknown fields);
   - renders the comment itself from the validated data. It never posts Markdown taken from the artifact.
4. **Trust a pull-request number from an artifact** only after the API confirms that the pull request's current head SHA equals the triggering run's head SHA. Otherwise post nothing, and log why without the token.
5. **Never interpolate a `${{ … }}` expression into a `run:` script.** Pass values through `env:` and reference them as quoted shell variables (`"$VAR"`).
6. **Pin third-party actions by full 40-character commit SHA,** with the version in a comment. For example: `uses: actions/checkout@<sha> # v4.2.2`. Look up the SHA (github server or `gh api`); never invent it. Local actions are `uses: ./…`.
7. **The token appears only in an `Authorization` header.** Never in argv, a URL, a log line, an exception message or an artifact. Mask it if it is ever handled outside the HTTP layer.
8. **Find the comment by marker AND by author identity:** body starts with `<!-- PRSCOPE_REPORT -->`, and the author is the expected bot login with `type == "Bot"`. Update the oldest match and never touch other comments.
9. **Lint every workflow change.** actionlint and zizmor run in the standard checks (`python tools/dev.py workflows`, part of `verify`). Fix their findings. Never silence them with ignore comments or a loosened config, with one exception: ADR-0032's `dangerous-triggers` ignore on the `workflow_run:` trigger of a publish-only workflow, in exactly the shape `tools/workflow_rules.py` enforces. Any other ignore needs its own ADR first.
10. **Before committing a workflow change,** read the relevant docs.github.com page (mcp-usage skill) and quote the sentence the change relies on in "How verified". Typical topics: `workflow_run`, permissions, artifacts, comment size limits.
11. **Fork behaviour is part of every change's test plan.** On a fork PR, the analyze job gets a read-only token and no secrets, and publish must still be correct. Exercise it in the prscope-sandbox repository, never in someone else's.

Any exception to points 1–8 needs an ADR (decision-record skill) first. None is expected.
