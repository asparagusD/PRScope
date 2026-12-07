# Debug log

One entry per failure that needed the debug-protocol skill, newest first. Copy the template, fill every line, and keep entries short.

## 2026-12-07 · C13.3 · the hermetic builder test saw a stranger in the system temp folder
- Reproduce: `python tools/dev.py verify` at aedd4f9: `tests/support/test_repo_builder.py::test_builder_leaves_nothing_outside_its_directory` failed with one extra entry in the system temp folder, `claude-a022-cwd`; expected none. `uv run --locked pytest -q tests/support/test_repo_builder.py -k leaves_nothing` alone: 1 passed.
- Layer: fixture (the repository builder), below every product layer.
- Hypotheses: (1) another process wrote to the shared system temp folder during the test's window: confirmed, the name is the working-directory file the agent's own shell tool writes there for each command, and shell commands were running beside the 6-minute pytest; (2) the builder leaks a scratch directory: refuted, the test passes alone and the name is not one the builder or git uses; (3) git writes a temp file outside the builder's directory: refuted for the same reason.
- Root cause: the test snapshots a folder every process on the machine shares, and the agent ran shell commands during the verify.
- Fix: none to the code; verify runs with no other shell command beside it. The test stays as it is: it is the only check that the builder is hermetic.
- Recognize it next time: an extra `claude-*-cwd` (or any other foreign name) in this test's message while something else was running.

## 2026-12-04 · C8.0 · added files could push merge-base importers out of the parse budget
- Reproduce: `uv run --locked pytest -q tests/integration/test_bulk_added_files.py` with the new `bulk-added-files` fixture (20 added files that sort before the importers). Under `max_total_parse_bytes` sized for the changed file, both importers and one added file, and under `max_files=4`, `affected` was empty; expected `src/zz_user.py` direct and `src/zz_far.py` transitive.
- Layer: pipeline parse stage (`_parse_head`), below the fixture and git layers, which listed the 21 changes correctly.
- Hypotheses: (1) the first priority group holds added files: confirmed, it took every changed Python file present at head, added ones included, so they were read before files present at the merge-base. (2) `Snapshot.python_files` ignores the priority groups: refuted, `test_the_byte_budget_stops_parsing_in_adr_0007_order` passes and the plain-order check in the new test shows the groups are honoured. (3) The fixture's roots resolve nothing: refuted, without a limit `src/zz_user.py` is direct.
- Root cause: ADR-0007's order is changed files, then files present at the merge-base, then added files; the code put added files in the first group.
- Fix: the first group excludes added (and deleted) files; added files fall into the last group, by path. The fixture's first `expected` also listed the added files as direct dependents; they are changed files, so they are origins (fixed in the same commit).
- Recognize it next time: a limit test whose fixture adds files that sort before the importers.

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

## 2026-12-04 · C7.4 · two fixture scores differed from my expectations
- Reproduce: `uv run pytest -q tests/integration/test_changeset_fixtures.py` failed `test_the_score_from_git` for deleted-module (37, expected 30) and init-packages-version-bump (27, expected 11).
- Layer: risk (`prscope explain-risk` arrives in C7.5; the factor rows were printed by a throwaway test).
- Hypotheses: (1) the expectations were copied from RISK_MODEL's R4 and R7, whose repositories are larger: confirmed, deleted-module has N = 3 (8 + 4 + 15 + 2 + 0 + 8 = 37, the floor applies without effect) and the version-bump fixture has N = 16 with fan-in 0 for 9 of 15 others (4 + 2 + 9 + 2 + 5 + 5 = 27); (2) a scoring defect: refuted, every row follows RISK_MODEL §3 by hand.
- Root cause: wrong expectations in the test, not the code (honest-impact 11).
- Fix: the expectations, with their sums in comments; same commit as C7.4.
- Recognize it next time: compute a fixture's rows by hand before writing its expected total.

## 2026-12-04 · C7.4 prerequisite · two checks failed while adding roots-suspect
- Reproduce: (1) `uv run pytest -q` failed `tests/integration/test_self_graph.py`: PRScope found the edge `src/prscope/analysis/graph.py -> src/prscope/model/changes.py` that repo_graph did not. (2) `verify` failed `test_codes_and_severities_match_the_data_model_table` after the DATA_MODEL §3 edit.
- Layer: tooling and docs, not the product.
- Hypotheses: (1a) the committed repo graph was stale after graph.py gained `from prscope.model.changes import Role`: confirmed, the self-check compares with docs/repo-graph; regenerating fixed it. (1b) a resolution difference: refuted by the same rerun. (2a) the test reads every backticked hyphenated word in the §3 table as a code, except inside `(detail …)`: confirmed, the new row began `(warning; detail …`, so `no-internal-edges` looked like an undocumented code.
- Root cause: (1) running the suite before `python tools/dev.py graph`; (2) a table row written outside the table's own `(detail …)` convention.
- Fix: graph regenerated; the row now reads `(warning) (detail …)`. Same commit as roots-suspect.
- Recognize it next time: run `python tools/dev.py graph` before the full suite after any import change; detail vocabularies in DATA_MODEL §3 go in `(detail …)`.

## 2026-12-04 · C7.3 · a deep but allowed `__init__` counted as active
- Reproduce: `uv run pytest -q tests/unit/analysis/test_init_change.py` failed `test_deep_but_allowed_code_is_compared_without_recursion`: `is_active` returned True for two files that differ only in `__version__`.
- Layer: parser (the test's input), before the comparison.
- Hypotheses: (1) the 900-deep bracket nesting never parsed: confirmed, CPython's tokenizer refuses more than 200 nested brackets, so both sides were `syntax-error` and therefore active, as specified; (2) `deeper_than` counted `ctx` children past the limit: refuted, 900 levels plus `Load` nodes stay under 1,000; (3) the fingerprint differed: not reached.
- Root cause: the test built depth with brackets, which the tokenizer caps; the code was right.
- Fix: the depth tests use a 900-term and a 2,000-term `+` chain (nested `BinOp`), which parse; same commit as C7.3.
- Recognize it next time: depth tests need operator chains, not brackets.

## 2026-12-04 · C7.1 · the new fixture failed to import: unterminated byte string
- Reproduce: `uv run pytest -q tests/unit/analysis/test_test_impact.py tests/integration/test_changeset_fixtures.py` gave `SyntaxError: unterminated string literal` at tests/support/catalogue.py:110.
- Layer: fixture (test code), before any product layer.
- Hypotheses: (1) the heredoc that inserted the `tests-importing` block turned each escaped `\n` into a real newline: confirmed, the file held raw newlines inside `b"..."`; a repair run through the same heredoc did nothing for the same reason. (2) A ruff format rewrite: refuted, ruff refused to parse the file.
- Root cause: the Bash tool unescapes backslash sequences in heredoc bodies, the same tooling fault as the C1.2b and C4 entries.
- Fix: a repair script written with the Write tool and run as `python -I <script> <file>` restored the escapes; the tests then failed only on the missing module, as a test-first run should. Same commit as C7.1. A second, smaller failure on the way: a `pytest.raises` regex expected "hops" where the message says "one hop" (the test, not the code, was wrong).
- Recognize it next time: any generated Python holding `\n`; write such scripts with the Write tool.

## 2026-12-04 · C7.0 · 32 model tests failed with KeyError: ImportContext.LAZY
- Reproduce: `uv run python tools/dev.py verify` after adding `ImportContext.LAZY` (ADR-0024): 32 failed in `tests/unit/model/test_imports.py::test_basis_and_reasons_for_every_form_and_context`, `KeyError: <ImportContext.LAZY: 'lazy'>` at line 60.
- Layer: model (the test's own table), before any fixture or git layer.
- Hypotheses: (1) the test keeps its own tag-to-reason table, which lacked the new tag: confirmed, `TAG_REASON` in the test had three entries while `TAGS` is computed from the enum; (2) `reasons_of` mapped the tag wrongly: refuted, `model/imports.py` `_TAG_REASON` has `LAZY`.
- Root cause: a test oracle written by hand did not list the new context tag.
- Fix: the test's table gains `ImportContext.LAZY: Reason.LAZY`; every combination now passes (verify: 1036 passed). Same commit as ADR-0024.
- Recognize it next time: a new enum member and a KeyError in a test that enumerates the enum against a hand-written table.

## 2026-12-04 · C5.G · gate G3: worked examples E20 and E23 had no passing test
- Reproduce: mapping IMPORT_RESOLUTION §12 to tests (grep for `_eNN` test names): E1, E12, E15, E19, E22 were tested without their row's name or only in part; E20 (ghosts) and E23 (`possibly-internal`) had no implementation. In `renamed-module`, `src/admin.py`'s `import auth` was classified external instead of reaching the ghost `src/auth.py`.
- Layer: resolver (ghost names, IR §3) and graph (`possibly-internal`, IR §7 rule 4).
- Hypotheses: (1) the features were deferred past the gate that requires them: confirmed, C5.2 deferred ghosts to C6.3 and C5.4 deferred `possibly-internal`, while TEST_STRATEGY G3 requires the E1–E22 edge sets and the C5.G brief every worked example. (2) The tests existed under other names: refuted for E20 and E23, partly true for the others.
- Root cause: a gate requirement was planned into a later chunk.
- Fix: ghost names in the index and resolver (`fix(resolve): resolve deleted and renamed modules through ghost names`); `possibly-internal` in the graph stage (`fix(depgraph): record possibly-internal for imports that look internal`); one gate test per worked example, named `test_ir12_eNN_*`.
- Recognize it next time: a PROGRESS deferral that names a gate's own examples.

## 2026-12-04 · C5.3 · E7's own submodule edge came out conditional [attribute-or-submodule]
- Reproduce: `uv run pytest tests/unit/analysis/test_resolver.py -k e7`: `src/app/api/__init__.py` doing `from . import users` gave `→ src/app/api/users.py · submodule · conditional [attribute-or-submodule]`; IMPORT_RESOLUTION E7 says confirmed.
- Layer: parser (module bindings, C5.2a), seen through the resolver.
- Hypotheses: (1) the binding comes from the very statement being resolved: confirmed, the `__init__`'s bindings listed `users` from `from . import users`. (2) The relative rewrite picked the wrong anchor: refuted, the module was `app.api` and the target the right file.
- Root cause: in an `__init__.py`, `from . import x` binds the package's own submodule `x`, so the attribute and the submodule are the same file; counting it as a rival binding weakened a confirmed edge. It would also weaken every outside `from app.api import users`.
- Fix: `module_bindings` skips names bound by `from . import x` (level 1, no module); a bindings test pins it. Commit: `feat(resolve): resolve relative imports from the importer's package`.
- Recognize it next time: an `attribute-or-submodule` reason on a package whose `__init__` itself imports that submodule.

## 2026-12-03 · C4.G · a deep-nesting test failed on Linux with Python 3.15 only
- Reproduce: PR 4, CI run 47157835062, ubuntu-latest with Python 3.15.2: `test_parser_depth_limits_become_too_deep` failed for the 100,000-level `+` and attribute chains, with "expected the parse to be refused". `ast.parse` returned a Module. The Windows legs and 3.11 passed.
- Layer: tests (parser behaviour assumed by a C4.2 test).
- Hypotheses: (1) recent CPython bounds the parser by the actual C stack, larger on Linux, so the 100,000-level chains parse there: consistent with the log, cause not verified against CPython sources (a Module was returned, no crash, and the child-process crash test passed on the same leg). (2) A product fault: refuted. The same input through the parse cache is refused by `max_ast_depth` (ADR-0022) on every platform.
- Root cause: the C4.2 test pinned which layer refuses deep input (the parser's exception) instead of the verdict. Before ADR-0022 nothing after the parser would have refused it, so on Linux 3.15 such a file would have been analysed with a 100,000-deep tree.
- Fix: the test asserts the end-to-end verdict through `ParseCache.outcome`: `too-deep`, with the detail naming the parser's exception or `max_ast_depth`. ADR-0022's context records the Linux fact. Commit: `fix(tests): assert the too-deep verdict, not the layer that gives it`.
- Recognize it next time: a parser-limit test that passes on Windows and fails on Linux with a newer Python.

## 2026-12-03 · C2.1 · graph-check failed on the web rules as soon as src/prscope existed
- Reproduce: after `uv init` added `src/prscope/`, `python tools/dev.py graph-check` printed "rule matches no file" for "plot is independent of the explorer and the site" and "web/src never imports the site", then `graph-check FAIL`.
- Layer: tooling (tools/repo_graph/check.py).
- Hypotheses: (1) `dead_rules` switches on for every rule once `src/prscope/` exists, including rules for layers that arrive later: confirmed by `tests/tools/test_repo_graph_check.py`, which failed before the fix. (2) The glob matcher mishandles `web/src/plot/**`: refuted, since no `web/` file exists at all.
- Root cause: the activation condition was global (src/prscope exists), not per rule. The two web rules are written ahead of C9.
- Fix: a rule is checked for deadness once the literal top-level directory of one of its `from` globs has files (a wildcard top, as in `**`, is always live). No rule in rules.json changed. Commit: `fix(repograph): check a rule for deadness only once its layer exists`.
- Recognize it next time: "rule matches no file" for a directory that does not exist yet.

## 2026-12-04 · C7.G · the builder's hermeticity test saw a new file in the system temp directory
- Reproduce: `CI=1 python tools/dev.py verify` at 5c87436: `test_builder_leaves_nothing_outside_its_directory` failed with one new entry, `{GUID} - OProcSessId.dat`, in the user's temp directory (`1 failed, 1312 passed`).
- Layer: fixture repository (test tooling).
- Hypotheses: (1) another process wrote to the shared temp directory during the test's window: confirmed by the name, a Microsoft Office session file, which neither git nor the builder writes; (2) the builder or git leaks a temporary file: refuted, the test passed 3 of 3 reruns, and the builder points TMP/TEMP inside its build directory.
- Root cause: the test compares the whole system temp directory before and after, so any concurrent process on the machine can add an entry.
- Fix: none to the product or the test (weakening it is not allowed); verify re-run. Follow-up in PROGRESS: compare only names a git or builder process could create.
- Recognize it next time: a stray temp file whose name belongs to another application.

## 2026-12-04 · C7.G · adding an importer of a changed module lowered the score from 35 to 30
- Reproduce: `CI=1 uv run pytest tests/integration/test_gate_g5.py -x` shrank to `app/m0.py`, `app/m1.py`, `app/m2.py` (m2 imports m0), the PR changing m0 and m1: 35; with `from app import m1` added to m2 the score was 30. Expected: never lower (RISK_MODEL §7 P3).
- Layer: tests and risk (`explain-risk`): hub position 15 → 10, below 3 → 2 of 3; every other factor equal or higher.
- Hypotheses: (1) another changed module rising to the hub's fan-in leaves `below`, because ties are not below: confirmed, `test_an_importer_of_a_second_changed_module_never_lowers_the_hub` failed. (2) Package-init edges counted in fan-in: refuted, `_fan_in` keeps `import` edges only.
- Root cause: §3.3's tie rule compared the hub with the rest of its own change.
- Fix: ADR-0027, other changed modules count below the hub when its fan-in is above 0 (`also_changed` in the detail and the sentence). Goldens gained only `also_changed` = 0; no score moved. Commit: see `fix(risk): count other changed modules below the hub`.
- Recognize it next time: a factor that ranks the change against a population containing the change itself.

## 2026-12-04 · C6.G · the traversal took 8.0 s on a 5,000-node single cycle
- Reproduce: `uv run --locked python tools/bench_blast.py --modules 5000 --repeat 3` printed `single_cycle_5000_dependents=8.023s`; the 5,000-module synthetic took 0.155 s for the same stage.
- Layer: blast.
- Hypotheses: (1) the walk itself is quadratic: refuted, `_walk` visits each node once (the oracle and the profile agree). (2) Rebuilding each why-path from scratch costs n steps per node: confirmed, cProfile showed `_Walk.path` and 37,732,478 `RepoPath.__hash__` calls for (node, level) lookups. (3) `Affected.__post_init__` walks every path: confirmed, 12.5 million generator steps, a `set()` of every path and `min()` over every edge for `why_basis`.
- Root cause: per-record work proportional to the path length; a single cycle of n has paths of n/2 on average, so n²/2 steps of Python-level hashing and comparison.
- Fix: paths share their suffixes (built once per (node, level), each a tuple copy onto its predecessor's), `why_basis` is stored by the traversal, and the record's checks are constant-time; the oracles keep checking every step. 8.023 s → 0.420 s. Commit: 812718d (`perf(blast): share why-path suffixes, constant-time record checks`).
- Recognize it next time: a stage that is fast on wide graphs and slow on deep ones.
- Still open: report.json holds every why-path in full, so its size is still quadratic in the depth of a chain (PROGRESS follow-up).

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

## 2026-12-04 · C8.7 · test_self_graph failed after adding `[tool.prscope]` to pyproject.toml
- Reproduce: `python tools/dev.py verify`, `tests/integration/test_self_graph.py`: 116 pairs PRScope finds that repo_graph does not, all `tests/...` importing `tests/support/...` or `tests/publish/...`.
- Layer: resolver configuration (roots), not the engine.
- Hypotheses: (1) the new `tests` root makes PRScope resolve the test helpers that repo_graph records only as `python-sibling` (18 pairs) or not at all: confirmed (every extra pair has a `tests/` target; `graph_at` reads the commit's own `[tool.prscope]`); (2) an engine change since C8.6: refuted (the test passed at efaf5ae with no config).
- Root cause: the differential check compares under repo_graph's model (`src` the only root, IMPORT_RESOLUTION §1), and it silently inherited whatever roots this repository configures.
- Fix: the test's temporary commit pins `source_roots = ["src"]` (its own pyproject blob in the scratch repository) and fails loudly if the dogfood line moves. Same commit as the configuration, since the configuration causes it. The dogfood keeps `tests`: with `src` alone, PRScope reports `roots-suspect` on this repository.
- Recognize it next time: a self-graph failure confined to `tests/` targets right after a `[tool.prscope]` change.

## 2026-12-04 · C8.G · sandbox pull requests changed every file
- Reproduce: the G6 marker-hijack PR (prscope-sandbox #8) changed one line of `src/payments.py`, but `GET /pulls/8/files` listed all 16 files, `.github/` included, so publish posted the protected-paths notice.
- Layer: tooling (the sandbox scripts), not PRScope.
- Hypotheses: (1) line endings: the clone ran with the machine's `core.autocrlf=true`, `core.autocrlf=false` was set afterwards, so every checked-out file differed from its LF blob and `git add -A` committed CRLF copies: confirmed (all files listed; C8.6 never hit it because the repository was created empty and written by the script); (2) the branch was cut from a stale main: refuted (`origin/main`, and the C8.6 PRs listed only their own files).
- Fix: `tools/sandbox.py` clones with `-- -c core.autocrlf=false`; the G6 extra cases used the same clone and PR 12 listed only its 4 intended files.
- Effect on evidence: none on the verdict. The hijack check holds for the notice comment as for a report (the user's comment untouched, the bot's own created then edited), determinism compares two attempts of the same run, and the forged PRs change `.github/` by design.
- Recognize it next time: a PR file list that includes files the change never touched, on Windows.

## 2026-12-04 · C8.G · push rejected with "fatal error in commit_refs_rules"
- Reproduce: `git push origin chunk/C8-report-action` with three new commits (5377927, fd2c2fa, eac7ace): `! [remote rejected] ... (fatal error in commit_refs_rules)`, twice.
- Layer: GitHub (remote), not the repository.
- Hypotheses: (1) a ruleset rejects one commit: refuted (the only ruleset, "Protect main", targets main; `gh api repos/.../rules/branches/chunk/C8-report-action` returns `[]`); (2) a server-side fault in evaluating several commits at once: consistent, since pushing each commit on its own (`git push origin <sha>:refs/heads/chunk/C8-report-action`) succeeded three times.
- Fix: none in the repository; push one commit at a time if it recurs. `git ls-remote` matched HEAD afterwards.
- Recognize it next time: that exact message on a branch with no rules.

## 2026-12-04 · C8 close · CI fails on Python 3.15 only: ResourceWarning from HTTPError
- Reproduce: PR 8, CI run 47261310004: `verify (ubuntu|windows, 3.15)` 26 failed, 3.11 green; every failure in tests/publish is `ResourceWarning: Implicitly cleaning up <HTTPError 502: 'Bad Gateway'>` (or 403, 429, 503), raised as errors by `filterwarnings = ["error"]`. Locally: `uv run --python 3.14 pytest tests/publish`: 24 failed.
- Layer: publisher (`github/client.py`).
- Hypotheses: (1) `except HTTPError` reads the body but never closes the error, which holds the open response, and newer CPython warns at collection: confirmed (both `except` branches; fixed, 68 publish tests pass on 3.14); (2) the fake API leaves sockets open: refuted (the warning names HTTPError objects, and the 3.11 run is clean).
- Root cause: local `verify` runs on 3.11 (`.python-version`), which does not warn; only CI ran 3.15.
- Fix: `with error:` around the read in `_send`, `error.close()` before raising in `fetch_without_token`. Full suite on 3.14: 1923 passed.
- Recognize it next time: a ResourceWarning on HTTPError in CI's newest Python leg only. Run `uv run --python 3.14` locally before a close when urllib code changed.

## 2026-12-05 · C10.7b · check-explorer fails once the page renders the real explorer
- Reproduce: `python tools/dev.py verify`, step 8 (web): `check-explorer FAIL: 354818 B file, JS 195486/150000 B, CSS 67134/30000 B`. Expected the C10.7b page (App reads the report, then Explorer or PageState) to fit ADR-0013's budgets.
- Layer: web (the build), after every other step passed.
- Hypotheses: (1) the bundle is simply the whole explorer, measured for the first time (the page mounted a 25 KB stub until now): confirmed by Rollup's per-module rendered sizes (436 KB before minifying; Plot 24.9 KB, Explorer 22.2 KB, the report schema 17.8 KB, the Svelte runtime; no outlier); (2) something leaks in (lab, samples, tests, GSAP): refuted, none in the module list; (3) CSS unminified or duplicated: refuted, one minified line, tokens once (10.7 KB).
- Cause: ADR-0013's budgets were C1.6 estimates, made before any explorer code; the gate had only ever measured the stub.
- Fix: a decision, not a loosened check: ADR-0045 (second opinion: agree with changes) first optimises (6-character scoped-class hashes: −2,963 B JS, −4,262 B CSS), then rebases the budgets on the optimised build plus about 15% and enforces the shell budget now; its own commit.
- Recognize it next time: a budget gate that has only ever measured a stub.

## 2026-12-05 · C11.1a · lint-rules probe times out once inside `npm run verify`
- Reproduce: `npm --prefix web run verify` (the test step) failed once: `tests/lint-rules.test.ts > network calls are refused everywhere in web/ > fetch in src/ui/probe.ts`, `TestTimeoutError: Test timed out in 5000ms`. Expected the probe (ESLint on a one-line string) to finish in well under a second.
- Not reproduced: the file alone three times (26 passed, 3.16 s each), the whole Vitest suite (1485 passed) and the whole web verify again (exit 0).
- Layer: web (Vitest), the first test of the file, which builds the ESLint instance (TypeScript, Svelte and Astro parsers) the later probes reuse.
- Hypotheses: (1) a cold ESLint start under load (44 jsdom files in parallel workers, right after `eslint .` and `astro check`) passed 5 s once: consistent with every rerun at about 3 s and with the timeout landing on the first probe only; not proven, since it did not recur; (2) C11.1a's site files made the probe slower: refuted, the probe lints a string, not the tree, and reruns with those files present take the same 3.16 s; (3) a hang in the Astro parser: refuted, it would recur.
- Cause: not established (no recurrence). No change: the test is not weakened and its timeout is not raised on one occurrence.
- Recognize it next time: a timeout on the first probe of tests/lint-rules.test.ts only. If it recurs, measure the ESLint construction alone and decide then whether the instance belongs in a `beforeAll` with its own timeout.

## 2026-12-06 · C12.7 · lint-rules probe timeout recurs
- Reproduce: `npm --prefix web run verify` failed twice in three runs on the same test as C11.1a (`fetch in src/ui/probe.ts`, `TestTimeoutError` at 5,000 ms); the file alone passes (26 tests).
- Cause: the first `lintText` constructs the config and loads the TypeScript and Svelte parsers; under the full parallel test run that took over 5 s and was charged to the first probe.
- Fix: a `beforeAll` lints a one-line warm-up file with a 60 s timeout, so no probe pays the load (the C11.1a entry's planned remedy).
- Recognize it next time: a timeout on the first probe only, passing alone. If a probe after the warm-up times out, the cost is per lint, not the load.

## 2026-12-06 · C12.G · build-explorer reports a stale explorer asset
- Reproduce: `python tools/dev.py verify`, step 8 (web): `build-explorer FAIL: src/prscope/reporting/assets/explorer.html differs from this build`. Expected a pass: every earlier step passed (ruff, mypy, pytest, vitest 2230, svelte-check).
- Layer: web (the bundled explorer), after the ring-band change in `web/src/plot/sheet.ts` (G7 item 9).
- Hypotheses: (1) the committed asset predates the edit: confirmed, since no `build:explorer` had run since and the asset was not in `git status`; (2) a build that differs by operating system: not needed, since (1) explained it and the rebuilt asset passed build-explorer.
- Cause: I edited layout code and ran verify without rebuilding the bundled explorer.
- Fix: `npm --prefix web run build:explorer`, then verify again; the asset is committed with the item 9 change. No check was skipped or weakened.
- Recognize it next time: build-explorer's mismatch right after a web/src edit; rebuild before verify.

## 2026-12-06 · C12.G · the demo pages go 27 B over their cap
- Reproduce: verify again after the rebuild, step 8 (web): `check-site FAIL: 5 problem(s)`, every demo page `JavaScript 81027 B gzip, over the 81000 B budget` (DemoExplorer 54,421 B). Expected a pass; the pages were 80,919 B before item 9.
- Layer: web (the site build), the code of item 9's capacity floor.
- Hypotheses: (1) the floor's two helpers cost the 108 B: confirmed, since the cap holds again once they are smaller; (2) the ADR-0049 rule allows a new cap: refuted, since 220,082 B raw at 0.338 leaves about 649 B gzip, and 81,017 + 649 rounds down to 81,000 again.
- Cause: new code where the pages had 81 B of room.
- Fix: no budget change. The capacity check became one loop, a redundant `Math.max` went, and the phone list's "Show all" noun is taken from the table caption instead of a second map: 80,998 B. The measured marks and radii are unchanged.
- Recognize it next time: under 100 B of room on the demo pages; measure `build:site` before verify.

## 2026-12-07 · C13.2 · the explorer misses "usable < 1 s" at 4x CPU on the 2,000-module cap
- Reproduce: `prscope render --html` of web/samples/large-synthetic-2000.json, chrome-devtools at 1440x900 and 4x CPU, five loads from a clean URL; a PerformanceObserver records long tasks and a MutationObserver the plot's first stop. Expected: the main thread free for input before 1,000 ms (TEST_STRATEGY §6). Got: 1,453 ms (median), one startup long task of 1.2-1.35 s.
- Layer: web (the explorer's first render); the analysis and the report are not involved.
- Hypotheses: (1) parsing and validating the 2.2 MB embedded report dominates: refuted in part, the trace's CPU samples give about 180 ms to read, validate and build the view; (2) mounting the explorer and its DOM dominates: confirmed, about 820 ms, of which the plot layout about 300 ms (ADR-0057's double layout) and Svelte effects and DOM creation the rest, plus about 175 ms of style and layout; (3) avoidable overhead inside those stages: confirmed for two items, the length check spreading every string into an array (55 ms) and `toLocaleString` building a formatter per call (75 ms).
- Fix: 25c0da3 removed both with identical results (1,453 to 1,384 ms). A spike that drew the plot one frame after the shell reached about 900 ms for the page but about 1,153 ms for the plot; not committed.
- Cause left: the single first render of the explorer and its plot. Decision: ADR-0061 keeps the target and records the miss; issue #22 splits the first render.

