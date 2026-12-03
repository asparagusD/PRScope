# Threat model and GitHub Actions security model

Status: design, C1.5. Every mitigation here is a requirement that later chunks implement and test. The "Proof" column names the test or gate. Citations: `SPEC §10.n`, `HC<n>` (CLAUDE.md), `A<n>` ([SPEC_AMENDMENTS.md](../SPEC_AMENDMENTS.md)), skills by name. Sources quoted were fetched on 2026-12-03:
- docs.github.com "Secure use reference" and "Events that trigger workflows";
- docs.python.org "Command line and environment" (3.15);
- git-scm.com `gitcli` (2.52);
- context7 `/python/cpython` `urllib.request`.

## 1. Assets

| Asset | Why it matters |
|---|---|
| **A1 The write-capable token** (`GITHUB_TOKEN` with `pull-requests: write` in the publish job) | With it, an attacker could post, edit or delete comments as the bot, or more if permissions are widened |
| **A2 Trust in the bot's comment** | Maintainers read it as PRScope's own analysis. A forged or misleading comment under the bot's name spends that trust |
| **A3 The reviewer's attention** | A noisy, alarming or wrong report wastes review time and teaches people to ignore it (HC3) |
| **A4 The runner** | CPU, memory and time on the maintainer's Actions minutes; the job's filesystem and environment |

## 2. Actors

| Actor | Capabilities |
|---|---|
| **Fork contributor** | Controls every byte of the PR: file names, contents, configuration, history, and **the workflow files in their branch**. Under `pull_request`, their changed workflow runs with a read-only token and no secrets. Checked, events page: "The `GITHUB_TOKEN` has read-only permissions in pull requests from forked repositories." They can add a workflow with the same `name:` as ours. |
| **Collaborator** | Has write access, so can push branches in the base repository and edit workflows. Trusted up to that access: PRScope does not try to defend against what they could do directly. Checked, Secure use: "Any user with write access to your repository has read access to all secrets configured in your repository." |
| **Compromised third-party action** | Code we run with whatever token the job holds. Checked, Secure use: "a compromise of a single action within a workflow can be very significant, as that compromised action would have access to all secrets configured on your repository, and may be able to use the `GITHUB_TOKEN` to write to the repository." |
| **Third-party commenter** | Anyone who can comment on the PR, including posting text that looks like our marker. |

## 3. Trust boundaries

```mermaid
flowchart LR
  pr[/"PR content<br/>(hostile bytes, paths, workflow)"/] -->|B1: git objects only, ast only| an["analyze job<br/>contents: read"]
  an -->|B2: report.json + explorer.html| art[("artifact<br/>(writable by PR workflow)")]
  art -->|B3: size, names, decompression cap, strict schema, four PR checks| pub["publish job<br/>actions: read, pull-requests: write"]
  pub -->|B4: token in Authorization header only| api[("GitHub REST API")]
  art -->|B5: escaped JSON, CSP, schema| exp["explorer page<br/>(reviewer's browser, offline)"]
  classDef hostile fill:none,stroke-dasharray:5 4
  class pr,art hostile
```
- **B1:** hostile data enters code that holds no write token.
- **B2:** the artifact is produced by a job the attacker's workflow may have replaced, so everything after B2 treats the artifact as hostile.
- **B3:** the only crossing into privilege.
- **B4:** the only place the write token is used.
- **B5:** report data meets a browser.

## 4. Threats

| Id | Threat | Concrete example | Mitigation in the design | Proof |
|---|---|---|---|---|
| T1 | Code execution through analysis | a module whose top level runs `os.system(...)`; a malicious `setup.py`; a `conftest.py` with a fixture that phones home | PRScope never imports, executes or installs analysed code; `ast.parse` on bytes is the only consumer (HC1, SPEC §10.1). It never runs `pip install .`, `pytest`, `setup.py`. Blobs are read from git objects, never a working tree (A18) | `static-only` AST scan of `src/prscope` in `verify` (C2.2, SPEC §11); a hostile fixture whose modules would write a sentinel file asserts the file never appears (C4, G2); C13.3 review (G8) |
| T2 | PR files land on PRScope's import path | a PR adds `prscope/__init__.py` or `sitecustomize.py` at the repository root | PRScope runs as `python -I` from `$RUNNER_TEMP`, never from the checkout (A19). Checked, cmdline docs: `-I` "also implies -E, -P and -s options" and "does not prepend the potentially unsafe path `sys._path0` to `sys.path`, and ignores all PYTHON* environment variables" | sandbox fixture with a root `prscope/__init__.py` that raises; the run must succeed (C8.6, G6) |
| T3 | Option injection into git | a ref or path argument beginning with `-`, e.g. a file named `--output=/tmp/x.py` | Only validated hex SHAs are passed as revisions (`^[0-9a-f]{40}$` or 64, SPEC §10.5). Paths are never passed as arguments; they arrive as `-z` output and are looked up by blob id. `--end-of-options` precedes revisions. Checked, gitcli: "You can use `--end-of-options` for this". Argument lists only, `shell=False`, one runner module (static-only 5) | runner unit tests reject non-hex and dash-leading values; fixture file named `--output=x.py` (C3, G1) |
| T4 | Shell injection in a workflow | `run: echo "${{ github.event.pull_request.head.ref }}"` with a branch named `$(curl …)` | No `${{ }}` inside `run:` anywhere; values pass through `env:` and are quoted `"$VAR"` (actions-security 5). Checked, Secure use: "the preferred approach to handling untrusted input is to set the value of the expression to an intermediate environment variable" | actionlint and zizmor in `python tools/dev.py workflows`, part of `verify` (C2.5, C8.5, G6) |
| T5 | Hostile characters in paths | a file named ``we`ird|<b>@user.py``, `x\n## Fake.py`, `<!-- PRSCOPE_REPORT -->.py`, `"';.py` | NUL-separated git parsing. `RepoPath` rejects control characters, so a newline gives `path-rejected` and the file is skipped, visibly. Every output escapes (A14): Markdown HTML-escapes, wraps in `<code>`, `|` → `&#124;`, `@` → `&#64;`. The marker cannot be forged because `<` is escaped and our body always starts with the real marker | SPEC §11 escaping fixture plus the marker and newline names; golden comment (C8.2, G6) |
| T6 | Symlink escape | `src/secrets.py → /etc/passwd`, or `→ ../../.git/config` | Tree entries with mode 120000 (symlink) or 160000 (submodule) are dropped with `symlink-skipped` or `submodule-skipped` before any read. Nothing is resolved on a filesystem (A18, static-only 8) | hostile fixture with both kinds (C3, G1) |
| T7 | Parser bomb | 100,000 nested parentheses; a 900 MB file; NUL bytes; 5,000 imports in one file | Size comes from `ls-tree -l` before any read (`max_file_bytes`). The parse catches `SyntaxError`, `ValueError`, `RecursionError`, `MemoryError` and `UnicodeDecodeError`, each becoming a diagnostic (SPEC §10.6). Depth is checked with an iterative walk, and there are `max_imports_per_file` and `max_total_parse_bytes`. The job has `timeout-minutes` | hostile fixtures (C4, G2); C13.2 benchmarks (G8) |
| T8 | Forged artifact | a fork PR edits the analyze workflow (or adds one with the same `name:`) to upload a report with arbitrary Markdown, another PR's number, 2 GB of data or `../` entry names | The publish job checks the artifact's size and entry names before unzipping, reads only `report.json` by name, streams it with a hard cap on decompressed bytes, accepts only stored or deflate entries, and never trusts declared sizes or extracts (ADR-0012). It validates strictly (types, enums, caps, no unknown fields) and renders Markdown itself, never posting text from the artifact (actions-security 3). It trusts the PR number only after §5.4's checks. **Residual:** an attacker can make the bot post a well-formed but fabricated report on **their own** PR. The comment footer links the analyze run, and maintainers can re-run it. This is accepted and documented in the README | publish tests with forged artifacts: oversize, extra field, `../` name, other PR number, mismatched SHA or repository (C8.4, G6); fork run in the sandbox (C8.6) |
| T9 | PR hides itself through configuration | the PR adds `exclude = ["**"]` or zero weights to `pyproject.toml` | Configuration comes from the merge-base (A7). The head's `[tool.prscope]` is compared, and differences become the `config-changed-in-pr` finding listing the keys. Weights must sum to 100 or are rejected (RISK_MODEL.md §8) | fixture that edits the config (C7.5, G5) |
| T10 | Marker hijack | a user comments `<!-- PRSCOPE_REPORT -->` first, hoping the bot edits or deletes it, or treats it as ours | A comment is a candidate only if its body starts with the marker, the author login equals `comment_author`, **and** the author's `type` is `"Bot"` (A22). The oldest candidate is updated; other comments are never touched | fake HTTP layer tests: other author, `type: User`, same login text (C8.4, G6) |
| T11 | Token leakage | the token in a log line, an exception message, `argv`, an artifact, or sent to another host on an HTTP redirect | The token is read from the environment only inside `github/`. It is never in argv (no `curl`, no git credential) and never logged; exceptions are logged without the request. It is attached with `add_unredirected_header`, and redirects are refused except the artifact download, which follows the redirect *without* the header. Checked, context7 `urllib.request`: headers from `add_header` "are also added to redirected requests", while `add_unredirected_header` adds "a header that will not be added to a redirected request". The base URL must be https and comes from `GITHUB_API_URL` | log-capture tests with a sentinel token; redirect test (C8.4, G6); C13.3 (G8) |
| T12 | Script break-out in the explorer | a path containing `</script>` (e.g. dir `a<`, file `script>b.py`, so the string holds `a</script>b.py`), or U+2028 | The JSON is embedded with `<`, `>`, `&`, U+2028 and U+2029 escaped as `\u` sequences, inside `<script type="application/json">`. It is read via `textContent` and `JSON.parse`, then schema-validated. A CSP with `default-src 'none'` and hashed scripts is set (A14) | Playwright fixture with these names checks for no console error and no extra script element (C10.8, G7); C13.3 |
| T13 | Hostile links | a path rendered as `href="javascript:…"`, or a look-alike domain | Neither the explorer nor the comment ever builds a URL from a report string. The explorer links only to internal anchors by index. The comment's only link is to the analyze run, built from the validated repository and a numeric run id | design-review rule plus a test grepping for `href` bindings (C10); golden comment (C8.2) |
| T14 | Supply chain | a moved tag on an action we use; a typosquatted or confused dependency | Third-party actions are pinned by full SHA. Checked, Secure use: "Pin references to actions to a commit SHA… they would need to generate a SHA-1 collision". Users pin our actions by SHA (A13). There are zero runtime dependencies, and both actions install PRScope from their own source without pip, so nothing is resolved from PyPI at run time (A10, ADR-0012). A gate fails on `pip install` under `actions/`. Dev and web dependencies are locked with hashes and follow the two-week rule (HC8) | zizmor unpinned-uses check in `verify` (G6); lockfile check (C2.1) |
| T15 | Resource exhaustion | a PR with 1,000,000 files, or 20,000 tiny modules in a chain | `max_files` is counted from `ls-tree` before any blob is read; `git_timeout_seconds` per call; the iterative BFS is O(V + E); report and list caps; `timeout-minutes` on both jobs | the C13.2 benchmark with a generated 100,000-entry tree; 5,000-module budget (G8) |
| T16 | Compromised action in the privileged job | an action in the publish job exfiltrates the write token | The publish job runs only our composite action and the runner's Python. The artifact is downloaded through the REST API by our own `github/` code, not by a third-party action. No cache is used in either job. Checked, Secure use: privileged triggers "share the same cache of the main branch" | workflow review in C8.5; zizmor (G6) |
| T17 | Stale or out-of-order publish | the publish run for push 1 finishes after push 2's | Post only if the PR's current head SHA equals the run's head SHA (A20). The publish concurrency group is per head repository and branch, without cancelling | publish unit test; double push in the sandbox (C8.6, G6) |
| T18 | Attention abuse | a report that cries wolf, or a huge comment | Wording rules (A15, honest-impact 6), list caps, collapse, `comment_char_budget`, the quoted definition paragraph (RISK_MODEL.md §1) | forbidden-words grep; golden sizes (C8.2, G6) |

## 5. The GitHub Actions security model

### 5.1 The two workflows

`OWNER/prscope` and `<sha>` are placeholders. C8.5 fills in real full-length SHAs, looked up, never invented (actions-security 6).

```yaml
# .github/workflows/prscope-analyze.yml: hostile input, no write permission
name: PRScope analyze
on:
  pull_request:
    types: [opened, synchronize, reopened]
permissions: {}
concurrency:
  group: prscope-analyze-${{ github.event.pull_request.number }}
  cancel-in-progress: true
jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: OWNER/prscope/actions/analyze@<sha> # v0.1.0
```
```yaml
# .github/workflows/prscope-publish.yml: privileged, never touches PR code
name: PRScope publish
on:
  workflow_run:
    workflows: [PRScope analyze]
    types: [completed]
permissions: {}
concurrency:
  group: prscope-publish-${{ github.event.workflow_run.head_repository.full_name }}-${{ github.event.workflow_run.head_branch }}
  cancel-in-progress: false
jobs:
  publish:
    if: github.event.workflow_run.event == 'pull_request'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: read          # list and download the triggering run's artifact
      pull-requests: write   # create or edit the one comment
    steps:
      - uses: OWNER/prscope/actions/publish@<sha> # v0.1.0
```
- **Top-level permissions.** `permissions: {}` at the top level means any job added later starts with nothing.
- **Expressions.** `${{ }}` appears only in `concurrency` and `if:`, never in `run:` (T4).
- **Checked since C1.5 (REST docs).** Creating and updating issue comments accept the "Pull requests" repository permission (write), and listing and downloading artifacts need "Actions" (read). **Not checked:** whether `GET /repos/{repo}/pulls/{n}` needs Contents read. If the public sandbox shows it does, publish gains `contents: read` and still never checks out (ADR-0012).

### 5.2 What each job checks out and runs

| Job | Checks out | Runs | Never |
|---|---|---|---|
| analyze | `actions/checkout@<sha>` of `pull_request.head.sha` into `$GITHUB_WORKSPACE/.prscope/repo`, with `fetch-depth: 0` and `persist-credentials: false`. This is used only as a git object store; git runs with PR attributes and user config isolated (ADR-0002) | pinned `actions/setup-python@<sha>` with an explicit minor (ADR-0001); PRScope from the action's own source through a pip-less venv and a `.pth` file, never from PyPI (ADR-0012); run as `python -I`, with the working directory `$RUNNER_TEMP` and `--repo-root` pointing at the object store; then `actions/upload-artifact@<sha>` for `prscope-report` and `prscope-explorer`, and a write to `$GITHUB_STEP_SUMMARY` | install, import or run anything from the PR; use a cache; hold a secret |
| publish | **nothing**: there is no `actions/checkout` | pinned `setup-python`, then PRScope from the action's source through a pip-less venv. It lists the run's artifacts and downloads `prscope-report` through the REST API (`actions: read`), validates, verifies the PR (§5.4), renders and posts | check out, download or execute PR code; post text taken from the artifact; use any third-party action other than the pinned `setup-python`; run `pip install` |

The workflow file comes from the default branch. Checked, events page: `workflow_run` "will only trigger a workflow run if the workflow file exists on the default branch." A PR therefore cannot change what the publish job does, only what it is fed (T8).

### 5.3 Why `pull_request_target` is never used

`pull_request_target` runs with a write token in the base repository's context. A workflow that also checks out the PR's head gives hostile code that token, which is the "pwn request" pattern.
- **GitHub's own advice.** Checked, Secure use: "Avoid using the `pull_request_target` workflow trigger if it's not necessary. For privilege separation between workflows, `workflow_run` is a better trigger."
- **We don't need it.** The split in §5.1 gets fork comments without it (actions-security 1, SPEC §10.4).
- **The same caution covers `workflow_run`.** Checked, Secure use: "Workflows triggered on `workflow_run` should treat artifacts uploaded from other workflows with caution", which is T8's design.

### 5.4 Finding the PR without trusting the artifact

The artifact carries `pull_request.number`, but under B2 that is just a claim. The publish job trusts it only if **all** of these hold, using the API with its own token:
1. `github.event.workflow_run.event == "pull_request"`, and the run's `conclusion` is `success`, or `failure` with an `incomplete` report (A21).
2. `GET /repos/{repo}/pulls/{number}` returns an open PR whose `head.sha` equals `workflow_run.head_sha`.
3. That PR's `head.repo.full_name` equals `workflow_run.head_repository.full_name`, and its `head.ref` equals `workflow_run.head_branch`.
4. The report's own `pull_request.head` equals `workflow_run.head_sha`.

**Why check 3.** Checks 2 and 4 alone can be fooled. An attacker could open a PR from a branch pointing at a victim PR's head commit, so the SHA would match, and their forged artifact would land on the victim's PR. Check 3 binds the artifact to the attacker's own fork and branch.

**On failure.** If any check fails, the job posts nothing, logs which check failed (never the token) and exits 0. We do not rely on `workflow_run.pull_requests`: the webhook reference pages read do not document its contents for forks (not checked), and the four checks make it unnecessary.

### 5.5 Simple mode (SPEC §7's single workflow)

This is one job on `pull_request` with `contents: read` and `pull-requests: write`, which analyzes and publishes. It gives up:
- **comments on fork PRs:** the token is read-only there (checked, events page), so the report reaches the job summary only;
- **privilege separation for same-repository PRs:** one job holds hostile data and a write token at once, so any future analysis flaw (T1, T2) would hold that token.

It is documented only for repositories where fork PRs cannot run, or where the admin option "Send write tokens to workflows from pull requests" is off (checked, workflow syntax page), and never as the default (A2, ADR-0012).

### 5.6 What a maintainer must not change
- Must not switch either trigger to `pull_request_target`, or add a checkout of `workflow_run.head_sha` to the publish workflow.
- Must not widen `permissions` beyond §5.1, or remove `permissions: {}` at the top level.
- Must not replace the `@<sha>` pins with tags or branches.
- Must not add steps to the analyze job that install or run the project (tests, linters, `pip install .`). They belong in a separate workflow.
- Must not interpolate `${{ }}` event fields into `run:`.
- Must not rename `PRScope analyze` without updating `workflows:` in the publish workflow. Otherwise the publish workflow silently stops.

## 6. Out of scope
- **A malicious maintainer, or anyone with write access.** They can change the workflows and the configuration directly (actor table).
- **A compromised GitHub** (Actions, the API, runner images, artifact storage) and a compromised `actions/*` repository at a pinned SHA.
- **Flaws in CPython's parser** or in git. We bound inputs and catch errors, but we cannot defend against a parser that executes code.
- **Self-hosted runners.** PRScope documents GitHub-hosted runners only. Checked, Secure use: "self-hosted runners should almost never be used for public repositories".
- **Denial of service against GitHub itself**, and quota exhaustion in the maintainer's account beyond `timeout-minutes`.

## 7. README summary: security model

> **Security model.** PRScope reads pull requests and treats everything in them as hostile.
> - **It never runs your code.** Python files are read from git objects and parsed with `ast`. Nothing from the pull request is imported, installed or executed, and PRScope itself runs in Python's isolated mode from outside the checkout.
> - **Two workflows, split by privilege.** *PRScope analyze* runs on `pull_request` with `contents: read` only and uploads a `report.json` artifact. *PRScope publish* runs on `workflow_run` from your default branch with `pull-requests: write` and `actions: read`. It never checks out the pull request; it validates the artifact strictly, renders the comment itself, and posts only after confirming through the API that the report belongs to that pull request's current head, repository and branch.
> - **No `pull_request_target`, no secrets, no server.** Fork pull requests get a comment without either. The only network calls go to your GitHub API with the workflow's own token, which is sent only in an `Authorization` header and never logged or sent on redirects.
> - **Pinned.** Use our actions by full commit SHA. Every third-party action we use is pinned the same way.
> - **Hostile names are safe.** Paths are parsed NUL-separated, symlinks and submodules are skipped, and every string is escaped for its output (Markdown, HTML, JSON in HTML, logs). A file name cannot inject markup, mention anyone or forge our marker.
> - **Configuration from the base.** Settings come from the merge-base, so a pull request cannot lower its own score; edits to them are reported.
> - **What it does not protect against:** maintainers with write access, a compromised GitHub, and a fork author making the bot post a fabricated report on their *own* pull request (each comment links the run that produced it).
> - **Reporting.** Report vulnerabilities privately as described in `SECURITY.md`.
