# Security

PRScope reads other people's pull requests and posts a comment with a token that can write to pull requests. This page says how to report a problem, how PRScope keeps that safe, and what you must not change when you install it.

## Reporting a vulnerability

Please report privately, never in a public issue or pull request.

- Use GitHub's private vulnerability reporting: the **Security** tab of this repository, then **Report a vulnerability**.
- Say what an attacker controls (a pull request's files, paths, branch name or workflow; an artifact; a comment), what they gain, and the PRScope commit you tested.
- A proof of concept against your own repository or a fork you own is welcome. Please do not test against repositories you do not own.

You will get an answer within 7 days. A confirmed problem is fixed on `main`, a release follows, and the advisory names you unless you ask otherwise. PRScope is maintained by one person and has no bounty.

Supported versions: the latest release. Before v0.1.0, `main` only.

## The security model in one page

The full model, threat by threat, is [docs/architecture/THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md); the review that checked it against the code is [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md).

**Everything from a pull request is hostile:** file contents, paths, branch names, titles, its workflow files, and every artifact its run uploads.

1. **PRScope never runs the code it analyses.** It reads files from git objects and parses them with `ast`. It never imports, installs or executes anything from the pull request (no `pip install .`, no tests, no `setup.py`). It runs as `python -I` from outside the checkout, so files in the pull request cannot land on its import path. The only subprocess is git, called with argument lists, hex commit ids after `--end-of-options`, a clean environment and the pull request's `.gitattributes` ignored.
2. **Two workflows, split by privilege.**
   - *PRScope analyze* runs on `pull_request` with `contents: read` only. It holds no secret and uploads `report.json` and the explorer as artifacts.
   - *PRScope publish* runs on `workflow_run`, from your default branch, with `actions: read` and `pull-requests: write`. It checks out nothing.
   - `pull_request_target` is never used.
3. **The artifact is treated as forged until proven otherwise.** The publish job downloads it with its own code, refuses odd zip entries and caps what it reads, and validates `report.json` strictly: exact types, enums, caps, no unknown field, and every value it prints held to a number, a fixed word or an escaped path. It renders the comment itself; no text from the artifact is posted as Markdown.
4. **The report is tied to its pull request through the API**, never through the artifact: the analyze workflow's path, a configured base branch, the run's head commit, head repository and branch must all match the open pull request, and the head is read again right before every write. A pull request that changes `.github/` (or any other protected path you add) gets only a fixed notice, because it could have replaced the analyze workflow.
5. **The token** is read only by PRScope's HTTP layer, sent only in an `Authorization` header to your GitHub API over https, never on a redirect, and never logged.
6. **Every output escapes.** Paths cannot inject Markdown, mention anyone, or forge the comment marker; the explorer embeds the report as escaped JSON under a Content-Security-Policy of `default-src 'none'` and makes no network request.
7. **Pinned.** Every third-party action is pinned by full commit SHA. PRScope has no runtime dependencies, and both actions install it from their own directory without pip or a package index.

**Not protected against:** anyone with write access to your repository, a compromised GitHub, analysis on base branches you have not listed, and the residual risks the threat model names (T8, T17).

## What a maintainer must not change in the workflows

These keep the model above true. Each one, if changed, gives hostile code a write token or lets a forged report through.

- Never switch either workflow to `pull_request_target`, and never add `actions/checkout` (of anything) to the publish workflow.
- Keep `permissions: {}` at the top of both workflows; give analyze only `contents: read` and publish only `actions: read` and `pull-requests: write`.
- Pin our actions and every other action by full commit SHA, never by a tag or a branch.
- Never add steps to the analyze job that install or run the project (tests, linters, `pip install .`); put those in a separate workflow.
- Never put a `${{ }}` expression inside a `run:` script; pass values through `env:` and quote them.
- Keep `analyze-workflow-path` equal to the analyze workflow's real path, and rename `PRScope analyze` only together with `workflows:` in the publish workflow (otherwise publishing silently stops).
- `protected-paths` adds prefixes to `.github/`, which is always protected. If your analyze workflow runs a local action or script outside `.github/`, add its folder.
- Use GitHub-hosted runners. Never run these workflows on a self-hosted runner in a public repository.
