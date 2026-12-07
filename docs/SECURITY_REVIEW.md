# Security review, C13.3 (2026-12-07)

The pre-release security review of PRScope at aedd4f9 (the end of C13.2), its fixes (C13.3a to C13.3e) and the evidence. The threat model is [architecture/THREAT_MODEL.md](architecture/THREAT_MODEL.md); the reporting policy and the one-page model are [../SECURITY.md](../SECURITY.md).

**Result.** No finding gave code execution, a token leak or a write to the wrong pull request. Five findings were fixed, each in its own commit:
- **C13.3a, 11d8093.** A forged artifact that got past the protected-path gate could put links, images, @mentions and fake headings in the bot's comment: three fields were free text in the validator and printed raw.
- **C13.3b, 6addabb.** A renderer crash left an older head's comment on show.
- **C13.3c, 90a8808.** The `protected-paths` input replaced `.github/` instead of adding to it.
- **C13.3d, 17f49f9.** A head moved away and back during the files read passed the gate.
- **C13.3e, f8f99e1.** The examples users copy pinned a publisher from C8.

Four residuals are recorded as issues #23 to #26.

## 1. The threat model, row by row

"Verified" means a test or a recorded run proves the mitigation as built; "partly" means part of it is proved and the rest is named; "not verified" means nothing proves it. Functions are named as `file: function`.

| Id | Mitigation as implemented | Proof | Status |
|---|---|---|---|
| T1 code execution | `git/snapshot.py: Snapshot` reads blobs through `cat-file --batch`; `analysis/parser.py` is the only consumer (`ast.parse` on bytes); nothing imports, installs or runs analysed code. `tools/check_static_only.py` bans eval/exec/compile/`__import__`/importlib loaders/runpy/os.system/popen/exec*/spawn* across src/prscope, subprocess outside `git/runner.py`, network outside `github/`, env outside `cli.py` and `github/context.py` | `tests/integration/test_gate_g2.py::test_tripwire_code_is_never_imported_or_run` (setup.py, conftest.py, sitecustomize.py, usercustomize.py, prscope/__init__.py, a .pth file, each writes a sentinel if run); static-only in every verify; fresh-eyes grep this review (§3) | verified |
| T2 PR files on the import path | both actions build a venv without pip, write `prscope.pth` pointing at the action's own `src`, and run `python -I` with `working-directory: ${{ runner.temp }}` (`actions/analyze/action.yml`, `actions/publish/action.yml`) | `tests/test_install.py::test_isolated_mode_imports_prscope_through_a_venv_pth`; G2 tripwire; sandbox PR 13 (planted `prscope/__init__.py` and `sitecustomize.py`, analyze run 47260813374 success, message absent) | verified |
| T3 option injection into git | `git/runner.py: Git` takes argument lists only (`shell=False`), refuses NUL in arguments, checks revisions against the hex pattern and refuses dash-leading ones before git runs, puts `--end-of-options` before revisions; paths arrive only as `-z` output. One exception to the old wording: the constant `pyproject.toml` is passed after `--` in `git/snapshot.py` (a literal, not PR data) | `tests/unit/git/test_runner.py::test_option_like_or_malformed_revisions_are_refused_before_git_runs`, `test_arguments_must_be_a_list_of_str_without_nul`; `tests/integration/test_gate_g1.py::test_option_like_or_spaced_refs_run_no_git_at_all`, `test_no_path_is_ever_part_of_a_shell_string`; hostile-paths golden (`--output=x.py`) | verified |
| T4 shell injection in a workflow | no `${{ }}` in any `run:`; values go through `env:` and are quoted. `tools/workflow_rules.py: check_text` enforces it in verify | `tests/tools/test_workflow_rules.py`; this review: an independent YAML parse of all 10 workflow and action files, 18 run scripts, 0 expressions; zizmor and actionlint clean | verified |
| T5 hostile characters in paths | `model/paths.py: RepoPath` (strict UTF-8, no control characters, so a newline gives `path-rejected`); NUL-separated git output (`git/changes.py`); `reporting/escape.py: code` (every ASCII punctuation except `/` and `-` as a numeric reference, invisible characters made visible) for every path, module, version and SHA in the comment and job summary | `tests/unit/reporting/test_escape.py`; `tests/integration/test_gate_g1.py::test_hostile_paths_round_trip_byte_for_byte`; `tests/golden/hostile-paths/`; sandbox PR 6 (`body_html`: 0 mentions, 0 links); this review's hostile-paths run through comment, summary and explorer (§3) | verified; residual: printable-but-blank characters and homoglyphs can make two paths look alike (spoofing, not injection; issue #25) |
| T6 symlink escape | tree entries 120000 and 160000 dropped with `symlink-skipped`/`submodule-skipped` before any read (`git/snapshot.py`); nothing touches a filesystem path | `test_gate_g1.py::test_a_symlink_to_etc_passwd_is_never_opened`, `test_no_content_is_read_from_the_working_tree` | verified |
| T7 parser bomb | `ls-tree -l` sizes against `max_file_bytes` before reads; `analysis/parser.py` catches SyntaxError, ValueError, RecursionError, MemoryError, UnicodeDecodeError, OverflowError; iterative depth walk against `max_ast_depth` 1,000; static-only bans recursive AST helpers in analysis/ and model/; `max_imports_per_file`, `max_total_parse_bytes`; `timeout-minutes` | `tests/unit/analysis/test_parser.py`; `test_gate_g2.py::test_the_depth_limit_holds_through_the_pipeline`; G2's 18 nesting shapes at 100,000 levels | verified |
| T8 forged artifact | `github/artifacts.py: find, report_from_zip` (the triggering attempt's name only, at most 4 plain entry names, stored or deflate, capped streaming read, nothing extracted); `reporting/validate.py: check` (strict types, enums, caps, no unknown key, and, since C13.3a, every evidence value, factor detail and flag the comment prints held to a number or a fixed word); `reporting/markdown.py` renders, and since C13.3a re-reads those values as numbers or words; `github/run.py: decide` (workflow path, base branch, report head, conclusion, checks 2 and 3, `_changes_protected` with `.github/` always protected since C13.3c) | `tests/publish/test_run.py` (zip rules, zip bomb, other workflow path, report head, protected paths, file cap, no valid artifact); `tests/unit/reporting/test_validate.py` (hostile set, mutation corpus, C13.3a free-text cases); `test_markdown.py::test_free_text_the_validator_would_refuse_still_renders_inert`; sandbox forged-artifact drills (G6 and this review, §3) | partly: fork PRs not run with a real fork (no second owner); the A → B → A race on the files read is closed by C13.3d while a push moves `updated_at` (checked); a check bound to the commits is issue #23 |
| T9 config hides the PR | `config.py` reads `[tool.prscope]` from the merge-base; head differences become `config-changed-in-pr`; weights must sum to 100 | `tests/integration/test_config_fixtures.py`; sandbox case g (PR 7) | verified |
| T10 marker hijack | `github/publisher.py: _is_ours` (body starts with the marker, login equals `--author`, `user.type == "Bot"`); the oldest match is edited | `test_publisher.py::test_a_strangers_marked_comment_is_ignored`, `test_a_comment_that_only_contains_the_marker_is_not_ours`, `test_two_of_ours_edit_the_oldest_and_leave_the_other`; sandbox PR 8 (G6) and this review (§3) | verified |
| T11 token leakage | `github/context.py: Token` (hidden in repr/str/format); `github/client.py: Client._send` attaches it with `add_unredirected_header`, refuses redirects, `fetch_without_token` follows the artifact 302 without it, pagination pinned to the origin; `context.api_url` https only, no userinfo/query/fragment | `test_publisher.py::test_the_token_is_only_in_the_authorization_header`, `test_a_redirect_is_refused_and_the_other_host_sees_nothing`, `test_a_next_link_to_another_host_is_refused`, `test_the_token_never_appears_in_logs_errors_or_reprs`, `test_plain_http_needs_the_loopback_test_switch`; logs of the last five runs: 0 token patterns in 3,391 lines | verified |
| T12 script break-out in the explorer | `reporting/html.py: escape_json` (`<`, `>`, `&`, U+2028, U+2029 as `\u` escapes) inside one `application/json` block, the template checked for exactly one; the page reads `textContent`, `JSON.parse`, then `web/src/explorer/data/check.ts`; CSP `default-src 'none'` with hashed script and style | `tests/unit/reporting/test_html.py`; `python tools/dev.py explorer-browser` (hostile report: no request, CSP holds, names as text) in every verify; this review's chrome-devtools check (§3) | verified |
| T13 hostile links | the comment builds one URL (`markdown.ExplorerLink`, from the validated repository slug and a numeric run id); the explorer builds one (`web/src/explorer/link.ts: githubFileUrl`) | `web/src/explorer/links.test.ts`, `link.test.ts`; `test_run.py::test_no_footer_link_off_github_com`, `test_a_run_id_must_be_plain_digits` | verified |
| T14 supply chain | third-party actions pinned by SHA; zero runtime dependencies; both actions install from their own source without pip; `uv.lock` with hashes and `exclude-newer = "14 days"`; `package-lock.json`, `npm ci --ignore-scripts` | this review: all 7 third-party pins resolve to their tags; `npm audit` 0, `npm audit signatures` 496 verified; `pip-audit` 0 known vulnerabilities; the wheel holds only `prscope/` (§4) | verified |
| T15 resource exhaustion | `max_files` from `ls-tree` before reads; `git_timeout_seconds`; iterative BFS; report and list caps; `timeout-minutes` | C13.2: 5,000 modules in 4.273 s on CI (`bench` job); the 50,000-file drill (20,000 analysed, a lower-bound score). The 100,000-entry tree was not run | partly |
| T16 compromised action in the privileged job | publish runs only the pinned setup-python and PRScope's own code; no checkout, no cache | `tools/workflow_rules.py` (no checkout in a workflow_run workflow or the publish action); publish run logs (setup-python, then `publish-run`; no checkout) | verified |
| T17 stale or out-of-order publish | `github/run.py: still_head` before every write attempt; `publisher.publish` never writes late (ADR-0060); concurrency group by head repository id and head SHA with the default queue (ADR-0063) | `test_run.py::test_a_push_during_the_publish_run_means_no_write`, `test_publisher.py::test_the_head_is_checked_again_before_a_retried_write`; sandbox PR 16 | verified; residuals: ADR-0060's round trip and the author-triggered suppression (ADR-0063, issue #24) |
| T18 attention abuse | wording rules, caps, collapse, `comment_byte_budget`, the definition paragraph | forbidden-words check, golden sizes, `test_a_body_at_the_byte_budget_is_posted_and_one_byte_more_is_not` | verified |

## 2. The built-in security review and the second opinion

**Method.**
- **The built-in review.** Claude Code's `/security-review` reviews the current branch's diff. The brief asked for the whole diff since the repository began, so its method (find candidates, filter false positives, keep only confidence ≥ 8 of 10) was run by a subagent over every tracked file.
- **The second opinion.** It was given the publish action, the validator, the escaper, the git runner and `html.py`, with one instruction: break them. It returned seven attacks and a verdict per file, and then argued against each fix decision (ADR-0062, ADR-0063).

**Every finding answered:**

| Finding | From | Answer |
|---|---|---|
| Free text in evidence values (`line`, `diagnostic`), flag subjects and factor details reaches the comment unescaped (Markdown injection under the bot's name) | both | **Fixed, C13.3a.** Reproduced first: the pre-review code accepted a forged report and rendered its link and heading (sandbox drill below). The validator holds every value the comment prints as a word or a number to exactly that; the renderer re-reads them as such |
| The `protected-paths` input replaces `.github/`, so following ADR-0017's own example disables the T8 gate | second opinion | **Fixed, C13.3c**, ADR-0062: `.github/` is always protected, and the input only adds prefixes |
| A → B → A on the head during the files read passes `still_head` (ABA race on the T8 gate) | second opinion | **Fixed, C13.3d**, ADR-0063: the write requires the pull request's `updated_at` unchanged since the files were judged, or the files judged again. The sandbox showed that a push, a force-push back and a comment each move `updated_at`. A check bound to the commits is issue #23 |
| A crash while rendering a forged report (Unicode digits, missing details) exits 1 and leaves an older head's comment | second opinion | **Fixed, C13.3a** (no crash) and **C13.3b**: a renderer failure posts the trusted notice and fails the job |
| The examples pin `e72edc2` (C8), which lacks the C13.2 and C13.3 publish fixes | second opinion | **Fixed, C13.3e**: pinned to 17f49f9; `dev.py workflows` refuses a pin older than `EXAMPLE_PIN_FLOOR` |
| Under the default queue, one fork's pull requests at the same commit can cancel one another's pending publish, so an older head's comment stays on show | second opinion, on D2 | **Residual, issue #24.** `queue: max` is rejected by actionlint 1.7.12, the newest release; per-run and branch-keyed groups trade it for other faults (ADR-0063). The stale comment names its head on its first line |
| `queue: max` is in THREAT_MODEL §5.1 and ADR-0017 but not in the workflows | second opinion | **Documents fixed**: ADR-0063 supersedes ADR-0017 decision 8's queue clause, and §5.1 matches the shipped workflows. The reviewer's doubt that the key exists was wrong: docs.github.com documents it |
| Blank-rendering characters and homoglyphs in paths (spoofing, not injection) | second opinion | **Residual, issue #25**. Every path stays escaped inside `<code>` |
| "Paths are never passed as arguments" (T3) is not literally true: `pyproject.toml` is passed after `--` | second opinion | **Wording fixed** in T3. It is a constant, not pull-request data |
| `escape.plain` is unused, and its claim that `&#64;` stops a mention is unverified | second opinion | **Follow-up, issue #26.** Nothing relies on it; `code()` is used everywhere |
| Explorer footer: a won race would have the bot point reviewers to a forged `explorer.html` | second opinion, on D3 | **Stated in T8 and T13** as part of the residual. Removing the footer was rejected, because C13.3d closes the race the footer depended on |
| Git runner, `html.py`, artifact handling, token handling, marker identity, workflow expressions | both | **Held.** Each path was read end to end; the evidence is in §1 (T3, T4, T10, T11, T12) |

## 3. Fresh-eyes checks

- **Static-only.**
  - `tools/check_static_only.py`: "static-only OK: 63 files, 0 offenders".
  - A separate grep over `src/` for `pickle`, `marshal`, `ctypes`, `eval`, `exec`, `compile`, `getattr`, `importlib`, `subprocess`, `open(`, `tempfile` and `yaml`:
    - `subprocess` appears only in `git/runner.py`;
    - `getattr` reads only our own AST and policy objects;
    - `open` reads only CLI-given files and the step summary;
    - `importlib.resources` reads only our template.
    - Since C13.6, `importlib.metadata` in `prscope/__init__.py` reads only PRScope's own distribution, and only when it owns the running `__init__.py` (ADR-0066).
- **zizmor and actionlint.** `python tools/dev.py workflows`: "workflows OK: zizmor audited 10 files, then 2 more checks". The one zizmor ignore is ADR-0032's.
- **Pins.** Every `uses:` is pinned by a full SHA. Each third-party SHA was re-resolved through `gh api repos/<repo>/git/ref/tags/<tag>`, and all seven match their tags:
  - actions/checkout v7.0.1 `3d3c42e`;
  - actions/setup-python v7.1.0 `6d4fd22`;
  - actions/setup-node v7.1.0 `949feb2`;
  - actions/upload-artifact v7.0.2 `cf430e0`;
  - actions/upload-pages-artifact v5.0.0 `fc324d3`;
  - actions/deploy-pages v5.0.1 `368f825`;
  - astral-sh/setup-uv v10.3.3 `68559e9`.

  Our own pins (`deca55a` for the dogfood, `17f49f9` for the examples) are commits in this history.
- **No `${{ }}` in a `run:` script.** An independent PyYAML parse of all 10 workflow and action files found 18 `run` scripts and 0 expressions.
- **Token patterns in the last five runs' logs.** Runs 47810881812, 47810825966, 47810825794, 47810825804 and 47809462421 (3,391 lines):
  - 0 matches for `gh[pousr]_…`, `github_pat_…`, `Bearer …` or `x-access-token:`;
  - the token appears only as GitHub's mask;
  - the 8 publish runs of the drills below also had 0 matches.
- **Sandbox drills.** The sandbox pinned PRScope at 17f49f9 (commit 4f079b8). Every publish run logged `Actions: read, PullRequests: write` and no checkout.

  | Drill | PR | Publish decision | On the pull request |
  |---|---|---|---|
  | Forged artifact: Markdown in place of the report | 17 | `no-analysis-notice: no valid artifact` | only the trusted "No analysis is available for head `2d02849`" |
  | Forged artifact: a valid report naming PR 14 | 18 | `nothing: the pull request's head is not the run's head` | nothing |
  | Forged artifact: 30,000,136 bytes | 19 | `no-analysis-notice: no valid artifact` | the trusted notice |
  | Forged artifact: a report with Markdown in a flag and an evidence value (passes the pre-review validator and renders its link and heading, checked locally at aedd4f9) | 20 | `no-analysis-notice: no valid artifact` | the trusted notice |
  | Marker hijack: a user comment starting with the marker, posted before analyze finished, then a second push | 21 | `report: every check holds`, then an edit | the bot created comment 7491485014 and edited it (18:08:45Z → 18:11:45Z, head `0b29466`). The user's 7491468231 is unchanged (updated equals created) |
  | Hostile paths: 10 names, among them `--output=x.py`, `<!-- PRSCOPE_REPORT -->.py`, `a</script>b.py`, ``we`ird\|<b>@user.py``, `[link](javascript:alert(1)).py` and `@asparagusD #1 **bold**.py` | 22 | `report: every check holds` | see below |

- **The hostile-paths sample through every output.**
  - **The comment.** Read back as `body_html`:
    - 1 link, the analyze-run footer;
    - 0 user-mentions, 0 hovercards, 0 images, 0 scripts;
    - every name shown literally inside `<code>`.
  - **The job summary.** It was regenerated from the same commits; its `report.json` differs from the run's only in `tool.git` and `tool.python` (A16). It was rendered by GitHub's own `POST /markdown` (gfm, sandbox context): 0 links, 0 mentions, 0 images, 0 scripts, the names literal.
  - **The explorer.** The run's `prscope-explorer-1` was opened from disk in chrome-devtools:
    - the CSP is `default-src 'none'` with hashed script and style, plus `connect-src 'none'`;
    - only the file and its inline `data:` fonts were requested;
    - 2 script elements (the module and the JSON block);
    - 0 links, 0 `<b>` elements;
    - all 10 names shown as text in the List view;
    - one console message, the known search-field issue from C10.

## 4. Supply chain

**Runtime.** No dependencies (`dependencies = []`). Both actions install PRScope from their own `src/` through a venv without pip and a `.pth` file, so nothing comes from a package index.

**The wheel.** `uv build --wheel` gives 80 entries:
- `prscope/` (Python modules, `py.typed`, `reporting/report.schema.json` and `reporting/assets/explorer.html`, the explorer template);
- `prscope-0.1.0.dev0.dist-info/`.

Nothing else.

**Python development** (uv.lock, `exclude-newer = "14 days"`, cutoff 2026-11-20). Licence and publish date from PyPI, the oldest upload of each version:

| Package | Version | Licence | Published | Why |
|---|---|---|---|---|
| ruff | 0.17.5 | MIT | 2026-11-12 | lint and format |
| mypy | 2.4.1 | MIT | 2026-10-28 | type checks |
| pytest | 9.2.0 | MIT | 2026-10-27 | tests |
| hypothesis | 6.170.15 | MPL-2.0 | 2026-11-06 | property tests |
| zizmor | 1.32.0 | MIT | 2026-11-02 | workflow security lint |
| fonttools[woff] | 4.68.0 | MIT | 2026-10-27 | subsetting the explorer's fonts (`tools/subset_fonts.py`) |
| *transitive* | | | | ast-serialize 0.13.1 MIT 2026-10-17; brotli 1.2.1 MIT; brotlicffi 1.2.1.0 MIT; cffi 2.1.1 MIT-0; colorama 0.4.6 BSD; iniconfig 2.3.1 MIT; librt 0.16.0 MIT; mypy-extensions 1.2.0 MIT; packaging 26.3 Apache-2.0 OR BSD-2-Clause; pathspec 1.1.1 MPL-2.0; pluggy 1.7.0 MIT; pycparser 3.12 BSD-3-Clause; pygments 2.21.0 BSD-2-Clause; sortedcontainers 2.4.0 Apache-2.0; typing-extensions 4.16.0 PSF-2.0; zopfli 0.4.3 Apache-2.0 |

actionlint 1.7.12 (MIT, released 2026-03-30) is fetched from rhysd's release and pinned by version and SHA-256 (ADR-0031).

**Web** (`web/package-lock.json`, `npm ci --ignore-scripts`; 590 packages; the only install script is the optional `fsevents`). Direct dependencies, with publish dates from the npm registry:

| Package | Version | Licence | Published | Why |
|---|---|---|---|---|
| svelte | 5.58.0 | MIT | 2026-11-18 | explorer UI (bundled) |
| gsap | 3.15.1 | GSAP Standard "no charge" licence | 2026-11-04 | site motion only (bundled into the site, never the explorer; ADR-0013, ADR-0040) |
| vite | 8.3.8 | MIT | 2026-11-11 | build |
| vite-plugin-singlefile | 2.3.4 | MIT | 2026-10-17 | the one-file explorer |
| @sveltejs/vite-plugin-svelte | 7.3.1 | MIT | 2026-09-23 | Svelte in Vite |
| astro | 7.4.13 | MIT | 2026-11-18 | static site |
| @astrojs/svelte | 9.1.6 | MIT | 2026-11-13 | Svelte islands in the site |
| @astrojs/check | 0.9.12 | MIT | 2026-10-21 | site type checks |
| typescript | 6.0.3 | Apache-2.0 | 2026-04-16 | types |
| svelte-check | 4.7.8 | MIT | 2026-11-01 | Svelte type checks |
| vitest | 5.1.1 | MIT | 2026-11-18 | web tests |
| jsdom | 31.0.1 | MIT | 2026-11-13 | DOM for tests |
| @testing-library/dom, jest-dom, svelte, user-event | 10.4.2, 8.0.0, 5.4.2, 14.6.13 | MIT | 2026-09-13, 2026-11-19, 2026-06-23, 2026-11-18 | component tests |
| fast-check | 4.10.3 | MIT | 2026-11-18 | property tests (ADR-0043) |
| playwright-core | 1.65.1 | Apache-2.0 | 2026-11-13 | browser checks and shots (no bundled browsers) |
| eslint, @eslint/js, typescript-eslint, globals | 10.15.0, 10.0.1, 8.73.0, 17.14.0 | MIT | 2026-11-13, 2026-02-06, 2026-11-16, 2026-11-01 | lint |
| eslint-plugin-svelte, eslint-plugin-astro | 3.24.1, 3.2.1 | MIT | 2026-11-07, 2026-09-17 | lint |
| prettier, prettier-plugin-svelte, prettier-plugin-astro | 3.10.1, 4.2.0, 1.1.2 | MIT | 2026-11-12, 2026-11-17, 2026-10-23 | format |
| react, react-dom, @types/react, @types/react-dom | 19.3.1, 19.3.1, 19.3.0, 19.3.0 | MIT | 2026-10-14, 2026-10-14, 2026-09-09, 2026-09-09 | the isolated React island (C12.6) |
| @types/node | 24.19.2 | MIT | 2026-10-09 | types for scripts |

Every direct dependency was published at least two weeks before this review, so HC8 holds.

**Audits:**
- `npm audit`: "found 0 vulnerabilities".
- `npm audit signatures`: "496 packages have verified registry signatures", "200 packages have verified attestations".
- `pip-audit 2.9.0 --strict --require-hashes` over `uv export --locked --all-groups`: "No known vulnerabilities found".

**Skills and hooks:**
- `.claude/settings.json`, `.claude/settings.local.json` and the user settings declare no hooks.
- Impeccable's hook file sits unused in `.claude/hooks-disabled/` (ADR-0038).
- Of the 30 skills, only design-taste-frontend declares a frontmatter hook (a Stop hook that runs `gate.mjs`), and that skill is `off` in `skillOverrides`. claude-code-docs ("Hooks in skills and agents"): skill hooks "don't run before you or Claude invoke the skill".
- No hook runs that was not approved.

## 5. Not verified

| What | Why | What would verify it |
|---|---|---|
| Fork pull requests end to end (T8, T10) | no second GitHub owner; the user declined one (G6) | a fork of the sandbox under another account |
| The compare API's permission (issue #23) | not documented | a sandbox publish run calling it with the current permissions |
| Group-name length and case limits for concurrency | not documented; not needed by the chosen design (ADR-0063) | not needed unless the group key changes |
| `escape.plain`'s mention claim (issue #26) | unused | a sandbox comment with `&#64;user` outside `<code>` |
| The job summary as GitHub shows it on the run page | there is no API for it; the same Markdown was rendered through `POST /markdown` instead | a browser on the run page |
